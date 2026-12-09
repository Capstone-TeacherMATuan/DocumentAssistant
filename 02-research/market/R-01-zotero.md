# [S001][R-XX] Market Research & Competitor Analysis — Zotero

| Thuộc tính | Nội dung |
| --- | --- |
| Dự án | DocumentAssistant |
| PBI | [PBI-001 — Market Research & Competitor Analysis](https://trello.com/c/Szgx0sFq) |
| Sprint / Task | S001 / R-01 (chờ chốt ID) |
| Owner đề xuất | Thịnh Nguyễn Gia |
| Reviewer đề xuất | Thinh Nguyen |
| Trạng thái | **Proposed — Pending Approval** |
| Phiên bản | 0.1 — Desk research |
| Ngày khảo sát nguồn công khai | 09/12/2026 (UTC+7) |
| Hạn bản nháp / hoàn tất | 09/12/2026 22:00 / 10/12/2026 22:00 (UTC+7), chờ nhóm xác nhận |
| Docs PR / Reviewer feedback | TBD — chưa tạo PR, chưa review |


## 1. Thông tin ứng dụng

| Tiêu chí | Kết quả |
| --- | --- |
| Tên | Zotero |
| Website | https://www.zotero.org/ |
| Documentation / Support | https://www.zotero.org/support/ |
| Nền tảng | Native Desktop (Windows, macOS, Linux — Zotero 10); Web Library; Browser Connector (Chrome, Firefox, Edge, Safari); Mobile (iOS, Android — cần xác minh phạm vi tính năng bản Android hiện tại) [S01, S02, S08] |
| Nhà cung cấp | Corporation for Digital Scholarship [S01, S14] |
| Nhóm người dùng mục tiêu | Sinh viên, nghiên cứu sinh, giảng viên, nhà nghiên cứu học thuật, người tổng hợp tài liệu cần quản lý nguồn và trích dẫn chuẩn hóa |
| Định vị | Phần mềm mã nguồn mở quản lý tài liệu tham khảo, tổ chức thư viện local-first, đọc/ghi chú và tự động hóa trích dẫn [S01, S08] |

**Lý do lựa chọn:** 
- Zotero được đề xuất khảo sát theo gợi ý của giảng viên và là cbenchmark đại diện cho nhóm công cụ **quản lý thư viện tài liệu & trích dẫn truyền thống (local-first, mở rộng cao)**. 
- Khác với các công cụ AI-first, Zotero giải quyết tập trung vào thu thập đa nguồn, chuẩn hóa metadata, tổ chức không nhân bản tệp, liên kết ngược từ ghi chú về trang PDF và trích dẫn CSL (Citation Style Language).

## 2. Vấn đề giải quyết và workflow chính

### 2.1. Business problem và giá trị người dùng

Các pain point dưới đây là giả thuyết nghiệp vụ suy ra từ chức năng sản phẩm, chưa được xác nhận qua phỏng vấn người dùng DocumentAssistant.

| Pain point | Cách Zotero hỗ trợ | Business value dự kiến |
| --- | --- | --- |
| Tài liệu PDF và nguồn web nằm rải rác, tên file khó quản lý | Zotero Connector (1-click), kéo thả PDF, tự động đổi tên file theo metadata [S03, S04] | Giảm thời gian thu thập, chuẩn hóa thư viện ngay từ đầu vào |
| Mất công nhập lại thông tin thư mục (tác giả, năm, DOI...) | Translators trên trình duyệt và Retrieve PDF Metadata theo DOI/ISBN [S03, S04] | Hạn chế sai sót thủ công, dễ tra cứu về sau |
| Phân loại một tài liệu vào nhiều chủ đề gây trùng lặp file | Collections dạng playlist (tham chiếu SQLite), Colored Tags, Saved Searches [S05, S06] | Tổ chức linh hoạt mà không tốn thêm dung lượng lưu trữ |
| Ghi chú đọc hiểu bị tách rời khỏi vị trí gốc trong PDF | Trình đọc tích hợp (PDF/EPUB/Snapshot), kéo thả highlight vào Note có deep link về trang gốc [S07, S08] | Truy vết nhanh khi nghiên cứu tài liệu |
| Định dạng trích dẫn và danh mục tham khảo thủ công dễ sai chuẩn | Plugin Word/LibreOffice/Google Docs với hơn 10.000 mẫu CSL [S09, S10] | Tự động hóa trích dẫn, đổi chuẩn (APA/IEEE...) |
| Lo ngại phụ thuộc nhà cung cấp hoặc mất dữ liệu | Kiến trúc local-first, mã nguồn mở AGPLv3, xuất chuẩn mở (BibTeX/RIS) và WebDAV [S12, S13, S16] | Bảo toàn quyền sở hữu dữ liệu dài hạn, linh hoạt lưu trữ |

### 2.2. Workflow theo tài liệu hướng dẫn

1. **Thu thập (Capture):** 
- Lưu bài báo/trang web qua Zotero Connector (dựa trên hệ thống Translators)
- Nhập bằng mã định danh (`DOI`, `ISBN`, `PMID`, `arXiv ID`) để Zotero tự truy vấn thông tin từ các cơ sở dữ liệu học thuật quốc tế
- Kéo thả tệp PDF/EPUB trên máy tính vào Zotero Desktop
- Nhập danh mục tài liệu có sẵn từ định dạng chuẩn như BibTeX/RIS [S03].
2. **Chuẩn hóa Metadata:** Hệ thống chạy *Retrieve Metadata for PDF* để tạo mục cha (*Parent Item*) chứa đầy đủ trường thư mục, gắn PDF làm mục con (*Child Attachment*) và tự động đổi tên tệp theo quy tắc chuẩn [S04]. (Với các tài liệu scan chưa qua OCR, tài liệu mang tính nội bộ,... Hệ thống không thể nhận diện metadata sẽ để người dùng tự tạo mục cha, nhập tay metadata)
- *Retrieve Metadata for PDF*: Zotero Clients sẽ gửi 1 vài trang đầu (text) của tài liệu lên Zotero web service để thực hiện bóc tách và xác định DOI, ISBN để xác định metadata hoặc tìm kiếm dữ liệu để xác định thông tin từ kho metadata đã biết trong Crossref.
3. **Tổ chức & Tìm kiếm:** Phân loại tài liệu vào nhiều Collections/Subcollections mà không nhân bản tệp, gắn thẻ (hỗ trợ 9 Colored Tags gắn phím tắt), liên kết *Related Items*, gộp *Duplicate Items* và lọc bằng *Saved Searches* (kết hợp metadata + full-text PDF) [S05, S06].
4. **Đọc & Ghi chú:** Mở trực tiếp PDF/EPUB/Web Snapshot trong trình đọc đa tab nội bộ; highlight, khoanh vùng ảnh/bảng biểu và kéo thả sang *Item Note* kèm trích dẫn tự động và liên kết ngược về đúng trang gốc [S07, S08].
5. **Trích dẫn & Xuất bản:** Chèn trích dẫn nội văn (*Add/Edit Citation*), chèn ghi chú (*Add Note*) và sinh danh mục tài liệu tham khảo (*Add/Edit Bibliography*) trực tiếp trong Word, LibreOffice hoặc Google Docs; đổi chuẩn trích dẫn bất kỳ lúc nào qua *Document Preferences* [S09, S10].
6. **Đồng bộ & Cộng tác:** Đồng bộ metadata/notes miễn phí không giới hạn (*Data Sync*) tách biệt với đồng bộ tệp đính kèm (*File Sync* ); chia sẻ thư viện chung qua *Group Libraries* [S11, S13].
- *File Sync*: Đồng bộ tệp đính kèm (PDF/EPUB/Snapshot) qua Zotero Storage (miễn phí 300 MB) hoặc cấu hình trỏ sang máy chủ WebDAV tự quản trị (chỉ áp dụng cho thư viện cá nhân).
- *Group Libraries*: Cho phép tạo thư viện chung để share giữa các người dùng, phân quyền truy cập (Owner, Admin, Member), quyền thao tác (Reading, Library Editing, File Editing). Group Library không hỗ trợ WebDAV, bắt buộc phải dùng Zotero Storage.
Nguồn: [S03–S13]. Đây là luồng nghiệp vụ tổng hợp từ tài liệu hướng dẫn chính thức, không phải kết quả thao tác trực tiếp hoặc sơ đồ kiến trúc nội bộ.

### 2.3. Trải nghiệm thực tế

**Not yet tested.** Chưa thực hiện phiên cài đặt và kiểm thử trực tiếp trên Zotero 10 Desktop và Zotero Connector. Chưa đo tỷ lệ nhận diện metadata thành công trên tệp PDF tiếng Việt/không có DOI, tốc độ lập chỉ mục toàn văn, hay mức độ ổn định của plugin Google Docs/Word. Kịch bản kiểm chứng nằm ở mục 6.

## 3. Bảng đối chiếu tính năng

Quy ước: **Có (DOC)** = có tài liệu chính thức mô tả (cập nhật theo Zotero 10); **Không** = nguồn xác nhận không hỗ trợ trong phạm vi sản phẩm gốc; **Chưa xác minh** = chưa đủ căn cứ. DOC không đồng nghĩa đã chạy thử. Tất cả dòng dưới đây đều chưa thực nghiệm.

| ID | Tiêu chí | Trạng thái | Mô tả / điều kiện | Nguồn |
| --- | --- | --- | --- | --- |
| F01 | Nhập và quản lý tài liệu | Có (DOC) | Kéo thả PDF/EPUB, lưu web qua Connector (Safari Connector cải tiến hỗ trợ auto proxy), nhập qua DOI/ISBN/PMID/arXiv và BibTeX/RIS/EndNote XML; hỗ trợ **Undo/Redo** và sửa lỗi tải tệp > 2 GB | S03, S08, S17 |
| F02 | Metadata | Có (DOC) | Tự bóc tách từ web (Translators) và PDF (Retrieve Metadata qua Zotero Web Service); bổ sung **Batch editing** sửa nhiều mục cùng lúc (chưa áp dụng cho item type, creators, tags); độ chính xác tài liệu tiếng Việt chưa đo | S03, S04, S08 |
| F03 | Tìm kiếm | Có (DOC) | **Advanced Search** tích hợp ngay trong cửa sổ chính (hỗ trợ nhóm điều kiện lồng nhau, lọc xuyên cấp độ item/attachment/annotation/note, toán tử is empty/not empty); tìm kiếm **không phân biệt dấu (accent-insensitive)**; tìm kiếm toàn văn (full-text) tăng tốc và hỗ trợ đồng bộ chỉ mục; chưa có semantic search mặc định | S06, S08, S17 |
| F04 | Tổ chức | Có (DOC) | Collections/Subcollections (không nhân bản tệp), hỗ trợ **chọn nhiều Collection/Library cùng lúc** để xem và tìm gộp; hiển thị **Annotations ngay trong danh sách tài liệu**; Tags (9 thẻ màu), Related Items, gộp Duplicate Items (hiển thị Abstract khi gộp) và Undo/Redo | S05, S08, S17 |
| F05 | Annotation | Có (DOC) | Trình đọc tích hợp cho PDF, EPUB, Web Snapshot: highlight nhiều màu, gạch chân, sticky note, khoanh vùng ảnh/bảng, ink (lưu trong DB không làm hỏng file gốc); bổ sung **Reading Mode cho PDF** (văn bản chảy dòng đồng bộ annotation) và **Read Aloud** thông minh (bỏ qua header/footer/trích dẫn/bảng) | S07, S08, S17 |
| F06 | Trích dẫn | Có (DOC) | Plugin Word, LibreOffice, Google Docs qua Citeproc-js (>10.000 chuẩn CSL); hộp thoại trích dẫn hợp nhất (List/Library mode) kèm **Citation Preview Pane**; liên kết ngược từ Note về trang PDF gốc | S07, S08, S09, S10 |
| F07 | AI hỏi đáp | Không | Bản gốc không tích hợp AI tóm tắt hay hỏi đáp (Chat with PDF); có thể mở rộng qua plugin cộng đồng hoặc kết nối trợ lý AI ngoài (MCP) thông qua **Local API** (hỗ trợ quyền ghi kèm API key trên Zotero 10) | S01, S08, S17 |
| F08 | Cộng tác | Có (DOC) | Group Libraries (Public Open/Closed, Private) chia sẻ tài liệu và ghi chú theo phân quyền cấp thư viện (Owner/Admin/Member); không hỗ trợ real-time co-editing/chat; dung lượng tệp tính vào gói Zotero Storage của Owner (không dùng WebDAV) | S11, S13 |
| F09 | Xuất dữ liệu | Có (DOC) | Xuất thư viện ra BibTeX, BibLaTeX, RIS, CSL JSON, EndNote XML, Zotero RDF, CSV; xuất PDF kèm lớp annotation | S07, S12 |
| F10 | Bảo mật | Có (DOC), không E2EE | Mã nguồn mở (AGPLv3), local-first, truyền tải HTTPS/TLS, lưu trữ cloud mã hóa AES-256 nhưng **không có E2EE** và không mã hóa file cục bộ; bổ sung bảo vệ chống web phát hiện/kích hoạt Zotero cục bộ; hỗ trợ WebDAV tự quản trị; chưa audit độc lập | S13, S14, S16, S17 |
| F11 | Literature matrix | Không | Không hỗ trợ trích xuất bảng so sánh đa tài liệu bằng AI theo cột tùy chỉnh; chỉ hỗ trợ tạo báo cáo danh mục (Generate Report) hoặc tùy biến cột metadata | S05, S08 |
| F12 | Tóm tắt có cấu trúc | Không | Không có AI tạo tóm tắt tự động theo trường nghiên cứu; người dùng tự tổng hợp thủ công qua Item Notes | S07 |
| F13 | Xử lý PDF scan/bảng/hình | Không (OCR) / Có (hiển thị & thủ công) | Bản gốc vẫn không tích hợp OCR tự động cho PDF scan (cần công cụ ngoài hoặc plugin); **Reading Mode** giữ nguyên bảng biểu/hình ảnh gốc trong bố cục đọc chảy dòng và vẫn hỗ trợ khoanh vùng ảnh/bảng thủ công vào Note | S04, S07, S08 |
| F14 | Kiểm tra đạo văn | Không | Không tích hợp chức năng kiểm tra đạo văn | S01 |
| F15 | Phát hiện trùng lặp ngữ nghĩa bản thảo | Không | Chỉ phát hiện bản ghi trùng metadata trong thư viện (Duplicate Items), không kiểm tra trùng lặp ngữ nghĩa văn bản | S05 |
| F16 | Dịch theo glossary | Không | Bản gốc không tích hợp tính năng dịch hoặc áp glossary thuật ngữ | S01, S07 |
| F17 | Self-hosting | Chưa xác minh | Lưu trữ cục bộ (local-first) và hỗ trợ tự host tệp đính kèm qua WebDAV (Nextcloud, NAS...); mã nguồn server đồng bộ mở nhưng việc tự triển khai toàn bộ Data Server chưa kiểm chứng | S13, S16 |

## 4. Giá, giới hạn, ưu và nhược điểm

### 4.1. Gói sử dụng

Phần mềm Zotero Desktop, Zotero Connector, lưu trữ cục bộ và **đồng bộ dữ liệu metadata/notes (Data Sync)** là **miễn phí không giới hạn** [S13, S15]. Chi phí chỉ phát sinh khi người dùng muốn mở rộng dung lượng đồng bộ tệp đính kèm (PDF/EPUB/Snapshot) trên máy chủ **Zotero Storage** [S15].

> **Lưu ý xác minh:** Các mức giá gói trả phí dưới đây là thông tin tham khảo từ tài liệu công khai trước đó, trên `zotero.org/storage` [S15].
| Gói | Dung lượng Zotero Storage | Giá tham khảo | Giới hạn chính |
| --- | --- | ---: | --- |
| Free | 300 MB | $0 | Không giới hạn lưu cục bộ & đồng bộ metadata; giới hạn 300 MB tệp đính kèm trên cloud Zotero |
| 2 GB | 2 GB | ~$20/năm | Đồng bộ tệp đính kèm cá nhân & Group Libraries do tài khoản sở hữu |
| 6 GB | 6 GB | ~$60/năm  | Đồng bộ tệp đính kèm cá nhân & Group Libraries do tài khoản sở hữu |
| Unlimited | Không giới hạn | ~$120/năm | Đồng bộ tệp đính kèm cá nhân & Group Libraries không giới hạn dung lượng |
| Institution | Không giới hạn theo tổ chức | Báo giá dựa theo số FTE tương ứng ($2.450 cho 500 FTE đầu tiên, phí bổ sung cho mỗi FTE tăng thêm. | Quản lý tập trung theo tên miền tổ chức hoặc nhóm nghiên cứu |
| Lab | Không giới hạn theo tổ chức | $450 với số lượng người dùng từ 15 trở xuống; với mỗi người dùng vượt quá con số 15, mức phí là 30 USD/người. Mức phí này giảm xuống còn 20 USD/người sau 50 người dùng đầu tiên, và còn 10 USD/người đối với số lượng vượt quá 100 người dùng.  | Quản lý tập trung theo tên miền tổ chức hoặc nhóm nghiên cứu |


**Phương án miễn phí thay thế:** Người dùng có thể cấu hình đồng bộ tệp đính kèm cho **My Library** miễn phí qua máy chủ **WebDAV** bên thứ ba (như Koofr, Nextcloud, NAS cá nhân) mà không cần mua Zotero Storage. Giới hạn: WebDAV **không áp dụng cho Group Libraries** [S13].

### 4.2. Ưu và nhược điểm dựa trên evidence tài liệu

| Nhận định | Căn cứ | Ý nghĩa đối với DocumentAssistant |
| --- | --- | --- |
| Ưu: mã nguồn mở, local-first, không vendor lock-in | S12, S16 | Tham chiếu chuẩn xuất/nhập dữ liệu mở (BibTeX, RIS, Markdown) để tạo niềm tin cho người dùng |
| Ưu: tổ chức đa chiều (playlist Collection) và liên kết ngược Note ↔ PDF | S05, S07 | Thiết kế UX đọc hiểu cần giữ truy vết chính xác giữa ghi chú/câu trả lời và vị trí gốc trong tài liệu |
| Ưu: hệ sinh thái trích dẫn CSL và plugin Word/Google Docs rất mạnh | S09, S10 | Xác định rõ phạm vi: thay vì xây lại toàn bộ engine trích dẫn phức tạp, có thể tích hợp/xuất chuẩn tương thích Zotero |
| Hạn chế: không có AI hỏi đáp, tóm tắt hay tìm kiếm ngữ nghĩa mặc định | S01, S06, S08 | Đây là khoảng trống cho DocumentAssistant để tích hợp các tính năng AI nhằm tạo khác biệt |
| Hạn chế: dung lượng đồng bộ cloud miễn phí thấp (300 MB), cấu hình WebDAV khó với người dùng phổ thông | S13, S15 | Cần thiết kế kiến trúc lưu trữ và quota hợp lý, thân thiện ngay từ đầu |
| Hạn chế: phụ thuộc DOI/metadata chuẩn; không có OCR tích hợp cho PDF scan | S04, S07 | Tài liệu tiếng Việt, báo cáo nội bộ, slide hoặc bản scan là điểm yếu của Zotero |

### 4.3. Bảo mật và dữ liệu

Theo Privacy Policy và tài liệu kỹ thuật của Zotero [S13, S14, S16]:
- Zotero là phần mềm mã nguồn mở (giấy phép AGPLv3), hoạt động theo mô hình **local-first**: người dùng có thể sử dụng hoàn toàn ngoại tuyến mà không cần tạo tài khoản hay gửi dữ liệu lên máy chủ Zotero.
- Khi bật đồng bộ, dữ liệu được truyền qua giao thức mã hóa **HTTPS**; người dùng có thể tách tệp đính kèm sang máy chủ **WebDAV** tự quản trị để không lưu file PDF trên máy chủ Zotero [S13].
- Corporation for Digital Scholarship công bố không bán dữ liệu người dùng và chỉ xử lý dữ liệu để vận hành dịch vụ đồng bộ/nhóm [S14].
- **Chưa xác minh:** Chưa có kiểm toán bảo mật độc lập; chưa xác minh hỗ trợ mã hóa đầu-cuối (E2EE) cho dữ liệu lưu trên Zotero Storage và chưa kiểm tra các chứng chỉ tuân thủ doanh nghiệp (như SOC 2/ISO 27001). Không đưa tài liệu mật hoặc dữ liệu cá nhân nhạy cảm lên Group Library công khai khi thử nghiệm.

## 5. Giá trị tham khảo, khoảng trống và đề xuất

### 5.1. Đề xuất tính năng cho DocumentAssistant

Mức ưu tiên dưới đây là đề xuất BA, chưa phải backlog đã chốt. Cần xác nhận persona, nhu cầu, effort và chi phí AI với nhóm.

| Ưu tiên đề xuất | Tính năng | Lý do / tiêu chí nghiệm thu gợi ý |
| --- | --- | --- |
| P0 | Nhập tài liệu đa nguồn & tự động bóc tách metadata (có hỗ trợ chỉnh sửa tay linh hoạt) | Kéo thả PDF hoặc nhập DOI/URL tự điền thông tin; vẫn lưu và phân loại tốt tài liệu không có DOI (tài liệu tiếng Việt, slide, báo cáo) |
| P0 | Tổ chức đa chiều (Multi-collection + Tags) không nhân bản tệp | Một tài liệu thuộc nhiều nhóm chủ đề cùng lúc; tìm kiếm nhanh theo metadata và nội dung toàn văn |
| P0 | Đọc tài liệu & Hỏi đáp AI có liên kết ngược (Deep linking) về đúng trang/đoạn PDF | Kết hợp ưu điểm deep link của Zotero với AI Q&A: bấm vào citation mở đúng vị trí nguồn để kiểm chứng |
| P1 | Tìm kiếm ngữ nghĩa (Semantic Search) kết hợp từ khóa | Khắc phục giới hạn tìm từ khóa cứng của Zotero, cho phép tìm tài liệu theo ý nghĩa/câu hỏi tự nhiên |
| P1 | Tương thích chuẩn mở (Import/Export BibTeX, RIS, Markdown) | Cho phép người dùng đang dùng Zotero dễ dàng chuyển tài liệu vào DocumentAssistant hoặc xuất trích dẫn ngược ra ngoài |
| P1 | Trình đọc tích hợp kèm Highlight & Tổng hợp Ghi chú có trích dẫn | Cho phép người dùng vừa đọc chủ động vừa nhờ AI tóm tắt/giải thích đoạn được chọn |
| P2 | OCR tự động cho PDF scan & tài liệu tiếng Việt | Chỉ đưa vào sau khi xác nhận tỷ lệ tài liệu scan của nhóm người dùng mục tiêu và ngân sách xử lý |

P0/P1/P2 biểu thị thứ tự nghiên cứu, không phải cam kết triển khai.

### 5.2. Khoảng trống và cơ hội (giả thuyết cần xác nhận)

- **Khoảng trống AI đọc hiểu & tổng hợp:** Zotero dừng ở mức quản lý, đánh dấu và trích dẫn; người dùng vẫn phải tự đọc toàn bộ PDF để chắt lọc thông tin. DocumentAssistant có thể giải quyết bài toán hỏi đáp đa tài liệu có căn cứ (Grounded RAG) và tóm tắt có cấu trúc ngay trên thư viện được tổ chức chặt chẽ.
- **Tài liệu phi học thuật & tiếng Việt:** Zotero tối ưu mạnh cho bài báo quốc tế có DOI/metadata chuẩn. Với tài liệu học tập tiếng Việt, tài liệu nội bộ, file scan hoặc báo cáo kỹ thuật, trải nghiệm tự động hóa của Zotero giảm rõ rệt — đây là cơ hội để DocumentAssistant thiết kế luồng nhập liệu và OCR linh hoạt hơn.
- **Trải nghiệm tích hợp không cần cài plugin rời rạc:** Nhiều tính năng hiện đại trên Zotero (AI, dịch thuật, quản lý ghi chú nâng cao) đòi hỏi người dùng tự tìm và bảo trì plugin cộng đồng. Một quy trình khép kín, sẵn dùng sẽ giảm rào cản cho sinh viên và người dùng phổ thông.
- **Chiến lược bổ trợ thay vì thay thế hoàn toàn:** Với nhóm người dùng học thuật đã quen trích dẫn bằng Zotero trong Word/LaTeX, khả năng nhập/xuất chuẩn BibTeX/RIS giúp DocumentAssistant dễ được chấp nhận hơn.

**Recommendation:**
1. **Chốt Zotero làm ứng viên khảo sát chính thức** theo gợi ý của giảng viên vì đây là đại diện tiêu biểu cho nhóm *Reference & Library Manager*, tạo đối trọng rõ ràng với các đối thủ AI-first.
2. **Đề xuất thêm 01 ứng viên bổ sung (nếu nhóm chưa có trong danh sách và tổng số ứng viên chính thức ≤ 5):** **NotebookLM** (Google) — đại diện thuần túy cho nhóm *AI Document Q&A & Synthesis* có trích dẫn nguồn trực tiếp, giúp bao phủ trọn vẹn dải sản phẩm từ quản lý thư viện truyền thống (Zotero) → trợ lý AI đọc hiểu thuần túy (NotebookLM) → nền tảng lai tích hợp (Paperguide).

## 6. Nguồn chính thức, bằng chứng và kế hoạch kiểm chứng

### 6.1. Test plan — chưa chạy

Cài đặt Zotero 10 Desktop + Zotero Connector trên trình duyệt; chuẩn bị 2 PDF bài báo tiếng Anh có DOI, 1 PDF tài liệu tiếng Việt không có DOI, và 1 PDF scan tự tạo (tất cả đều là tài liệu được phép sử dụng). Ghi lại ngày, phiên bản phần mềm, tệp đầu vào, kết quả thực tế và ảnh chụp. Không mua gói Zotero Storage trả phí.

| ID | Thao tác dự kiến | Tiêu chí quan sát | Trạng thái |
| --- | --- | --- | --- |
| EXP-01 | Lưu 1 bài báo từ Google Scholar/arXiv bằng Zotero Connector | Connector nhận đúng metadata và tải kèm PDF/Snapshot | Not run |
| EXP-02 | Kéo thả 2 PDF tiếng Anh (có DOI) và 1 PDF tiếng Việt (không DOI) vào Zotero Desktop | Ghi nhận tỷ lệ tự bóc tách metadata thành công vs. trường hợp phải nhập tay | Not run |
| EXP-03 | Gán 1 bài báo vào 2 Collections khác nhau, gắn Colored Tag và chạy Saved Search theo từ khóa trong PDF | Tài liệu hiển thị ở cả 2 Collection không trùng file; tìm kiếm toàn văn trả đúng kết quả | Not run |
| EXP-04 | Mở PDF trong trình đọc nội bộ, highlight văn bản, khoanh vùng bảng/ảnh và kéo sang Item Note | Note hiển thị trích dẫn tự động; bấm liên kết ngược mở đúng trang và đoạn gốc | Not run |
| EXP-05 | Chèn 2 trích dẫn vào Word hoặc Google Docs, tạo Bibliography và đổi Style từ APA sang IEEE | Trích dẫn nội văn và danh mục tham khảo tự cập nhật đúng chuẩn | Not run |
| EXP-06 | Kéo thả 1 PDF scan (chưa OCR) vào Zotero và thử tìm kiếm từ khóa/highlight | Ghi nhận giới hạn thực tế với file scan (không nhận text/metadata) | Not run |
| EXP-07 | Xuất thư viện ra BibTeX (`.bib`), RIS (`.ris`) và xuất 1 PDF kèm annotation | File xuất mở được, giữ đủ trường metadata và lớp đánh dấu | Not run |
| EXP-08 | Kiểm tra Settings → Sync (Data Sync vs. File Sync/WebDAV) và trang `zotero.org/storage` | Xác nhận hạn mức 300 MB Free và biểu giá trả phí hiện hành tại ngày thực nghiệm | Not run |
| EXP-09 | Tạo thử 1 Private Group Library trên Web Library và kiểm tra phân quyền | Ghi nhận khả năng chia sẻ tài liệu/ghi chú và giới hạn dung lượng nhóm | Not run |

Chỉ số đề xuất: tỷ lệ nhận diện metadata tự động = số PDF bóc tách đúng trường cốt lõi / tổng số PDF thử nghiệm; đánh giá độ chính xác deep link (mở đúng trang/đoạn) và độ mượt khi đổi chuẩn trích dẫn. Chưa có số liệu, không gán PASS/FAIL trước khi chạy.

### 6.2. Evidence log

| ID | Minh chứng dự kiến | Trạng thái |
| --- | --- | --- |
| E01 | Giao diện Zotero 10 Desktop (3 cột), Collections, Tags và kết quả bóc tách metadata (Anh vs. Việt) | Pending |
| E02 | Popup Zotero Connector lưu tài liệu từ trình duyệt | Pending |
| E03 | Trình đọc PDF nội bộ hiển thị Highlight, khoanh vùng ảnh và Note có liên kết ngược | Pending |
| E04 | Thanh công cụ Zotero trên Word/Google Docs (Trước và Sau khi đổi chuẩn APA → IEEE) | Pending |
| E05 | Kết quả thử nghiệm với PDF scan (giới hạn OCR/metadata) | Pending |
| E06 | Cửa sổ Settings → Sync (tách Data Sync / WebDAV) và bảng giá thực tế trên `zotero.org/storage` | Pending |
| E07 | Giao diện xuất dữ liệu (BibTeX/RIS) hoặc cấu hình phân quyền Group Library | Pending |

Đường dẫn lưu ảnh đề xuất: `02-research/market/evidence/R-01-zotero/`. Chưa có thư mục/ảnh được tạo trong repo. Ảnh tài liệu của nhà cung cấp (nếu sử dụng) phải ghi rõ nguồn, không được xem là ảnh thực nghiệm. Không đưa dữ liệu cá nhân vào ảnh.

### 6.3. References

Tất cả nguồn dưới đây là tài liệu chính thức của Zotero được tổng hợp ngày 09/12/2026; một số mục (như phạm vi tính năng Android) cần truy cập trực tiếp để xác minh lại khi chạy thực nghiệm.

- S01 — [Zotero — Homepage](https://www.zotero.org/)
- S02 — [Zotero — Download](https://www.zotero.org/download/)
- S03 — [Adding Items to Zotero](https://www.zotero.org/support/adding_items_to_zotero)
- S04 — [Retrieve PDF Metadata & File Renaming](https://www.zotero.org/support/retrieve_pdf_metadata)
- S05 — [Collections and Tags](https://www.zotero.org/support/collections_and_tags)
- S06 — [Searching](https://www.zotero.org/support/searching)
- S07 — [PDF Reader and Note Editor](https://www.zotero.org/support/pdf_reader)
- S08 — [Zotero 10 Release Announcement](https://www.zotero.org/blog/zotero-10/)
- S09 — [Word Processor Integration](https://www.zotero.org/support/word_processor_integration)
- S10 — [Zotero Style Repository (CSL)](https://www.zotero.org/styles)
- S11 — [Groups](https://www.zotero.org/support/groups)
- S12 — [Exporting & Importing](https://www.zotero.org/support/kb/importing_standardized_formats)
- S13 — [Syncing & WebDAV](https://www.zotero.org/support/sync)
- S14 — [Privacy Policy](https://www.zotero.org/support/privacy)
- S15 — [Zotero Storage Pricing](https://www.zotero.org/storage)
- S16 — [Zotero Source Code (GitHub)](https://github.com/zotero/zotero)
- S17 — [Zotero Version History / Changelog](https://www.zotero.org/support/changelog)

### 6.4. Điều kiện hoàn thành và review

- [x] Có ứng viên, URL và lý do lựa chọn.
- [x] Có bản desk research theo sáu mục, nguồn chính thức và các giới hạn đã biết.
- [ ] Nhóm xác nhận ứng viên, mã task (`R-XX`) và phân công Reviewer.
- [ ] Thực nghiệm theo Test Plan (`EXP-01`–`EXP-09`), xác minh lại biểu giá `zotero.org/storage` và đính kèm evidence.
- [ ] Cập nhật báo cáo, tạo PR vào `docs`, gắn link PR/file/evidence vào card.
- [ ] Reviewer phản hồi, xử lý feedback và xác nhận tiêu chí hoàn thành.

**Verdict hiện tại:** Proposed / chưa đủ điều kiện Done. Reviewer feedback: Thinh Nguyen.