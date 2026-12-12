# [S001][R-04] Market Research & Competitor Analysis — Onyx (Danswer)

| Thuộc tính | Nội dung |
| --- | --- |
| Dự án | DocumentAssistant |
| PBI | [PBI-001 — Market Research & Competitor Analysis](https://trello.com/c/Szgx0sFq) |
| Sprint / Task | S001 / R-04 |
| Owner đề xuất | Hiếu Trần |
| Reviewer đề xuất | Phuc Hau |
| Trạng thái | **Tested — Ready for Review** |
| Phiên bản | 0.2 — Desk research & Hands-on test (Azure VM) |
| Ngày khảo sát nguồn công khai | 10/12/2026 (UTC+7) |
| Ngày thực nghiệm | 12/12/2026 (UTC+7) |
| Hạn bản nháp / hoàn tất | 09/12/2026 22:00 / 10/12/2026 22:00 (UTC+7), chờ nhóm xác nhận |
| Docs PR / Reviewer feedback | TBD — chưa tạo PR, chưa review |

## 1. Thông tin ứng dụng

| Tiêu chí | Kết quả |
| --- | --- |
| Tên | Onyx (tên cũ: Danswer) |
| Website | https://www.onyx.app/ |
| Tài liệu / GitHub | https://docs.onyx.app/ · https://github.com/onyx-dot-app/onyx |
| Nền tảng | Web app (self-hosted qua Docker/Kubernetes hoặc Cloud SaaS); chưa xác minh ứng dụng native desktop/mobile |
| Nhà cung cấp | Onyx (dự án mã nguồn mở MIT cho Community Edition; có gói thương mại Cloud/Enterprise) |
| Nhóm người dùng mục tiêu | Nhóm nghiên cứu, tổ chức, doanh nghiệp cần tìm kiếm nội bộ và hỏi đáp AI có phân quyền trên kho tài liệu riêng |
| Định vị | Nền tảng Enterprise Search & Agentic RAG mã nguồn mở, kết nối kho tài liệu nội bộ với nhiều mô hình LLM kèm cơ chế phân quyền và trích dẫn nguồn |

**Lý do lựa chọn:** Trong khi Zotero (`R-01`) đại diện cho quản lý tài liệu học thuật/trích dẫn và Paperguide (`R-05`), Anara (`R-03`) đại diện cho AI Research Assistant dạng SaaS, thì **Onyx** lấp khoảng trống kỹ thuật quan trọng nhất trong định hướng của DocumentAssistant: **phân quyền nhất quán trong RAG (Permission-Aware RAG)**, **pipeline nhập tài liệu & Hybrid Search (`BM25` + `Vector`)**, **trích dẫn từng đoạn nguồn**, và khả năng **self-host / dùng LLM local** để kiểm soát chi phí AI. Không trùng ứng viên với các thành viên khác (cần xác nhận tại Planning).

## 2. Vấn đề giải quyết và workflow chính

### 2.1. Business problem và giá trị người dùng

Các pain point dưới đây tổng hợp từ tài liệu công bố của Onyx, đối chiếu với bài toán của DocumentAssistant:

| Pain point | Cách Onyx hỗ trợ | Business value dự kiến |
| --- | --- | --- |
| Dữ liệu phân tán ở nhiều nơi (PDF, Drive, Notion, Slack, Wiki) | Hơn 40 connectors đồng bộ liên tục + upload trực tiếp | Tập trung hóa tri thức vào một điểm tìm kiếm duy nhất |
| Tìm kiếm từ khóa truyền thống bỏ sót ngữ nghĩa | Hybrid Indexing (`BM25` + `Vector embeddings`) | Tăng độ chính xác truy xuất cả từ khóa chính xác lẫn ngữ nghĩa |
| Rủi ro rò rỉ dữ liệu khi dùng AI chung | Permission-Aware Connectors đồng bộ quyền từ nguồn gốc và lọc ngay lúc truy vấn | Người dùng chỉ thấy kết quả RAG từ tài liệu được phép xem |
| AI trả lời thiếu căn cứ, khó kiểm chứng | Inline citations liên kết tới đúng đoạn văn bản/tài liệu gốc | Tăng độ tin cậy, dễ kiểm tra chéo |
| Chi phí API AI cao và lo ngại bảo mật đám mây | Self-host (Docker/K8s), hỗ trợ LLM local (Ollama, vLLM, LiteLLM) | Chủ động hạ tầng, bảo mật dữ liệu và tối ưu chi phí |

### 2.2. Workflow theo tài liệu hướng dẫn

1. Triển khai Onyx (self-host bằng Docker/Kubernetes hoặc dùng bản Cloud) và cấu hình mô hình LLM/Embedding (cloud hoặc local).
2. Kết nối nguồn dữ liệu qua Connectors (Google Drive, Notion, SharePoint, GitHub...) hoặc tải lên tài liệu trực tiếp (PDF, Word, Markdown...).
3. Hệ thống chạy pipeline phân tích tài liệu, chia đoạn (chunking), tạo vector embedding và lập chỉ mục hybrid kèm metadata phân quyền.
4. Người dùng đặt câu hỏi trên giao diện chat hoặc tìm kiếm; hệ thống lọc theo quyền truy cập, truy xuất đoạn liên quan và sinh câu trả lời kèm inline citations.
5. Người dùng click vào citation để kiểm tra đoạn văn bản gốc, hoặc dùng luồng Deep Research để tổng hợp báo cáo từ nhiều tài liệu.

### 2.3. Trải nghiệm thực tế

**Đã thực nghiệm trực tiếp (12/12/2026)** với **Onyx Community Edition `v5.2.3`** triển khai bằng Docker Compose trên **Microsoft Azure VM**:

- **Môi trường triển khai (Azure VM):**
  - **Cấu hình:** `Standard_D4s_v4` (4 vCPU, **16 GB RAM**, ổ đĩa 64 GB, Ubuntu Server 24.04 LTS) tại region `japaneast` (Resource Group `rg-onyx-test`), mở port `80` và `3000`.
  - **Triển khai Docker:** Chạy cụm container đầy đủ (`relational_db`, `opensearch`, `cache`, `inference_model_server`, `indexing_model_server`, `api_server`, `background`, `mcp_server`, `web_server`, `nginx`) kèm `--profile s3-filestore` (`minio`, `object-store`) và biến `USER_AUTH_SECRET` trong `.env`.
  - **Kết nối LLM:** Cấu hình qua `Custom Models (LiteLLM-compatible providers)` kết nối **Groq** với model `openai/gpt-oss-20b`.
- **Ghi nhận rào cản tiếp cận thực nghiệm:**
  - **Máy cá nhân 8 GB RAM (Windows + Docker Desktop):** `onyx-stack-api_server-1` liên tục bị hệ thống `Killed` (OOMKill) ngay khi khởi động do cụm service quá nặng.
  - **Onyx Cloud:** Yêu cầu link mời/tạo workspace từ Onyx team, không cho tự đăng ký trực tiếp bằng email cá nhân tại trang đăng nhập.

![Giao diện chính Onyx v5.2.3 trên Azure VM](evidence/R-04-onyx/MainUI.png)

![Cấu hình kết nối Custom Models qua LiteLLM](evidence/R-04-onyx/ConnectToModel.png)

## 3. Bảng đối chiếu tính năng

Quy ước: **Có (DOC)** = có tài liệu chính thức mô tả; **Không** = không thuộc phạm vi sản phẩm; **Chưa xác minh** = chưa đủ căn cứ. Tất cả dòng dưới đây đều dựa trên tài liệu công bố, chưa thực nghiệm.

| ID | Tiêu chí | Trạng thái | Mô tả / điều kiện |
| --- | --- | --- | --- |
| F01 | Nhập và quản lý tài liệu | Có (DOC) | Upload file trực tiếp (PDF, v.v.) và 40+ connectors (Drive, Notion, SharePoint, Confluence...) |
| F02 | Metadata | Có (DOC) | Lưu metadata nguồn, quyền truy cập, thời gian cập nhật; không chuyên sâu metadata học thuật (DOI/tạp chí) |
| F03 | Tìm kiếm | Có (DOC) | Hybrid Search (BM25 + Vector), lọc theo nguồn và quyền |
| F04 | Tổ chức | Có (DOC) | Tổ chức theo Document Sets, Connectors, Assistants/Personas |
| F05 | Annotation | Không | Không phải trình đọc PDF chuyên dụng; không có highlight/ghi chú trực tiếp lên PDF |
| F06 | Trích dẫn | Có (DOC) | Inline citations trong câu trả lời RAG, click để xem đoạn văn bản/nguồn gốc; không hỗ trợ format trích dẫn học thuật (BibTeX/RIS) |
| F07 | AI hỏi đáp | Có (DOC) | Agentic RAG trên nhiều tài liệu, hỗ trợ Deep Research đa bước |
| F08 | Cộng tác | Có (DOC) | Chia sẻ Assistants, đồng bộ quyền nhóm/tổ chức (RBAC ở gói trả phí/Enterprise) |
| F09 | Xuất dữ liệu | Chưa xác minh | Chưa xác minh chi tiết các định dạng export báo cáo/lịch sử chat |
| F10 | Bảo mật | Có (DOC) | Permission-aware RAG, self-host hoàn toàn (MIT), hỗ trợ SSO/SAML, SCIM, audit logs ở bản Enterprise |
| F11 | Literature matrix | Không | Không có bảng trích xuất ma trận bài báo theo cột như Paperguide/Elicit |
| F12 | Tóm tắt có cấu trúc | Có (DOC) | Có thể thực hiện qua Prompt/Assistant tùy chỉnh hoặc Deep Research |
| F13 | Xử lý PDF scan / OCR | Chưa xác minh | Cần kiểm chứng khả năng OCR tiếng Việt/Anh trên file PDF scan |
| F14 | Kiểm tra trùng lặp bản thảo | Không | Không có tính năng kiểm tra đạo văn/trùng lặp bản thảo chuyên biệt |
| F15 | Dịch theo glossary | Chưa xác minh | Có thể cấu hình qua System Prompt của Assistant, chưa có cơ chế glossary chuyên biệt |
| F16 | Self-hosting | Có (DOC) | Hỗ trợ đầy đủ qua Docker / Kubernetes, kết nối Ollama/vLLM chạy offline |

## 4. Giá, giới hạn, ưu và nhược điểm

### 4.1. Gói sử dụng (Open-core model)

| Gói | Giá hiển thị | Phạm vi chính |
| --- | --- | --- |
| **Community Edition** | **$0 (MIT License)** | Self-host đầy đủ core chat, Hybrid RAG, agent workflows, code interpreter, standard connectors |
| **Cloud Business** | **$20 / user / tháng** (thanh toán năm) | Bản managed cloud, tích hợp chuẩn, Google OAuth, RBAC, usage dashboards |
| **Enterprise Edition** | Báo giá riêng | OIDC/SAML SSO, SCIM, triển khai on-premise/region riêng, white-label, audit logs, hỗ trợ riêng |

*Lưu ý:* Với bản Community Edition tự host, chi phí phần mềm bằng $0 nhưng nhóm/tổ chức phải tự chịu chi phí hạ tầng (RAM/CPU/GPU nếu chạy LLM local) hoặc chi phí API LLM bên thứ ba (OpenAI, Gemini, Claude...).

### 4.2. Ưu và nhược điểm dựa trên evidence tài liệu

| Nhận định | Căn cứ | Ý nghĩa đối với DocumentAssistant |
| --- | --- | --- |
| **Ưu:** Permission-Aware RAG đồng bộ quyền từ nguồn | Tài liệu kiến trúc Onyx | Hình mẫu trực tiếp để thiết kế phân quyền cá nhân/dự án/đơn vị nhất quán từ file đến ngữ cảnh RAG |
| **Ưu:** Hybrid Search (`BM25` + `Vector`) + Inline Citations | Tài liệu RAG Onyx | Tham khảo cách nâng cao độ chính xác truy xuất và hiển thị bằng chứng từng đoạn |
| **Ưu:** Mã nguồn mở MIT, hỗ trợ LLM local (Ollama/vLLM) | GitHub Onyx | Cho phép đọc code tham khảo kiến trúc pipeline và kiểm soát chi phí AI |
| **Hạn chế:** Không có trình đọc PDF, annotation, metadata học thuật | Định vị Enterprise Search | Không thể dùng thay thế phần quản lý tài liệu/đọc PDF như Zotero; DocumentAssistant cần tự xây hoặc kết hợp |
| **Hạn chế:** Yêu cầu hạ tầng nặng khi self-host | Thực nghiệm trên Windows 8 GB RAM (OOMKill) & Azure VM 16 GB RAM | Cần tối thiểu ~16 GB RAM để chạy ổn định cả stack; nhóm cần cân nhắc kiến trúc gọn nhẹ hơn |

### 4.3. Bảo mật và dữ liệu

- Bản **Community Edition** cho phép triển khai hoàn toàn tại chỗ (on-premise / local), dữ liệu và vector index nằm hoàn toàn trong hạ tầng của người dùng, không gửi ra ngoài nếu kết hợp với LLM local.
- Cơ chế **Permission-Aware Connectors** đảm bảo AI không trả lời vượt quá quyền xem tài liệu của người dùng.

## 5. Giá trị tham khảo, khoảng trống và đề xuất

### 5.1. Đề xuất tính năng học hỏi cho DocumentAssistant

| Ưu tiên đề xuất | Tính năng học hỏi từ Onyx | Lý do / tiêu chí nghiệm thu gợi ý |
| --- | --- | --- |
| **P0** | **Phân quyền nhất quán trong RAG** | Lọc kết quả truy xuất theo quyền (cá nhân/dự án/đơn vị) trước khi đưa vào ngữ cảnh LLM |
| **P0** | **Hybrid Search (`BM25` + `Vector`) & Citation** | Kết hợp tìm từ khóa chính xác và ngữ nghĩa; trả về citation trỏ đúng đoạn/trang |
| **P1** | **Pipeline nhập tài liệu tách bạch & Model-agnostic** | Hỗ trợ chuyển đổi linh hoạt giữa API LLM (tốn phí) và model local (tiết kiệm chi phí) |
| **P2** | **Cơ chế Connector đồng bộ thư mục/nguồn ngoài** | Mở rộng tự động nhập tài liệu từ thư mục local hoặc dịch vụ lưu trữ |

### 5.2. Khoảng trống và cơ hội cho DocumentAssistant

- **Kết hợp Học thuật + RAG có phân quyền:** Onyx mạnh về RAG & phân quyền doanh nghiệp nhưng thiếu hẳn trải nghiệm đọc PDF có chú thích offline, quản lý metadata chuẩn và Literature Matrix. DocumentAssistant có cơ hội kết hợp sự chặt chẽ của **Zotero** (quản lý + đọc PDF) với kiến trúc **RAG phân quyền + citation** của **Onyx**.
- **Hỗ trợ tiếng Việt & đánh giá RAG:** Cần kiểm chứng độ chính xác của Hybrid Search với tiếng Việt và bổ sung bộ đo lường (`Recall@k`, `MRR`) ngay trong pipeline.

**Recommendation:** Đề xuất chọn **Onyx** làm ứng viên `R-04` để đại diện cho góc độ **kiến trúc kỹ thuật RAG, phân quyền và self-host** — bổ sung trực tiếp cho góc độ *quản lý tài liệu* (Zotero) và *AI học thuật SaaS* (Paperguide, Anara).

## 6. Nguồn chính thức, bằng chứng và kế hoạch kiểm chứng

### 6.1. Kết quả kiểm chứng thực nghiệm (Azure VM — 12/12/2026)

Thực nghiệm trên **Onyx `v5.2.3` (Community Edition)** chạy trên Azure VM `Standard_D4s_v4` (16 GB RAM) với **3 file PDF mẫu** (2 tiếng Anh: `01_rag_architecture_guide.pdf`, `02_access_control_policy.pdf`; 1 tiếng Việt: `03_tai_lieu_nghien_cuu_tieng_viet.pdf`) và model `openai/gpt-oss-20b` (Groq).

| ID | Thao tác thực hiện | Kết quả quan sát thực tế | Trạng thái |
| --- | --- | --- | --- |
| **EXP-01** | Upload 3 PDF mẫu (Anh & Việt) trực tiếp vào khung chat | Tải lên và nhận diện cả 3 file PDF thành công (xem `EXP-01.png`) | **Pass** |
| **EXP-02** | Hỏi 5 câu có đáp án trong 3 PDF (4 câu tiếng Anh, 1 câu tiếng Việt) | Trả lời chính xác **5/5 câu (100%)**, phản hồi nhanh (~1s), trích dẫn đúng tên file và mục (`§1`, `§2`), xử lý tốt cả nội dung tiếng Việt (xem `EXP-02.png`) | **Pass** |
| **EXP-03** | Hỏi 2 câu hoàn toàn ngoài nội dung 3 PDF | Hệ thống kiểm tra kho tài liệu (3 steps) và **từ chối trả lời thay vì suy đoán**, liệt kê đúng 3 file hiện có trong kho (xem `EXP-03.png`) | **Pass** |
| **EXP-04** | Kiểm tra phân quyền nâng cao với nhiều tài khoản | Chưa tạo tài khoản thứ 2 để test chéo; log khởi động xác nhận *"Enterprise Edition code is loaded. Paid features stay locked until a valid license is applied"* | **Partial / Noted** |
| **EXP-05** | Đối chiếu tài nguyên triển khai local vs Azure Cloud | Máy local 8 GB RAM bị OOMKill (`api_server` bị kill); triển khai trên Azure VM `Standard_D4s_v4` (16 GB RAM, `japaneast`) chạy ổn định, chi phí ước tính ~$0.23–$0.26/giờ | **Pass** |

**Chỉ số đo được:** `QA accuracy` = **5/5 (100%)**; `Out-of-scope refusal` = **2/2 (100%)**.

### 6.2. Evidence log

Tất cả ảnh chụp màn hình thực nghiệm được lưu tại `02-research/market/evidence/R-04-onyx/`:

| ID | Minh chứng thực tế | File đính kèm | Trạng thái |
| --- | --- | --- | --- |
| **E00a** | Giao diện chính Onyx `v5.2.3` sau khi triển khai trên Azure VM | [MainUI.png](evidence/R-04-onyx/MainUI.png) | Done |
| **E00b** | Màn hình cấu hình `Custom Models` (LiteLLM-compatible providers) | [ConnectToModel.png](evidence/R-04-onyx/ConnectToModel.png) | Done |
| **E01** | Upload 3 file PDF mẫu (Anh/Việt) cùng model `openai/gpt-oss-20b` | [EXP-01.png](evidence/R-04-onyx/EXP-01.png) | Done |
| **E02** | Kết quả trả lời chính xác 5/5 câu hỏi từ 3 PDF mẫu | [EXP-02.png](evidence/R-04-onyx/EXP-02.png) | Done |
| **E03** | Onyx từ chối trả lời 2 câu hỏi ngoài nguồn tài liệu | [EXP-03.png](evidence/R-04-onyx/EXP-03.png) | Done |

#### Hình ảnh minh chứng chi tiết

**`EXP-01` — Đính kèm 3 file PDF mẫu trên giao diện Chat (`openai/gpt-oss-20b`):**
![EXP-01 Upload 3 file PDF mẫu](evidence/R-04-onyx/EXP-01.png)

**`EXP-02` — Kết quả trả lời chính xác 5/5 câu hỏi từ kho tài liệu Việt/Anh:**
![EXP-02 Kết quả hỏi đáp 5 câu trong nguồn](evidence/R-04-onyx/EXP-02.png)

**`EXP-03` — Từ chối trả lời khi câu hỏi không có căn cứ trong tài liệu:**
![EXP-03 Từ chối câu hỏi ngoài nguồn](evidence/R-04-onyx/EXP-03.png)

### 6.3. References

- S01 — [Onyx Homepage](https://www.onyx.app/)
- S02 — [Onyx Documentation](https://docs.onyx.app/)
- S03 — [Onyx GitHub Repository (MIT License)](https://github.com/onyx-dot-app/onyx)
- S04 — [Onyx Pricing](https://www.onyx.app/pricing)

### 6.4. Điều kiện hoàn thành và review

- [x] Có ứng viên, URL và lý do lựa chọn.
- [x] Có bản desk research theo sáu mục thống nhất và nguồn chính thức.
- [ ] Nhóm xác nhận ứng viên và phân công.
- [x] Thực nghiệm và đính kèm evidence; ghi rõ trường hợp không truy cập được.
- [ ] Tạo PR vào `docs`, gắn link PR/file/evidence vào card Trello.
- [ ] Reviewer (Phuc Hau) phản hồi và xác nhận tiêu chí hoàn thành.

**Verdict hiện tại:** Ready for Review (đã hoàn tất desk research, triển khai thực nghiệm trên Azure VM và đính kèm evidence; chờ tạo PR và review). Reviewer feedback: TBD.
