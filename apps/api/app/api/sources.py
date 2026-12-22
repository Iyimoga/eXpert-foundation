"""Tenant-authorized public source management endpoints."""

import hashlib
import json
from urllib.parse import urlsplit
from uuid import UUID

import aiohttp
from fastapi import APIRouter, Depends, HTTPException, status
from psycopg import Error as PostgresError
from pydantic import BaseModel, Field, field_validator

from app.core.config import settings
from app.core.database import database_pool
from app.core.identity import AuthenticatedPrincipal, require_authenticated_principal
from app.services.page_structure import navigation_label
from app.services.public_web_ingestion import (
    UnsafeSourceURL,
    attributed_chunks,
    fetch_public_site,
    validate_source_url,
)

router = APIRouter(tags=["sources"])


class WebsiteSourceCreate(BaseModel):
    url: str = Field(min_length=1, max_length=2048)

    @field_validator("url")
    @classmethod
    def trim_url(cls, value: str) -> str:
        return value.strip()


async def _set_user(connection, subject: str) -> None:
    await connection.execute("select set_config('app.user_sub', %s, true)", (subject,))


def _build_chunk_rows(pages) -> list[tuple[int, str, str, str]]:
    indexed_chunks: list[tuple[int, str, str, str]] = []
    seen_links = set()
    for page in pages:
        for text, destination in attributed_chunks(page):
            indexed_chunks.append((
                len(indexed_chunks),
                text,
                hashlib.sha256(text.encode("utf-8")).hexdigest(),
                json.dumps({"canonical_url": destination, "title": page.title}),
            ))
        # Preserve useful navigation links even when the page text omits its menu.
        # These records describe the link listing only, not the destination's contents.
        for url, label in page.links:
            parsed = urlsplit(url)
            if (
                parsed.scheme != "https" or not parsed.hostname or not label or navigation_label(label)
                or not (
                    any(term in label.casefold() for term in (
                        "portal", "apply online", "application", "undergraduate program",
                        "postgraduate program",
                    ))
                    or len(label.split()) >= 5
                )
                or (url, label) in seen_links
            ):
                continue
            seen_links.add((url, label))
            text = f"Link listed on {page.title}: {label}. Destination: {url}"
            indexed_chunks.append((
                len(indexed_chunks),
                text,
                hashlib.sha256(text.encode("utf-8")).hexdigest(),
                json.dumps({"canonical_url": url, "title": label}),
            ))
    return indexed_chunks


@router.get("/organizations/{organization_id}/assistants/{assistant_id}/sources")
async def list_sources(
    organization_id: UUID,
    assistant_id: UUID,
    principal: AuthenticatedPrincipal = Depends(require_authenticated_principal),  # noqa: B008
) -> dict[str, list[dict[str, object]]]:
    if not settings.database_url:
        raise HTTPException(status_code=503, detail="Database is not configured")
    try:
        async with database_pool.connection() as connection, connection.transaction():
            await _set_user(connection, principal.subject)
            # A previous interrupted request can leave a source marked processing.
            # A committed chunk set proves indexing finished; otherwise the bounded
            # fetch/index operation should have completed or failed by now.
            await connection.execute(
                """
                update public.knowledge_sources as source
                set status = case
                        when exists (
                            select 1 from public.document_chunks chunk
                            where chunk.organization_id = source.organization_id
                              and chunk.source_id = source.id
                        ) then 'ready'::public.source_status
                        else 'failed'::public.source_status
                    end,
                    last_successful_ingestion_at = case
                        when exists (
                            select 1 from public.document_chunks chunk
                            where chunk.organization_id = source.organization_id
                              and chunk.source_id = source.id
                        ) then coalesce(source.last_successful_ingestion_at, now())
                        else source.last_successful_ingestion_at
                    end,
                    last_error = case
                        when exists (
                            select 1 from public.document_chunks chunk
                            where chunk.organization_id = source.organization_id
                              and chunk.source_id = source.id
                        ) then null
                        else 'Indexing did not complete. Add this website again to retry.'
                    end,
                    updated_at = now()
                where source.organization_id = %s and source.chatbot_id = %s
                  and source.status = 'processing'
                  and (
                    source.updated_at < now() - interval '2 minutes'
                    or exists (
                        select 1 from public.document_chunks chunk
                        where chunk.organization_id = source.organization_id
                          and chunk.source_id = source.id
                    )
                  )
                """,
                (organization_id, assistant_id),
            )
            cursor = await connection.execute(
                """
                select id, title, canonical_url, status, created_at, last_successful_ingestion_at,
                       last_checked_at, last_error
                from public.knowledge_sources
                where organization_id = %s and chatbot_id = %s
                order by created_at desc
                """,
                (organization_id, assistant_id),
            )
            rows = await cursor.fetchall()
    except PostgresError as exc:
        raise HTTPException(status_code=503, detail="Could not load sources") from exc
    return {
        "sources": [
            {
                "id": str(row[0]),
                "title": row[1],
                "url": row[2],
                "status": row[3],
                "created_at": row[4].isoformat(),
                "indexed_at": row[5].isoformat() if row[5] else None,
                "checked_at": row[6].isoformat() if row[6] else None,
                "last_error": row[7],
            }
            for row in rows
        ]
    }


