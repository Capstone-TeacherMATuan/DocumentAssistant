# team-a-ai

## Experiments
- [ ] A01 — P0 — Ingestion OCR multimodal *(Nhân Võ — xem nhánh `origin/poc-team-a-a01`)*
- [x] A02 — P0 — RAG citation *(Hiếu Trần — local retrieval/citation/refusal Đạt; Live LLM `NOT VERIFIED` vì chưa có `LLM_API_KEY`)*
- [x] A03 — P0 — Permission-aware RAG *(Hiếu Trần — `36/36` negative PASS, `0` leak, `8/8` positive PASS)*
- [x] A04 — P0 — Hybrid search recommendation *(Hiếu Trần — `20k` docs, `MRR=0.9667`, `p95=473.22ms`, `Recall@10=0.8560` vs `0.90`)*
- [ ] A05 — P0 — Literature matrix summary *(Nhân Võ)*
- [ ] A06 — P0 — Semantic similarity *(Nhân Võ)*
- [ ] A07 — P1 — Glossary translation metadata *(Nhân Võ)*
- [ ] A08 — P1 — Advanced RAG *(Hiếu Trần — P1 dự phòng, chưa thực nghiệm)*

Use shared code in `src/` and keep raw results per experiment under `experiments/<ID>/evidence/`.

## Shared stack (A04 / A02 / A03)
- Database: Docker PostgreSQL 16 + `pgvector` (`1.0.0`) + `unaccent` (`1.1`) + `pg_trgm` (`1.6`), port `5434` (`docker-compose.yml`).
- Embedding (local, 0 VND): `intfloat/multilingual-e5-small` (384-dim).
- Security & RAG: `src/search.py`, `src/rag.py`, `src/acl.py`.
