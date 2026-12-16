-- Full-text search foundation for approved public web sources.
-- Embeddings remain optional, so early development and pilots do not require model spend.

alter table public.document_chunks
  add column if not exists search_vector tsvector
  generated always as (to_tsvector('simple', content)) stored;

create index if not exists document_chunks_search_vector_idx
  on public.document_chunks using gin (search_vector);

create unique index if not exists embedding_indexes_chatbot_provider_model_uq
  on public.embedding_indexes (organization_id, chatbot_id, provider, model);
