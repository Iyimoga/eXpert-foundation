"""PostgreSQL full-text retrieval constrained to one assistant's ready sources."""

from collections.abc import Sequence
import re
from uuid import NAMESPACE_URL, uuid5

from app.services.contracts import Evidence, RetrievalRequest
from app.services.page_structure import list_page_score, list_target
from app.services.question_understanding import retrieval_terms, search_terms


class PostgresFullTextRetriever:
    def __init__(self, connection) -> None:
        self.connection = connection

    async def retrieve(self, request: RetrievalRequest) -> Sequence[Evidence]:
        terms = retrieval_terms(request.query)
        target = list_target(request.query)
        link_request = bool(re.search(r"\b(?:portal|link|website|url|page)\b", request.query, re.I))
        if re.search(r"\b(?:price|prices|cost|costs|fee|fees|tuition|duration)\b", request.query, re.I):
            target = None
        if target:
            terms = [term for term in terms if term not in {"list", "names", "offered", "available"}]
            variants = {target.casefold(), target.casefold().rstrip("s")}
            if target.casefold() == "faculty" or target.casefold() == "faculties":
                variants.update({"faculty", "faculties"})
            terms = list(dict.fromkeys(terms + sorted(variants)))
        if not terms:
            return []
        # Prefixes help retrieve candidates for inflections and minor spelling errors.
        # Exact terms remain in the query for ranking.
        prefixes = [f"{term[:5]}:*" for term in terms if len(term) >= 7]
        query_terms = " | ".join(dict.fromkeys(terms + prefixes))
        cursor = await self.connection.execute(
            """
            with search_query as (
                select to_tsquery('simple', %s) as terms
            )
            select source.id, chunk.id,
                   coalesce(chunk.metadata->>'title', source.title), chunk.content,
                   coalesce(chunk.metadata->>'canonical_url', source.canonical_url),
                   ts_rank_cd(chunk.search_vector, search_query.terms) as score
            from public.document_chunks chunk
            join public.knowledge_sources source
              on source.organization_id = chunk.organization_id
             and source.id = chunk.source_id
            cross join search_query
            where chunk.organization_id = %s
              and chunk.chatbot_id = %s
              and source.status = 'ready'
              and chunk.search_vector @@ search_query.terms
            order by score desc, chunk.created_at desc
            limit %s
            """,
            (query_terms, request.organization_id, request.chatbot_id,
             max(request.limit, 100 if target else 40)),
        )
        rows = await cursor.fetchall()
        # Navigation records describe destinations, not the contents of those pages.
        if not link_request:
            rows = [row for row in rows if not row[3].startswith("Link listed on ")]
        if not target and not link_request:
            wanted = set(search_terms(request.query)) - {"previous", "topic", "price", "duration"}
            def relevance(row):
                title_words = set(search_terms(row[2] or ""))
                content_words = set(search_terms(row[3]))
                return (len(wanted & (title_words | content_words)),
                        len(wanted & title_words), float(row[5]))
            rows = sorted(rows, key=relevance, reverse=True)[:request.limit]
        if link_request and not target:
            wanted = set(search_terms(request.query)) - {"link", "website", "url", "page", "access"}
            rows = sorted(rows, key=lambda row: (
                bool(wanted and wanted.issubset(set(search_terms(row[2])))),
                row[3].startswith("Link listed on "), float(row[5]),
            ), reverse=True)[:request.limit]
        if target and rows:
            # Retrieve the rest of the best matching page so lists do not depend on
            # which individual fragment happened to rank first.
            pages: dict[tuple, list] = {}
            for row in rows:
                pages.setdefault((row[0], row[4], row[2]), []).append(row)
            ranked_pages = sorted(
                pages.items(),
                key=lambda pair: (*list_page_score(target, pair[0][2], [r[3] for r in pair[1]]),
                                  float(pair[1][0][5])),
                reverse=True,
            )
            source_id = ranked_pages[0][0][0]
            expanded_rows = []
            for (candidate_source, url, title), fragments in ranked_pages[:12]:
                if candidate_source != source_id or not url:
                    continue
                score = list_page_score(target, title, [r[3] for r in fragments])
                if not any(score):
                    continue
                expanded = await self.connection.execute(
                    """
                    select source_id, id, coalesce(metadata->>'title', %s), content,
                           coalesce(metadata->>'canonical_url', %s), 0.0
                    from public.document_chunks
                    where organization_id = %s and chatbot_id = %s and source_id = %s
                      and coalesce(metadata->>'canonical_url', %s) = %s
                    order by ordinal
                    limit 100
                    """,
                    (title, url, request.organization_id, request.chatbot_id, candidate_source, url, url),
                )
                expanded_rows.extend(await expanded.fetchall())
                if len(expanded_rows) >= 100:
                    break
            rows = expanded_rows[:100] or ranked_pages[0][1][:request.limit]
        return [
            Evidence(
                source_id=str(row[0]),
                chunk_id=str(row[1]),
                title=row[2],
                content=row[3],
                url=row[4],
                score=float(row[5]),
                citation_id=str(uuid5(NAMESPACE_URL, f"{row[0]}:{row[4]}")) if row[4] else None,
            )
            for row in rows
        ]