@router.post(
    "/organizations/{organization_id}/assistants/{assistant_id}/sources/websites",
    status_code=status.HTTP_201_CREATED,
)
async def add_website_source(
    organization_id: UUID,
    assistant_id: UUID,
    payload: WebsiteSourceCreate,
    principal: AuthenticatedPrincipal = Depends(require_authenticated_principal),  # noqa: B008
) -> dict[str, object]:
    """Fetch and index one public web page after verifying assistant edit permission."""
    if not settings.database_url:
        raise HTTPException(status_code=503, detail="Database is not configured")

    try:
        approved_url = validate_source_url(payload.url)
    except UnsafeSourceURL as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    try:
        async with database_pool.connection() as connection, connection.transaction():
            await _set_user(connection, principal.subject)
            cursor = await connection.execute(
                """
                select c.name
                from public.chatbots c
                where c.organization_id = %s and c.id = %s
                  and public.can_manage_organization(c.organization_id)
                """,
                (organization_id, assistant_id),
            )
            assistant = await cursor.fetchone()
            if assistant is None:
                raise HTTPException(status_code=404, detail="Assistant not found")
            cursor = await connection.execute(
                """
                select id from public.knowledge_sources
                where organization_id = %s and chatbot_id = %s
                  and kind = 'website' and canonical_url = %s
                limit 1
                """,
                (organization_id, assistant_id, approved_url),
            )
            if await cursor.fetchone() is not None:
                raise HTTPException(
                    status_code=409,
                    detail="This website is already an approved source. Use Refresh beside it instead.",
                )
            cursor = await connection.execute(
                """
                insert into public.knowledge_sources
                    (organization_id, chatbot_id, kind, status, title, canonical_url)
                values (%s, %s, 'website', 'processing', %s, %s)
                returning id
                """,
                (organization_id, assistant_id, payload.url[:500], approved_url),
            )
            source_id = (await cursor.fetchone())[0]
    except PostgresError as exc:
        raise HTTPException(status_code=503, detail="Could not add the source") from exc

    try:
        pages = await fetch_public_site(payload.url, max_pages=min(settings.max_crawl_pages, 10))
        page = pages[0]
        indexed_chunks = _build_chunk_rows(pages)
        if not indexed_chunks:
            raise ValueError("The website did not contain readable content.")
        content_hash = hashlib.sha256("\n".join(item.content_hash for item in pages).encode()).hexdigest()
        async with database_pool.connection() as connection, connection.transaction():
            await _set_user(connection, principal.subject)
            cursor = await connection.execute(
                """
                insert into public.embedding_indexes
                    (organization_id, chatbot_id, provider, model, dimensions, active)
                values (%s, %s, 'postgres', 'fulltext-simple-v1', 1, true)
                on conflict (organization_id, chatbot_id, provider, model)
                do update set active = true
                returning id
                """,
                (organization_id, assistant_id),
            )
            index_id = (await cursor.fetchone())[0]
            cursor = await connection.execute(
                """
                update public.knowledge_sources
                set title = %s, canonical_url = %s, content_hash = %s,
                    status = 'ready', last_checked_at = now(),
                    last_successful_ingestion_at = now(), last_error = null,
                    updated_at = now()
                where id = %s and organization_id = %s and chatbot_id = %s
                returning status
                """,
                (page.title, page.url, content_hash, source_id, organization_id, assistant_id),
            )
            updated_source = await cursor.fetchone()
            if updated_source is None:
                raise HTTPException(
                    status_code=500,
                    detail="The page was indexed, but its source status could not be updated.",
                )
            chunk_rows = [
                (
                    organization_id,
                    assistant_id,
                    source_id,
                    index_id,
                    ordinal,
                    text,
                    chunk_hash,
                    metadata,
                )
                for ordinal, text, chunk_hash, metadata in indexed_chunks
            ]
            async with connection.cursor() as cursor:
                await cursor.executemany(
                    """
                    insert into public.document_chunks
                        (organization_id, chatbot_id, source_id, embedding_index_id,
                         ordinal, content, content_hash, metadata)
                    values (%s, %s, %s, %s, %s, %s, %s, %s::jsonb)
                    """,
                    chunk_rows,
                )
    except (UnsafeSourceURL, ValueError) as exc:
        await _mark_source_failed(source_id, organization_id, assistant_id, principal.subject, str(exc))
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except (aiohttp.ClientError, TimeoutError, OSError) as exc:
        await _mark_source_failed(
            source_id,
            organization_id,
            assistant_id,
            principal.subject,
            "The website could not be reached safely.",
        )
        raise HTTPException(status_code=502, detail="The website could not be reached safely.") from exc
    except PostgresError as exc:
        await _mark_source_failed(
            source_id, organization_id, assistant_id, principal.subject, "Indexing failed. Please retry."
        )
        raise HTTPException(status_code=503, detail="Could not store the indexed page") from exc

    return {
        "id": str(source_id),
        "title": page.title,
        "url": page.url,
        "status": "ready",
        "chunks_created": len(indexed_chunks),
        "pages_indexed": len(pages),
    }


