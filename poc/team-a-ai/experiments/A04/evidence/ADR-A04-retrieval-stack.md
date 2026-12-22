# ADR-A04 — Lựa chọn stack tìm kiếm lai (Full-text + Vector + Hybrid RRF)

- **Ngày:** 23/12/2026
- **Trạng thái:** Proposed (dựa trên evidence thực đo A04, chờ Team B review)
- **Người đề xuất:** Trần Trung Hiếu (Team A)

## Bối cảnh
DocumentAssistant cần tìm kiếm song ngữ Việt/Anh (từ khóa chính xác, mã bài báo/DOI, câu hỏi ngữ nghĩa và xuyên ngôn ngữ) cùng tính năng gợi ý tài liệu tương tự trên quy mô mục tiêu PoC **20.000 tài liệu**, đồng thời phải lọc quyền chặt chẽ theo tenant/user (A03/C02).

## Các phương án đã cân nhắc
1. **PostgreSQL 16 + `pgvector` (HNSW) + `tsvector` (`unaccent` + `simple`) + RRF** *(chọn cho PoC & MVP)*
2. **Database tách biệt (PostgreSQL + Qdrant/OpenSearch):** hiệu năng cao hơn ở quy mô hàng triệu chunks nhưng tăng chi phí vận hành và phức tạp đồng bộ ACL/revocation (A03).

## Bằng chứng thực đo (20.000 docs, 50 queries VN/EN, `intfloat/multilingual-e5-small`)
- `fulltext` alone: `Recall@10 = 0.7880`, `MRR = 1.0000`, `warm p95 = 281.49 ms` (PASS latency ≤ 1s).
- `vector_hnsw` (`m=32, ef_construction=128, ef_search=1000`): `Recall@10 = 0.8200`, `MRR = 0.9267`, `warm p95 = 115.38 ms` (khớp 100% `vector_exact`, nhanh hơn 32%).
- **`hybrid_rrf` (`candidate_k=80, rrf_k=60`)**: **`Recall@10 = 0.8560`** (vượt cả fulltext và vector đơn lẻ), **`MRR = 0.9667`**, `warm p95 = 473.22 ms` (PASS latency ≤ 2s).
- `recommendation` (20 seeds): **`Recall@10 = 0.9500`**, `P@4 = 0.9000`, `warm p95 = 247.51 ms`.

## Quyết định
Chọn **Phương án 1 (PostgreSQL 16 + `pgvector` + `tsvector` + Hybrid RRF)** cho kiến trúc MVP, kèm 3 quy tắc bắt buộc:
1. **Rebuild/tinh chỉnh HNSW (`m=32, ef_construction=128`)** và kiểm soát `hnsw.ef_search` theo recall thực đo (không dùng mặc định `ef_search=40` khi corpus có nhiều đoạn văn tương tự nhau — Run 1 & Run 2 đã chứng minh `Recall@10` sụt còn `0.028–0.040`).
2. **Dùng chung bảng `chunks` với cột ACL** để A03 thực hiện pre-filtering nguyên tử ngay trong SQL (tránh lệch dữ liệu giữa Vector DB và ACL DB).
3. **Kế hoạch đạt `Recall@10 ≥ 0.90`:** tích hợp bước **rerank (`cross-encoder`)** hoặc nâng model embedding lên `BAAI/bge-m3` ở giai đoạn phát triển tiếp theo để cải thiện truy vấn xuyên ngôn ngữ VI↔EN.

## Hệ quả & Đánh đổi
- **Ưu điểm:** Giảm chi phí & độ phức tạp vận hành (1 DB chung với Team C), hỗ trợ transactional ACL/revoke tức thời, độ trễ đáp ứng tốt SLO ở 20k docs.
- **Rủi ro / Giới hạn:** Cần theo dõi tốc độ query `hybrid_rrf` khi mở rộng lên tải 50–100 concurrent và 100k docs (chưa đo tại C07); encode hàng loạt cần GPU worker thay vì CPU.
