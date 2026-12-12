# [S001][R-03] Market Research & Competitor Analysis — Anara

| Thuộc tính | Nội dung |
| --- | --- |
| Dự án | DocumentAssistant |
| PBI | [PBI-001 — Market Research & Competitor Analysis](https://trello.com/c/Szgx0sFq) |
| Sprint / Task | S001 / R-03 |
| Owner đề xuất | Nhân Võ |
| Reviewer đề xuất | Hiếu Trần |
| Trạng thái | **Proposed — Pending Approval** |
| Phiên bản | 0.1 — Desk research |
| Ngày khảo sát nguồn công khai | 09/12/2026 (UTC+7) |
| Hạn bản nháp / hoàn tất | 09/12/2026 22:00 / 10/12/2026 22:00 (UTC+7), chờ nhóm xác nhận |
| Docs PR / Reviewer feedback | TBD — chưa tạo PR, chưa review |


## 1. Thông tin ứng dụng

| Tiêu chí | Kết quả |
| --- | --- |
| Tên | Anara (tên cũ: Unriddle) |
| Website | https://anara.com |
| Help Center | https://support.anara.com/en/ |
| Nền tảng | Web SaaS, tiện ích Anara Clipper cho trình duyệt Chrome [S-18], có ứng dụng Mac [S-17], có add-in Anara for Word |
| Nhà cung cấp | Anara Labs, Inc. |
| Nhóm người dùng mục tiêu | Sinh viên, nhà nghiên cứu khoa học, giảng viên, nhóm nghiên cứu và tổ chức R&D |
| Định vị | Không gian làm việc nghiên cứu tích hợp AI hỗ trợ quản lý tài liệu, hỏi đáp có trích dẫn trực tiếp tới đoạn văn bản gốc và tổng hợp dữ liệu dạng bảng [S01, S02] |

**Lý do lựa chọn:** Anara tập trung mạnh vào cơ chế hỏi đáp RAG có truy vết chính xác đến từng đoạn văn bản gốc (passage-level citation), trò chuyện trên phạm vi cả thư mục và trích xuất bảng tổng quan nhiều tài liệu (Views). Các năng lực này bám sát nhóm chức năng cốt lõi của DocumentAssistant; gói miễn phí cho phép thử nghiệm thực tế hầu hết luồng nghiệp vụ chính mà không yêu cầu thẻ thanh toán. Anara là đối thủ tham chiếu trực tiếp ở phân khúc nghiên cứu học thuật và đối thủ chức năng ở bài toán đọc hiểu, tổng hợp đa tài liệu.

## 2. Vấn đề giải quyết và workflow chính

### 2.1. Business problem và giá trị người dùng

Các pain point dưới đây là giả thuyết nghiệp vụ suy ra từ chức năng sản phẩm, chưa được xác nhận qua phỏng vấn người dùng DocumentAssistant.

| Pain point | Cách Anara hỗ trợ | Business value dự kiến |
| --- | --- | --- |
| Khó tổng hợp tài liệu từ nhiều nguồn định dạng khác nhau | Hỗ trợ tải lên 26 định dạng (xem [S04]), nhập bằng cách kéo thả, chọn file trên máy, nhập bằng DOI/PMID/URL, Web Clipper và kết nối với thư viện từ Zotero/Mendeley [S03, S04, S05, S06, S12] | Gom dữ liệu nghiên cứu về một thư viện tập trung |
| Mất nhiều thời gian đọc sàng lọc toàn văn PDF | Tự động sinh AI summary tại tab Details, hỗ trợ highlight đa màu và gửi đoạn bôi đen vào khung Ask chat [S07, S08] | Rút ngắn thời gian nắm bắt ý chính và định vị đoạn quan trọng |
| Thiếu tin cậy vào câu trả lời do AI tổng hợp | Mọi nhận định trong chat đều gắn inline citation mở thẳng tới trang và đoạn văn được tô sáng trên PDF gốc [S09] | Tăng khả năng kiểm chứng, giảm rủi ro ảo giác (hallucination) |
| Trích xuất số liệu so sánh nhiều bài báo thủ công | Tính năng Views chuyển thư mục thành bảng câu hỏi theo cột, tự động cập nhật khi thêm/xóa file và gắn nguồn cho từng ô [S10] | Chuẩn hóa bảng tổng quan (literature matrix) và kiểm tra nhanh bằng chứng |
| Khó duy trì trích dẫn chuẩn khi chuyển sang giai đoạn viết | Note Editor cho phép chèn trích dẫn theo 12 định dạng và export ra các định dạng Word/PDF/HTML/LaTeX, các trích dẫn sẽ được đính kèm vào bài viết khi export, được định dạng theo format cài đặt trước [S09, S11] | Giảm công sức định dạng lại tài liệu tham khảo khi xuất bản |

### 2.2. Workflow theo tài liệu hướng dẫn

1. Nhập tài liệu vào thư viện bằng cách kéo thả tệp trực tiếp, dán URL/DOI/PMID, lưu trang web qua Anara Web Clipper hoặc kết nối thư viện Zotero/Mendeley [S03, S04, S05, S06, S12].
2. Kiểm tra trạng thái trích xuất toàn văn (`Available` / `Abstract only` / `Content unavailable`), chỉnh sửa metadata tại tab Details, phân loại bằng thư mục lồng nhau và thẻ tags [S03, S07].
3. Mở tài liệu trong trình đọc hai cột (PDF bên trái, thanh công cụ AI/Notes/Details/Annotations bên phải) để đọc, highlight, ghi chú hoặc hỏi đáp ở tab Ask; bấm vào trích dẫn để đối chiếu đoạn gốc [S08, S09].
4. Mở Folder Chat để tổng hợp thông tin xuyên suốt cả thư mục, hoặc tạo **Views** để trích xuất các trường dữ liệu cố định thành bảng so sánh kèm bằng chứng từng ô [S10, S13].
5. Soạn thảo báo cáo trong Note Editor, chèn trích dẫn tự động và xuất tệp sang Word (`.docx`), PDF, HTML hoặc LaTeX (`.tex`) [S11].

### 2.3. Trải nghiệm thực tế

**Not yet tested.** Chưa có phiên khảo sát tài khoản Free. Chưa đo độ chính xác citation, thời gian xử lý, mức tiêu thụ AI credits hoặc khả năng sử dụng thực tế. Kịch bản kiểm chứng nằm ở mục 6.

## 3. Bảng đối chiếu tính năng

Quy ước: **Có (DOC)** = có tài liệu chính thức mô tả; **Không** = nguồn xác nhận không hỗ trợ trong phạm vi cụ thể; **Chưa xác minh** = chưa đủ căn cứ. DOC không đồng nghĩa đã chạy thử. Tất cả dòng dưới đây đều chưa thực nghiệm.

| ID | Tiêu chí | Trạng thái | Mô tả / điều kiện | Nguồn |
| --- | --- | --- | --- | --- |
| F01 | Nhập và quản lý tài liệu | Có (DOC) | Tải lên 26 định dạng; nhập qua URL/DOI/PMID, Web Clipper; đồng bộ Zotero/Mendeley (từ Free) và Drive/OneDrive/Notion (từ Pro) | S03, S04, S14 |
| F02 | Metadata | Có (DOC) | Tự trích xuất tiêu đề, tác giả, tạp chí, năm, DOI/ISSN/ISBN, số lượt trích dẫn, abstract; cho phép sửa thủ công; độ chính xác chưa đo | S07 |
| F03 | Tìm kiếm | Có (DOC) | Global Search tìm theo tiêu đề, nội dung, tác giả; bộ lọc thư viện theo trường metadata và thẻ tags | S19 |
| F04 | Tổ chức | Có (DOC) | Thư mục lồng nhau (nested folders), tags và phân loại quyền hiển thị thư mục (Private, Team, Shared) | S19 |
| F05 | Annotation | Có (DOC) | Highlight đa màu, thêm bình luận (comment) gắn với đoạn chọn trên PDF, tổng hợp tại tab Annotations | S08 |
| F06 | Trích dẫn | Có (DOC) | Inline citation mở trực tiếp trang và đoạn gốc được tô sáng; hỗ trợ 12 định dạng trích dẫn (Numbered, APA, Vancouver, Chicago...), cấu hình riêng cho Chat và Editor | S09 |
| F07 | AI hỏi đáp | Có (DOC) | Hỏi đáp trên 1 tài liệu (Ask tab) hoặc toàn bộ thư mục kể cả thư mục con (Folder Chat); hỗ trợ `@mentions` để giới hạn phạm vi tìm kiếm nguồn | S13, S20 |
| F08 | Cộng tác | Có (DOC), giới hạn gói | Chia sẻ thư mục theo vai trò Viewer/Editor qua link mời hoặc không gian làm việc Team; gói Plus giới hạn tối đa 5 cộng tác viên/thư mục; gói Free không hỗ trợ cộng tác thư mục | S19, S14 |
| F09 | Xuất dữ liệu | Có (DOC) | Xuất ghi chú/bản thảo sang Word (`.docx`), PDF, HTML và LaTeX (`.tex`) giữ nguyên định dạng trích dẫn; chưa xác minh xuất bảng Views sang CSV/Excel | S11 |
| F10 | Bảo mật | Có (DOC) | Trust Center công bố tuân thủ GDPR, chứng nhận ISO 27001, SOC 2 Type I và SOC 2 Type II, đang triển khai HIPAA; Enterprise Plan có SSO/SAML và SCIM; chưa audit độc lập | S14, S15 |
| F11 | Literature matrix | Có (DOC) | Tính năng Views tạo bảng theo thư mục (hàng = tệp, cột = câu hỏi kiểu Text/Number/Date/Yes-No/Single select), kèm Source evidence từng ô; giới hạn 2.000 ô/lần chạy | S10 |
| F12 | Tóm tắt có cấu trúc | Có (DOC) | Tự sinh AI-generated summary ngắn gọn trong tab Details và bảng thư viện từ toàn văn; chưa xác minh mẫu chia cố định từng phần (phương pháp/kết quả/hạn chế) | S07 |
| F13 | Xử lý PDF scan/bảng/hình | Có (DOC), giới hạn gói | OCR và nhận diện ngữ nghĩa hình ảnh chỉ mở khóa từ gói Pro trở lên; trên gói Free, PDF scan không có lớp văn bản báo lỗi `Content unavailable` | S03, S14 |
| F14 | Kiểm tra đạo văn | Chưa xác minh | Chưa tìm thấy tài liệu chính thức của Anara xác nhận công cụ kiểm tra đạo văn tích hợp | — |
| F15 | Phát hiện trùng lặp ngữ nghĩa bản thảo | Chưa xác minh | Chưa có tài liệu công bố tính năng đối chiếu trùng lặp ngữ nghĩa giữa các bản thảo | — |
| F16 | Dịch theo glossary | Chưa xác minh | Chưa có bằng chứng về cơ chế ép buộc bảng thuật ngữ chuyên ngành khi dịch | — |
| F17 | Self-hosting | Chưa xác minh | Nền tảng vận hành dạng Cloud SaaS; gói Enterprise có thỏa thuận riêng nhưng chưa thấy tài liệu triển khai tại chỗ | S14 |

## 4. Giá, giới hạn, ưu và nhược điểm

### 4.1. Gói sử dụng

Thông tin gói tính năng và cơ chế hạn mức tra cứu từ Help Center cập nhật tháng 08–09/2026 [S14, S16]; mức giá USD/người dùng đối chiếu theo dữ liệu bảng giá công khai tháng 12/2026 (thanh toán năm giảm 20% so với thanh toán từng tháng). Chưa kiểm tra trực tiếp màn hình checkout, thuế hoặc ưu đãi học thuật theo khu vực.

| Gói | Giá thanh toán năm (quy đổi tháng) | Giá thanh toán tháng | Chu kỳ hạn mức AI & mô hình | Giới hạn nhập tệp & cộng tác nổi bật |
| --- | --- | --- | --- | --- |
| Free | $0 | $0 | Làm mới theo ngày; chế độ Auto model | Tối đa 20 MB hoặc 120 trang/tệp; kết nối Zotero & Mendeley; không cộng tác thư mục |
| Plus | $8/tháng | $10/tháng | Làm mới theo tuần; chế độ Auto model | Tối đa 100 MB hoặc 600 trang/tệp; tối đa 5 cộng tác viên/thư mục; thêm kết nối cơ sở dữ liệu y sinh |
| Pro | $16/tháng | $20/tháng | Làm mới theo tuần (gấp 4 lần Plus); chọn mọi mô hình AI | Tối đa 300 MB hoặc 10.000 trang/tệp; mở khóa OCR, nhận diện ảnh, kết nối Drive/Notion/OneDrive/Teams |
| Max 5x | $80/tháng | $100/tháng | Làm mới theo tuần (gấp 5 lần Pro); chọn mọi mô hình AI | Bao gồm toàn bộ tính năng Pro + **Deep Search** nghiên cứu đa bước và kết nối X |
| Max 20x | $160/tháng | $200/tháng | Làm mới theo tuần (gấp 20 lần Pro); chọn mọi mô hình AI | Tính năng tương tự Max 5x với hạn mức sử dụng gấp 20 lần gói Pro |
| Enterprise | Báo giá riêng | Báo giá riêng | Tùy hợp đồng | Thêm SharePoint, SSO/SAML, SCIM, chứng nhận bảo mật nâng cao và kênh hỗ trợ riêng |

Thay vì đếm riêng số từ hay số lượt tải tệp, Anara gộp toàn bộ hoạt động AI (nhắn tin Ask/Agent chat, nhập tệp lập chỉ mục, chạy trích xuất Views, AI trong Note Editor, Deep Search) vào một thanh đo duy nhất hiển thị theo phần trăm (`Usage` ở góc dưới bên trái hoặc `Settings > Usage`) [S16]. Các thao tác đọc tài liệu, highlight, ghi chú, tổ chức thư mục, xem lại hội thoại cũ và dùng tính năng *Explain* không tiêu tốn hạn mức AI [S16]. Các gói trả phí có thể mua thêm credits bổ sung khi dùng vượt hạn mức tuần [S14, S16]. Cần chụp `Settings > Usage` và `Settings > Billing` khi thực nghiệm để xác nhận giao diện thực tế.

### 4.2. Ưu và nhược điểm dựa trên evidence tài liệu

| Nhận định | Căn cứ | Ý nghĩa đối với DocumentAssistant |
| --- | --- | --- |
| Ưu: Trích dẫn gắn liền đoạn gốc và hiển thị *Source evidence* cho từng ô bảng Views | S09, S10 | Chuẩn mực UX về tính minh bạch và khả năng kiểm chứng nguồn của hệ thống RAG |
| Ưu: Tách bạch rõ thao tác miễn phí (đọc, highlight, ghi chú) với thao tác tiêu thụ AI | S16 | Gợi ý thiết kế kiến trúc phân tách tác vụ cục bộ/thuần CRUD khỏi pipeline LLM để tối ưu chi phí |
| Ưu: Trạng thái xử lý tệp (`Available` / `Abstract only` / `Content unavailable`) hiển thị tường minh | S03, S04 | Nên áp dụng trạng thái pipeline rõ ràng để người dùng biết tài liệu đã sẵn sàng cho RAG hay chưa |
| Hạn chế: OCR và nhận diện hình ảnh bị khóa ở gói Free/Plus, chỉ mở từ gói Pro ($16–$20/tháng) | S03, S14 | Tạo khoảng trống nếu DocumentAssistant hỗ trợ OCR tài liệu scan và chụp ảnh ngay từ gói cơ bản |
| Hạn chế: Gói Free giới hạn tệp tối đa 20 MB / 120 trang và làm mới hạn mức theo ngày | S16 | Cần chọn bộ PDF thử nghiệm nhỏ gọn (< 20 MB, < 120 trang) để hoàn thành kịch bản kiểm thử |
| Rủi ro: Kết quả AI có thể sai hoặc chưa đầy đủ | S21 | Cần kiểm tra, đánh giá chất lượng đầu ra của AI và lưu ý rõ với người dùng luôn xác minh lại thông tin do AI cung cấp |

### 4.3. Bảo mật và dữ liệu

Trust Center của Anara [S15] công bố hệ thống tuân thủ GDPR, đạt chứng nhận ISO 27001, SOC 2 Type I và SOC 2 Type II, đồng thời đang triển khai lộ trình tuân thủ HIPAA; danh sách các đơn vị xử lý dữ liệu phụ (subprocessors) đặt tại Mỹ bao gồm các nhà cung cấp mô hình AI (như Anthropic, OpenAI/Google), hạ tầng thanh toán (Stripe) và lưu trữ đám mây (Vercel). Đây là thông tin công bố từ nhà cung cấp, chưa phải báo cáo kiểm toán độc lập. Trong quá trình khảo sát thực nghiệm, cần mở trực tiếp `https://anara.com/privacy` và `https://anara.com/terms` để đối chiếu ngày hiệu lực điều khoản, cam kết không dùng dữ liệu người dùng để huấn luyện mô hình công khai và cơ chế xóa dữ liệu sau khi đóng tài khoản. Không sử dụng tài liệu mật, dữ liệu cá nhân hoặc tệp vi phạm bản quyền trong suốt quá trình thử nghiệm.

## 5. Giá trị tham khảo, khoảng trống và đề xuất

### 5.1. Đề xuất tính năng cho DocumentAssistant

Mức ưu tiên dưới đây là đề xuất BA, chưa phải backlog đã chốt. Cần xác nhận persona, nhu cầu, effort và chi phí AI với nhóm.

| Ưu tiên đề xuất | Tính năng | Lý do / tiêu chí nghiệm thu gợi ý |
| --- | --- | --- |
| P0 | Upload/thêm tài liệu, trạng thái pipeline và quản lý metadata | Cho phép thêm tài liệu bằng nhiều phương thức: upload file (cả kéo thả và browse), thêm tài liệu bằng URL/DOI/PMID; hiển thị rõ trạng thái xử lý (`Pending` → `Indexed` / `Scan-only`); cho phép sửa metadata thủ công |
| P0 | Hỏi đáp RAG có citation trang/đoạn & phân quyền truy xuất | Bấm citation mở đúng trang và bôi đậm đoạn nguồn; lọc quyền trước khi truy xuất ngữ cảnh |
| P0 | Từ chối khi thiếu căn cứ | Câu hỏi ngoài phạm vi tài liệu trả thông báo thiếu bằng chứng, không tự suy diễn hoặc bịa citation |
| P1 | Literature matrix quy mô nhỏ (tương tự Views) | Cho phép định nghĩa cột câu hỏi, trích xuất giá trị nhiều tệp và xem đoạn trích chứng minh từng ô |
| P1 | Quản lý hạn mức (Usage meter) & tối ưu chi phí AI | Tách biệt thao tác không tốn AI (đọc, highlight, ghi chú); hiển thị phần trăm hạn mức hoặc chi phí lượt dùng |
| P2 | OCR tài liệu scan/chụp ảnh Mobile, dịch theo glossary, kiểm tra trùng lặp ngữ nghĩa | Triển khai sau khi ổn định lõi RAG và xác nhận ngân sách vận hành OCR/Embedding |

### 5.2. Khoảng trống và cơ hội (giả thuyết cần xác nhận)

- **Xử lý tài liệu scan & tiếng Việt:** Anara không hỗ trợ OCR trên gói Free/Plus; DocumentAssistant có thể tạo lợi thế bằng pipeline OCR tiếng Việt tích hợp (kể cả chụp tài liệu giấy từ Mobile) và đánh giá định lượng chất lượng truy xuất bằng bộ chỉ số `Recall@k`, `MRR`.
- **Trải nghiệm Desktop native & chú thích ngoại tuyến:** Anara hiện tập trung vào Web và hệ sinh thái Apple; việc phát triển ứng dụng Windows Desktop (WinUI 3 + WebView2/PDF.js) hỗ trợ đọc, chú thích ngoại tuyến và đồng bộ đa nền tảng là điểm khác biệt kỹ thuật rõ nét.
- **Kiểm soát phạm vi & trùng lặp học thuật:** Nhóm có thể mở rộng các tính năng chuyên sâu cho môi trường nghiên cứu/đào tạo như kiểm tra trùng lặp bản thảo (kết hợp từ khóa và ngữ nghĩa), dịch bám sát bảng thuật ngữ chuyên ngành và phân quyền nhất quán từ tệp tin đến chỉ mục vector.

**Recommendation:** Đề xuất chọn Anara làm ứng viên khảo sát vì cơ chế citation đoạn gốc, Folder Chat và bảng trích xuất Views rất sát với mục tiêu thiết kế của DocumentAssistant, đồng thời tài liệu hướng dẫn công khai chi tiết và có gói Free để thực nghiệm. Không sao chép toàn bộ tính năng thương mại; tập trung kiểm chứng độ chính xác trích dẫn và cơ chế kiểm soát nguồn trước khi chốt MVP.

## 6. Nguồn chính thức, bằng chứng và kế hoạch kiểm chứng

### 6.1. Test plan — chưa chạy

**Điều kiện sử dụng thử:** Thực hiện trên tài khoản Free, không nâng cấp gói trả phí mà không thông qua thống nhất trong nhóm.

**Tài liệu chuẩn bị:** (đảm bảo dung lượng < 20MB, < 20 trang, nên chọn các tài liệu có chủ đề liên quan đến nhau)
- `DOC-EN`: 1 tài liệu/bài báo khoa học tiếng Anh dạng PDF
- `DOC-VN`: 1 tài liệu/bài báo khoa học tiếng Việt dạng PDF
- `DOC-WEB`: 1 tài liệu/bài báo khoa học được import bằng DOI/URL/PMID
- `DOC-IMG`: 1 tài liệu PDF bằng hình ảnh scan, không có văn bản.

**Plan:**
| ID | Thao tác dự kiến | Tiêu chí quan sát | Trạng thái | Note |
| --- | --- | --- | --- | --- |
| EXP-10-PRE | Kiểm tra mức Usage trước khi thực hiện các test bên dưới | Ghi nhận mức Usage (sử dụng cho EXP-10) | DONE | |
| EXP-01 | Import lần lượt 4 tài liệu đã chuẩn bị vào một folder | Quan sát cột `Full text`, độ khớp metadata | DONE | |
| EXP-02 | Thực hiện thêm annotation, comment | Kiểm tra annotation và comment đã thêm sau khi tải lại trang hoặc đóng tài liệu và mở lại | DONE | |
| EXP-03 | Bôi đen 1 đoạn văn bản, chọn `Copy with citation`, mở 1 file trắng và paste đoạn đã copy -> Thay đổi Citation format | Kiểm tra kết quả copy được gắn kèm trích dẫn, format trích dẫn đúng format đã chọn và thay đổi khi đổi format. | DONE | |
| EXP-04 | Dùng `@mention` để giới hạn source trong tài liệu `DOC-EN`, hỏi 5 câu liên quan đến tài liệu trên | Ghi nhận số câu trả lời đúng, số trích dẫn phù hợp | PASS | |
| EXP-05 | Dùng `@Library` để giới hạn source trong các tài liệu đã import, hỏi 3 câu yêu cầu kiểm tra chéo giữa các tài liệu | Ghi nhận số câu trả lời đúng, số trích dẫn phù hợp | FAIL | Citation sai do AI trả về thường chỉ đến 1 ảnh ở gần đoạn nội dung cần trích dẫn |
| EXP-06 | Dùng `@mention` để giới hạn source trong 1 tài liệu nhất định, hỏi 2 câu không có trong tài liệu | Ghi nhận câu trả lời của AI | PASS | AI báo không có câu trả lời phù hợp trong tài liệu đã import |
| EXP-07 | Sử dụng chức năng export với tài liệu đã thử ở EXP-03 | Kiểm tra tài liệu được export: kiểu file, nội dung, các trích dẫn | DONE | Không thể hiển thị công thức toán học được viết theo định dạng LaTeX, kể cả khi export dạng PDF LaTeX |
| EXP-08 | Tạo matrix (View) gồm 3 cột trên 3 tài liệu có văn bản (trừ `DOC-IMG`) | Đối chiếu từng ô với nguồn, ghi nhận số kết quả sai | PASS |
| EXP-09 | Sử dụng chức năng Share thư mục | Ghi nhận giới hạn tài khoản Free | DONE |
| EXP-10 | Kiểm tra mức Usage sau khi thực hiện các test trên, đối chiếu với kết quả từ EXP-10-PRE; kiểm tra mức Usage vào thời điểm reset | Ghi nhận mức tiêu thụ Daily usage và thời điểm reset, quan sát thời điểm Usage được reset | PENDING | Đang chờ lượt reset usage tiếp theo |

**Các chỉ số đề xuất:**
- `QA_accuracy`: tỉ lệ AI trả lời đúng câu hỏi
    + EXP-04: 100%
    + EXP-05: 100%
    + EXP-06: 100%
- `citation_accuracy`: tỉ lệ AI trích dẫn đúng
    + EXP-04: 100%
    + EXP-05: 89.19%
    + EXP-06: 90%
- `matrix_accuracy`: tỉ lệ kết quả đúng trong matrix
    + 100%
- `AI_usage`: mức độ tiêu thụ usage sau các test trên
    + 53% usage của gói Free

**Lưu ý:**
- Không gán PASS/FAIL khi chưa có số liệu và trước khi chạy, chỉ xét PASS/FAIL với tính năng sử dụng AI.
- Tạm xét tiêu trí PASS là `QA_accuracy` >= 90% và `citation_accuracy` >= 90%
- Dữ liệu kiểm chứng có quy mô nhỏ, kết quả chỉ mang giá trị tham khảo.

### 6.2. Evidence log

| ID | Minh chứng dự kiến | Trạng thái |
| --- | --- | --- |
| E01 | Giao diện thư viện, trạng thái `Full text` và metadata tại tab Details | AVAILABLE |
| E02 | Trình đọc PDF với highlight đa màu và danh sách Annotations | AVAILABLE |
| E03 | Khung Ask chat và đoạn văn bản gốc được tô sáng khi bấm citation | AVAILABLE |
| E04 | Phản hồi của AI với câu hỏi nằm ngoài nội dung tài liệu nguồn | AVAILABLE |
| E05 | Bảng Literature Matrix (Views) và hộp thoại *Source evidence* của ô dữ liệu | AVAILABLE |
| E06 | Thanh đo phần trăm `Usage` và thông tin gói tại `Settings > Billing` | AVAILABLE |
| E07 | Hộp thoại giới hạn chia sẻ thư mục gói Free | AVAILABLE |
| E08 | Kết quả tệp Export | AVAILABLE |
| E09 | Usage được reset: ảnh chụp mức usage trước và sau thời điểm reset có kèm timestamp | PENDING |

Đường dẫn lưu ảnh đề xuất: `02-research/market/evidence/R-03-anara/`. Chưa có thư mục/ảnh được tạo trong repo. Ảnh tài liệu của nhà cung cấp (nếu sử dụng) phải ghi rõ nguồn, không được xem là ảnh thực nghiệm. Không đưa dữ liệu cá nhân vào ảnh.

### 6.3. References

Tất cả nguồn dưới đây là tài liệu chính thức được tra cứu ngày 09/12/2026; nội dung sản phẩm và giá có thể thay đổi.
- S01 — [Anara — Homepage](https://anara.com/)
- S02 — [Anara Help Center](https://support.anara.com/en/)
- S03 — [Uploading files to Anara](https://support.anara.com/en/articles/14473160-uploading-files-to-anara)
- S04 — [What file types does Anara support?](https://support.anara.com/en/articles/14473165-what-file-types-does-anara-support)
- S05 — [Importing papers by URL, DOI, or PMID](https://support.anara.com/en/articles/14473162-importing-papers-by-url-doi-or-pmid)
- S06 — [Using the Anara Clipper browser extension](https://support.anara.com/en/articles/14473164-using-the-anara-clipper-browser-extension)
- S07 — [Viewing file details and summaries](https://support.anara.com/en/articles/14473218-viewing-file-details-and-summaries)
- S08 — [Highlighting and annotating PDFs](https://support.anara.com/en/articles/14473215-highlighting-and-annoztating-pdfs)
- S09 — [How citations work in Anara](https://support.anara.com/en/articles/14473076-how-citations-work-in-anara)
- S10 — [Using views to extract data from a folder](https://support.anara.com/en/articles/16149882-using-views-to-extract-data-from-a-folder)
- S11 — [Exporting your work](https://support.anara.com/en/articles/14473228-exporting-your-work)
- S12 — [Connecting your research tools to Anara](https://support.anara.com/en/articles/14473245-connecting-your-research-tools-to-anara)
- S13 — [Chatting with a folder of documents](https://support.anara.com/en/articles/14473065-chatting-with-a-folder-of-documents)
- S14 — [Anara plans and what's included](https://support.anara.com/en/articles/14473109-anara-plans-and-what-s-included)
- S15 — [Anara Trust Center](https://trust.anara.com/)
- S16 — [Understanding usage limits](https://support.anara.com/en/articles/14473264-understanding-usage-limits)
- S17 — [Anara — App Store (iOS/iPadOS/macOS)](https://apps.apple.com/vn/app/anara/id6800030182)
- S18 — [Anara Web Clipper — Chrome Web Store](https://anara.com/chrome)
- S19 — [Organizing your library (Collections)](https://support.anara.com/en/collections/19361409-organizing-your-library)
- S20 — [Using @mentions to control the AI](https://support.anara.com/en/articles/14473071-using-mentions-to-control-the-ai)
- S21 — [AI responses seem wrong or incomplete](https://support.anara.com/en/articles/14473266-ai-responses-seem-wrong-or-incomplete)
### 6.4. Điều kiện hoàn thành và review

- [x] Có ứng viên, URL và lý do lựa chọn.
- [x] Có bản desk research theo sáu mục, nguồn chính thức và các giới hạn đã biết.
- [ ] Nhóm xác nhận ứng viên và phân công.
- [ ] Thực nghiệm và đính kèm evidence; ghi rõ trường hợp không truy cập được.
- [ ] Cập nhật báo cáo, tạo PR vào `docs`, gắn link PR/file/evidence vào card.
- [ ] Reviewer phản hồi, xử lý feedback và xác nhận tiêu chí hoàn thành.

**Verdict hiện tại:** Proposed / chưa đủ điều kiện Done. Reviewer feedback: TBD.