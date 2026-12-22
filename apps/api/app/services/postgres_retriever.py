"""PostgreSQL full-text retrieval constrained to one assistant's ready sources."""

from collections.abc import Sequence
import re
from uuid import NAMESPACE_URL, uuid5

from app.services.contracts import Evidence, RetrievalRequest
from app.services.question_understanding import retrieval_terms


class PostgresFullTextRetriever:
    def __init__(self, connection) -> None:
        self.connection = connection

    async def retrieve(self, request: RetrievalRequest) -> Sequence[Evidence]:
        terms = retrieval_terms(request.query)
        catalog_request = re.search(
            r"\b(?:courses? offered|(?:what|which|list|short list of)\b.{0,35}\bcourses|"
            r"courses? (?:can I|do you)|course catalog)\b",
            request.query,
            re.I,
        )
        if catalog_request:
            terms = list(dict.fromkeys(terms + ["course", "courses", "training", "program", "programs"]))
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
            (query_terms, request.organization_id, request.chatbot_id, request.limit),
        )
        rows = await cursor.fetchall()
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
