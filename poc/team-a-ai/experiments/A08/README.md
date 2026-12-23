# A08 — Advanced RAG (context / agentic / citation graph)
Priority: P1
Status: Deferred / Not verified (design & blocker recorded; P0 tasks A04/A02/A03 prioritized first)

## Owner / reviewer
- Owner (Lead): Trần Trung Hiếu (Team A — `hieu-tran-coding`)
- Co-owner: Võ Thiện Nhân (Team A)
- Reviewer: Team B (Nguyễn Gia Thịnh / Nguyễn Hưng Thịnh)

## Requirement IDs and research question
- FR / NFR / SLO: `FR2-D05-19..24`, `FR2-D12-09..10`.
- Research question: So sánh baseline RAG (`A02`/`A04`) với multi-step/agentic RAG và đồ thị trích dẫn xác thực (verified citation graph) trên 5 tài liệu dài & 10 câu hỏi nhiều bước — chi phí token tăng bao nhiêu và có tránh được bịa cạnh (`hallucinated edges`) hay không?

## Alternatives (design note)
- **Baseline (đã có từ A02/A04):** Hybrid RRF + strict citation `[chunk_id|page=P]` + dual refusal guard.
- **Proposed P1 extension:** Multi-hop query decomposition (tối đa 2–3 bước) + verified citation graph chỉ tạo cạnh khi DOI/title trùng khớp metadata đã xác thực (`source_type = curated_academic`). Không tạo cạnh bằng LLM tự suy diễn.

## Setup (versions, machine, dataset)
- Chưa thiết lập benchmark thực nghiệm A08 trong Sprint S002.

## Reproduction commands
- Chưa có script thực nghiệm.

## Test cases and acceptance thresholds
- Không bịa cạnh trong citation graph.
- Báo cáo đầy đủ so sánh chất lượng / độ trễ / chi phí giữa baseline vs agentic.

## Actual results
- **Not executed (P1 deferred).**

## Raw evidence links
- Chưa có evidence thực đo.

## Limitations / blockers
- **Ưu tiên P0:** Team A ưu tiên hoàn tất 3 mục P0 bạn Lead (`A04`, `A02`, `A03`) trước hạn 23/12/2026 22:00 UTC+7.
- **Thiếu `LLM_API_KEY`:** Không thể đo so sánh công bằng giữa baseline RAG và multi-step/agentic RAG (cần nhiều lượt gọi LLM, đo token/cost/TTFT thực tế).

## Decision and estimated effort/cost
- **Decision:** **Chưa cam kết agentic RAG / citation graph ở S002**; giữ lại kiến trúc baseline (`A04` + `A02` + `A03`) cho đề cương và chuyển `A08` sang giai đoạn nghiên cứu tiếp theo khi có API key và dữ liệu DOI thật.
- **Estimated effort:** ~3–4 engineer-days sau khi `A02` live LLM hoàn tất.