@router.delete(
    "/organizations/{organization_id}/assistants/{assistant_id}/sources/{source_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
async def remove_source(
    organization_id: UUID,
    assistant_id: UUID,
    source_id: UUID,
    principal: AuthenticatedPrincipal = Depends(require_authenticated_principal),  # noqa: B008
) -> None:
    """Remove a source and its indexed chunks for an organization manager."""
    if not settings.database_url:
        raise HTTPException(status_code=503, detail="Database is not configured")
    try:
        async with database_pool.connection() as connection, connection.transaction():
            await _set_user(connection, principal.subject)
            cursor = await connection.execute(
                """
                delete from public.knowledge_sources source
                where source.id = %s and source.organization_id = %s
                  and source.chatbot_id = %s and source.status <> 'processing'
                  and public.can_manage_organization(source.organization_id)
                returning source.id
                """,
                (source_id, organization_id, assistant_id),
            )
            if await cursor.fetchone() is None:
                raise HTTPException(status_code=404, detail="Source not found or currently being updated")
    except PostgresError as exc:
        raise HTTPException(status_code=503, detail="Could not remove the failed source") from exc


@router.post(
    "/organizations/{organization_id}/assistants/{assistant_id}/sources/{source_id}/refresh"
)
async def refresh_website_source(
    organization_id: UUID,
    assistant_id: UUID,
    source_id: UUID,
    principal: AuthenticatedPrincipal = Depends(require_authenticated_principal),  # noqa: B008
) -> dict[str, object]:
    """Re-fetch one previously approved URL and atomically replace its indexed chunks."""
    if not settings.database_url:
        raise HTTPException(status_code=503, detail="Database is not configured")

    try:
        async with database_pool.connection() as connection, connection.transaction():
            await _set_user(connection, principal.subject)
            cursor = await connection.execute(
                """
                select source.canonical_url, source.status
                from public.knowledge_sources source
                where source.id = %s and source.organization_id = %s
                  and source.chatbot_id = %s
                  and public.can_manage_organization(source.organization_id)
                """,
                (source_id, organization_id, assistant_id),
            )
            source = await cursor.fetchone()
            if source is None:
                raise HTTPException(status_code=404, detail="Website source not found")
            source_url, source_status = source
            if not source_url:
                raise HTTPException(
                    status_code=409,
                    detail="This source has no website address to refresh",
                )
            if source_status == "processing":
                raise HTTPException(status_code=409, detail="This source is already being updated")
    except HTTPException:
        raise
    except PostgresError as exc:
        raise HTTPException(status_code=503, detail="Could not load the website source") from exc

    try:
        pages = await fetch_public_site(source_url, max_pages=min(settings.max_crawl_pages, 10))
        page = pages[0]
        indexed_chunks = _build_chunk_rows(pages)
        if not indexed_chunks:
            raise ValueError("The page did not contain readable content.")
    except (UnsafeSourceURL, ValueError) as exc:
        reason = (
            "The saved website address is no longer safe to fetch."
            if isinstance(exc, UnsafeSourceURL)
            else "The page did not contain readable content. The previous indexed version is still available."
        )
        await _record_refresh_error(
            source_id, organization_id, assistant_id, principal.subject, reason
        )
        raise HTTPException(status_code=422, detail=reason) from exc
    except (aiohttp.ClientError, TimeoutError, OSError) as exc:
        await _record_refresh_error(
            source_id,
            organization_id,
            assistant_id,
            principal.subject,
            "The website could not be reached. The previous indexed version is still available.",
        )
        raise HTTPException(
            status_code=502,
            detail="The website could not be reached. The previous indexed version is still available.",
        ) from exc

    try:
        async with database_pool.connection() as connection, connection.transaction():
            await _set_user(connection, principal.subject)
            cursor = await connection.execute(
                """
                insert into public.embedding_indexes
                    (organization_id, chatbot_id, provider, model, dimensions, active)
                values (%s, %s, 'postgres', 'fulltext-simple-v1', 1, true)
                on conflict (organization_id, chatbot_id, provider, model)
                do update set active = true
                returning id
                """,
                (organization_id, assistant_id),
            )
            index_id = (await cursor.fetchone())[0]
            cursor = await connection.execute(
                """
                update public.knowledge_sources
                set title = %s, canonical_url = %s, content_hash = %s,
                    status = 'ready', last_checked_at = now(),
                    last_successful_ingestion_at = now(), last_error = null,
                    updated_at = now()
                where id = %s and organization_id = %s and chatbot_id = %s
                returning id
                """,
                (
                    page.title,
                    page.url,
                    hashlib.sha256("\n".join(item.content_hash for item in pages).encode()).hexdigest(),
                    source_id,
                    organization_id,
                    assistant_id,
                ),
            )
            if await cursor.fetchone() is None:
                raise HTTPException(status_code=404, detail="Website source not found")
            await connection.execute(
                "delete from public.document_chunks where organization_id = %s and source_id = %s",
                (organization_id, source_id),
            )
            chunk_rows = [
                (
                    organization_id,
                    assistant_id,
                    source_id,
                    index_id,
                    ordinal,
                    text,
                    chunk_hash,
                    metadata,
                )
                for ordinal, text, chunk_hash, metadata in indexed_chunks
            ]
            if chunk_rows:
                async with connection.cursor() as cursor:
                    await cursor.executemany(
                        """
                        insert into public.document_chunks
                            (organization_id, chatbot_id, source_id, embedding_index_id,
                             ordinal, content, content_hash, metadata)
                        values (%s, %s, %s, %s, %s, %s, %s, %s::jsonb)
                        """,
                        chunk_rows,
                    )
    except HTTPException:
        raise
    except PostgresError as exc:
        await _record_refresh_error(
            source_id,
            organization_id,
            assistant_id,
            principal.subject,
            "The refreshed page could not be stored. The previous indexed version is still available.",
        )
        raise HTTPException(status_code=503, detail="Could not store the refreshed page") from exc

    return {
        "id": str(source_id),
        "title": page.title,
        "url": page.url,
        "status": "ready",
        "chunks_created": len(indexed_chunks),
        "pages_indexed": len(pages),
    }


async def _record_refresh_error(
    source_id: UUID,
    organization_id: UUID,
    assistant_id: UUID,
    subject: str,
    reason: str,
) -> None:
    async with database_pool.connection() as connection, connection.transaction():
        await _set_user(connection, subject)
        await connection.execute(
            """
            update public.knowledge_sources
            set last_checked_at = now(), last_error = %s, updated_at = now()
            where id = %s and organization_id = %s and chatbot_id = %s
            """,
            (reason[:500], source_id, organization_id, assistant_id),
        )


async def _mark_source_failed(
    source_id: UUID,
    organization_id: UUID,
    assistant_id: UUID,
    subject: str,
    reason: str,
) -> None:
    async with database_pool.connection() as connection, connection.transaction():
        await _set_user(connection, subject)
        await connection.execute(
            """
            update public.knowledge_sources
            set status = 'failed', last_checked_at = now(), last_error = %s, updated_at = now()
            where id = %s and organization_id = %s and chatbot_id = %s
            """,
            (reason[:500], source_id, organization_id, assistant_id),
        )
