# [S001][R-04] Market Research & Competitor Analysis — Onyx (Danswer)

| Thuộc tính | Nội dung |
| --- | --- |
| Dự án | DocumentAssistant |
| PBI | [PBI-001 — Market Research & Competitor Analysis](https://trello.com/c/Szgx0sFq) |
| Sprint / Task | S001 / R-04 |
| Owner đề xuất | Hiếu Trần |
| Reviewer đề xuất | Phuc Hau |
| Trạng thái | **Proposed — Pending Approval** |
| Phiên bản | 0.1 — Desk research |
| Ngày khảo sát nguồn công khai | 10/12/2026 (UTC+7) |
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

**Not yet tested.** Chưa dựng môi trường local (Docker) hoặc dùng thử bản Cloud. Chưa đo thực tế tốc độ lập chỉ mục, độ chính xác citation trên tài liệu tiếng Việt/Anh, hay mức tiêu thụ tài nguyên. Kịch bản kiểm chứng nằm ở mục 6.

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
| **Hạn chế:** Yêu cầu hạ tầng tương đối nặng khi self-host | Kiến trúc Docker/K8s + Vector DB | Cần cân nhắc tài nguyên máy chủ nếu nhóm chọn kiến trúc tương tự |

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

### 6.1. Test plan — chưa chạy

Dự kiến dựng thử **Onyx Community Edition** qua Docker (hoặc dùng thử bản Cloud nếu có free trial) với 3 tài liệu PDF (gồm tiếng Việt và tiếng Anh) để kiểm chứng:

| ID | Thao tác dự kiến | Tiêu chí quan sát | Trạng thái |
| --- | --- | --- | --- |
| EXP-01 | Upload 3 PDF (Việt/Anh), kiểm tra trạng thái lập chỉ mục | Tài liệu được chunking và index thành công | Not run |
| EXP-02 | Hỏi 5 câu có đáp án trong PDF | Ghi số câu đúng và độ chính xác của inline citation | Not run |
| EXP-03 | Hỏi 2 câu ngoài nội dung tài liệu | Kiểm tra khả năng từ chối khi thiếu căn cứ | Not run |
| EXP-04 | Kiểm tra phân quyền với 2 tài khoản/nhóm khác nhau | Tài khoản không có quyền không thể truy xuất nội dung qua RAG | Not run |
| EXP-05 | Thử kết nối LLM local (Ollama) hoặc API key | Ghi nhận cấu hình và tài nguyên tiêu thụ | Not run |

### 6.2. Evidence log

Đường dẫn lưu ảnh đề xuất: `02-research/market/evidence/R-04-onyx/` (chưa tạo).

| ID | Minh chứng dự kiến | Trạng thái |
| --- | --- | --- |
| E01 | Giao diện upload tài liệu và trạng thái index | Pending |
| E02 | Câu trả lời RAG kèm inline citation mở đoạn nguồn | Pending |
| E03 | Kết quả kiểm thử câu hỏi ngoài nguồn | Pending |
| E04 | Kiểm thử phân quyền truy cập tài liệu | Pending |

### 6.3. References

- S01 — [Onyx Homepage](https://www.onyx.app/)
- S02 — [Onyx Documentation](https://docs.onyx.app/)
- S03 — [Onyx GitHub Repository (MIT License)](https://github.com/onyx-dot-app/onyx)
- S04 — [Onyx Pricing](https://www.onyx.app/pricing)

### 6.4. Điều kiện hoàn thành và review

- [x] Có ứng viên, URL và lý do lựa chọn.
- [x] Có bản desk research theo sáu mục thống nhất và nguồn chính thức.
- [ ] Nhóm xác nhận ứng viên và phân công.
- [ ] Thực nghiệm và đính kèm evidence.
- [ ] Tạo PR vào `docs`, gắn link PR/file/evidence vào card Trello.
- [ ] Reviewer (Phuc Hau) phản hồi và xác nhận tiêu chí hoàn thành.

**Verdict hiện tại:** Proposed / chưa đủ điều kiện Done. Reviewer feedback: TBD.
