# [S001][R-05] Market Research & Competitor Analysis — Paperguide

| Thuộc tính | Nội dung |
| --- | --- |
| Dự án | DocumentAssistant |
| PBI | [PBI-001 — Market Research & Competitor Analysis](https://trello.com/c/Szgx0sFq) |
| Sprint / Task | S001 / R-05 |
| Owner đề xuất | Phuc Hau |
| Reviewer đề xuất | Thịnh Nguyễn Gia |
| Trạng thái | **Proposed — Pending Approval** |
| Phiên bản | 0.1 — Desk research |
| Ngày khảo sát nguồn công khai | 05/12/2026 (UTC+7) |
| Hạn bản nháp / hoàn tất | 09/12/2026 22:00 / 10/12/2026 22:00 (UTC+7), chờ nhóm xác nhận |
| Docs PR / Reviewer feedback | TBD — chưa tạo PR, chưa review |


## 1. Thông tin ứng dụng

| Tiêu chí | Kết quả |
| --- | --- |
| Tên | Paperguide |
| Website | https://paperguide.ai/ |
| Help Center | https://helpcenter.paperguide.ai/ |
| Nền tảng | Web SaaS; có Chrome extension; chưa xác minh ứng dụng native desktop/mobile |
| Nhà cung cấp | Keevs Health Inc, theo Privacy Policy [S13] |
| Nhóm người dùng mục tiêu | Sinh viên, nhà nghiên cứu độc lập, giảng viên, nhóm nghiên cứu và tổ chức |
| Định vị | Trợ lý nghiên cứu học thuật tích hợp AI, quản lý tài liệu tham khảo và tổng hợp bằng chứng [S01, S02] |

**Lý do lựa chọn:** Paperguide bao phủ nhiều công đoạn từ nhập tài liệu, tổ chức thư viện, hỏi đáp có dẫn nguồn đến trích xuất và tổng hợp kết quả. Phạm vi này tương đồng với hướng nghiên cứu của DocumentAssistant; gói miễn phí cho phép lập kế hoạch thử nghiệm các chức năng cốt lõi. Paperguide là đối thủ tham chiếu trực tiếp nếu nhóm chọn người dùng học thuật, hoặc đối thủ chức năng nếu nhóm hướng đến tài liệu đa mục đích. Việc không trùng ứng viên của thành viên khác cần xác nhận tại Planning.

## 2. Vấn đề giải quyết và workflow chính

### 2.1. Business problem và giá trị người dùng

Các pain point dưới đây là giả thuyết nghiệp vụ suy ra từ chức năng sản phẩm, chưa được xác nhận qua phỏng vấn người dùng DocumentAssistant.

| Pain point | Cách Paperguide hỗ trợ | Business value dự kiến |
| --- | --- | --- |
| Tài liệu nằm rải rác, khó tìm lại | Reference Manager, metadata, thư mục và tags [S03, S04] | Giảm thao tác tìm kiếm và nhập lại thông tin |
| Mất thời gian đọc nhiều PDF | Chat with PDF, AI Snapshot [S05, S06] | Rút ngắn thời gian tìm đoạn liên quan |
| Khó kiểm chứng câu trả lời AI | Citation mở nguồn trong PDF [S06] | Tăng khả năng truy vết, hỗ trợ kiểm tra sai sót |
| Tổng hợp nhiều nghiên cứu thủ công | Extract Data và Literature Review [S07, S08] | Chuẩn hóa bảng so sánh và tái sử dụng kết quả |
| Cộng tác qua nhiều bản sao | Chia sẻ thư mục, workspace và quyền [S09, S10] | Hạn chế phân mảnh dữ liệu |

### 2.2. Workflow theo tài liệu hướng dẫn

1. Tìm bài báo bằng AI Search hoặc nhập PDF, DOI hay dữ liệu từ phần mềm quản lý trích dẫn.
2. Lưu tài liệu vào Reference Manager, kiểm tra metadata và tổ chức theo chủ đề.
3. Mở PDF để đọc, ghi chú hoặc hỏi AI; đối chiếu câu trả lời với trích dẫn.
4. Chọn các bài có PDF, tạo cột trích xuất theo câu hỏi nghiên cứu, kiểm tra từng giá trị với nguồn.
5. Tổng hợp thành literature review hoặc bản thảo, chia sẻ và xuất kết quả theo quyền/gói sử dụng.

Nguồn: [S02–S11, S15]. Đây là luồng nghiệp vụ tổng hợp, không phải kết quả thao tác trực tiếp hoặc sơ đồ kiến trúc nội bộ.

### 2.3. Trải nghiệm thực tế

**Not yet tested.** Chưa có phiên khảo sát tài khoản Free. Chưa đo độ chính xác citation, thời gian xử lý, mức tiêu thụ AI credits hoặc khả năng sử dụng thực tế. Kịch bản kiểm chứng nằm ở mục 6.

## 3. Bảng đối chiếu tính năng

Quy ước: **Có (DOC)** = có tài liệu chính thức mô tả; **Không** = nguồn xác nhận không hỗ trợ trong phạm vi cụ thể; **Chưa xác minh** = chưa đủ căn cứ. DOC không đồng nghĩa đã chạy thử. Tất cả dòng dưới đây đều chưa thực nghiệm.

| ID | Tiêu chí | Trạng thái | Mô tả / điều kiện | Nguồn |
| --- | --- | --- | --- | --- |
| F01 | Nhập và quản lý tài liệu | Có (DOC) | Nhập PDF, DOI/URL, BibTeX/RIS và thư viện Zotero/Mendeley | S03 |
| F02 | Metadata | Có (DOC) | Tự điền thông tin thư mục học thuật như tên bài, tác giả, tạp chí; độ chính xác chưa đo | S03 |
| F03 | Tìm kiếm | Có (DOC) | Tìm bài theo từ khóa/câu hỏi; bộ lọc nghiên cứu | S15 |
| F04 | Tổ chức | Có (DOC) | Folder, tags và workspace | S04, S10 |
| F05 | Annotation | Có (DOC) | Đánh dấu, gạch chân, ghi chú gắn với PDF và trang | S05 |
| F06 | Trích dẫn | Có (DOC) | Citation trong chat liên kết tới trang và đoạn được đánh dấu; có công cụ sao chép citation | S06 |
| F07 | AI hỏi đáp | Có (DOC) | Hỏi đáp một/nhiều PDF; có thể chọn tài liệu từ thư viện | S06 |
| F08 | Cộng tác | Có (DOC) | Chia sẻ thư mục theo quyền; team workspace cần thuê bao phù hợp | S09, S10, S12 |
| F09 | Xuất dữ liệu | Có (DOC) | CSV/Excel cho bảng; Word/PDF/LaTeX cho bản thảo; quyền xuất tùy gói | S07, S11, S12 |
| F10 | Bảo mật | Có (DOC) | Nhà cung cấp công bố mã hóa, phân quyền, chính sách xử lý dữ liệu; chưa audit | S10, S13 |
| F11 | Literature matrix | Có (DOC) | Hàng là bài báo, cột là trường cần trích xuất; có nguồn hỗ trợ từng giá trị | S07 |
| F12 | Tóm tắt có cấu trúc | Có (DOC) | AI Snapshot gồm các trường nghiên cứu như phương pháp, kết quả và hạn chế | S05 |
| F13 | Xử lý PDF scan/bảng/hình | Có (DOC), giới hạn gói | Tài liệu hướng dẫn ghi Pro/Evidence; không có tùy chọn nâng cao này ở Free | S03 |
| F14 | Kiểm tra đạo văn | Có (DOC) | Hạn mức theo gói; chưa đánh giá độ chính xác | S14 |
| F15 | Phát hiện trùng lặp ngữ nghĩa bản thảo | Chưa xác minh | Không suy diễn từ plagiarism checker sang semantic similarity | — |
| F16 | Dịch theo glossary | Chưa xác minh | Chưa có bằng chứng về cơ chế bắt buộc thuật ngữ | — |
| F17 | Self-hosting | Chưa xác minh | Chưa tìm thấy tài liệu triển khai tại chỗ trong phạm vi khảo sát | — |

## 4. Giá, giới hạn, ưu và nhược điểm

### 4.1. Gói sử dụng

Bảng giá chính thức mở trực tiếp ngày 05/12/2026 [S12], đối chiếu Help Center [S16]. Giá USD theo người dùng, quy đổi tháng khi thanh toán **cả năm**, không phải giá thuê bao tháng độc lập. Chưa kiểm tra checkout, thuế hoặc ưu đãi theo khu vực.

| Gói | Giá hiển thị | AI credits/tháng | Giới hạn Extract Data (bài × cột) |
| --- | --- | ---: | --- |
| Free | $0 | 1.500 | 10 × 5 |
| Plus | $8/tháng; $96/năm | 12.500 | 100 × 50 |
| Pro | $19,50/tháng; $234/năm | 50.000 | 100 × 50 |
| Evidence | $39,50/tháng; $474/năm | 100.000 | 100 × 50 |
| Enterprise | Báo giá riêng | Tùy hợp đồng | Tùy hợp đồng |

Free có Reference Manager và AI Search giới hạn, Chat with PDF, Literature Review và AI Writer; kiểm tra đạo văn tối đa 4.000 từ/tháng, 2.000 từ/lần [S12, S14]. Chưa xác minh dung lượng thư viện Free, hạn mức chat cụ thể và quyền export của từng loại dữ liệu. Tài liệu credits ghi một số gói Evidence cũ giữ mức 150.000 credits [S16]. Không dùng dữ liệu bảng giá cũ trong bản cache để xác định hạn mức hiện hành. Cần chụp Settings → Usage và Billing khi trải nghiệm để xác nhận tài khoản thực tế.

### 4.2. Ưu và nhược điểm dựa trên evidence tài liệu

| Nhận định | Căn cứ | Ý nghĩa đối với DocumentAssistant |
| --- | --- | --- |
| Ưu: thư viện dùng chung cho nhiều chức năng AI | S02, S06, S07 | Hạn chế việc tải lại cùng một tài liệu |
| Ưu: trích dẫn có thể kiểm tra ở nguồn | S06, S07 | Tham chiếu thiết kế citation và UX kiểm chứng |
| Ưu: trích xuất theo trường tùy chỉnh | S07 | Phù hợp so sánh tài liệu có cấu trúc |
| Hạn chế: Free giới hạn số bài/cột và credits | S07, S12, S16 | Cần thiết kế quota và tránh chi phí AI không kiểm soát |
| Hạn chế: xử lý trang scan nâng cao và cộng tác nhóm phụ thuộc gói | S03, S10, S12 | Có thể khó khảo sát đầy đủ với ngân sách bằng 0 |
| Rủi ro: AI có thể sai hoặc dẫn nguồn không đúng | S13, S17 | Cần người dùng kiểm tra, đo chất lượng thay vì tin tuyệt đối vào AI |
| Rủi ro: dữ liệu xử lý qua dịch vụ bên ngoài | S13 | Cần xem xét quyền upload, lưu trữ và xóa tài liệu |

### 4.3. Bảo mật và dữ liệu

Privacy Policy có hiệu lực 01/10/2026 [S13] công bố không dùng nội dung tải lên để huấn luyện mô hình AI công khai/tổng quát; có mã hóa khi truyền và khi lưu, phân quyền và các nhà xử lý dữ liệu bên thứ ba. Dữ liệu người dùng được xử lý tại Mỹ; sau khi đóng tài khoản, nội dung được xóa khỏi hệ thống hoạt động trong vòng 90 ngày theo chính sách, với ngoại lệ lưu giữ theo pháp luật. Đây là tuyên bố của nhà cung cấp, không phải kết quả kiểm toán độc lập. Tài liệu cũng mô tả link chia sẻ chat/bảng có thể xem không cần tài khoản [S06, S07]; cần kiểm tra quyền trước khi chia sẻ. Không dùng tài liệu mật, dữ liệu cá nhân hoặc nội dung không có quyền sử dụng trong thử nghiệm.

## 5. Giá trị tham khảo, khoảng trống và đề xuất

### 5.1. Đề xuất tính năng cho DocumentAssistant

Mức ưu tiên dưới đây là đề xuất BA, chưa phải backlog đã chốt. Cần xác nhận persona, nhu cầu, effort và chi phí AI với nhóm.

| Ưu tiên đề xuất | Tính năng | Lý do / tiêu chí nghiệm thu gợi ý |
| --- | --- | --- |
| P0 | Thư viện tài liệu, upload PDF, metadata | Người dùng lưu, tìm và mở lại đúng tài liệu; trạng thái xử lý hiển thị rõ |
| P0 | Hỏi đáp có citation trang/đoạn | Nguồn mở đúng tài liệu và vị trí hỗ trợ câu trả lời; kiểm tra quyền trước khi truy xuất |
| P0 | Từ chối khi thiếu căn cứ | Câu hỏi ngoài nội dung tài liệu trả thông báo thiếu bằng chứng, không bịa citation |
| P1 | Tóm tắt theo cấu trúc | Các trường tóm tắt có thể kiểm chứng; không tự điền dữ kiện thiếu |
| P1 | Literature matrix quy mô nhỏ | Cho phép chọn trường, so sánh nhiều tài liệu, dẫn nguồn từng ô |
| P1 | Theo dõi quota và chi phí AI | Hiển thị hạn mức; đo tokens/chi phí theo thao tác, có xử lý khi hết quota |
| P2 | OCR nâng cao, dịch theo glossary, phát hiện trùng lặp ngữ nghĩa | Chỉ đưa vào sau khi xác nhận nhu cầu, khả thi và ngân sách |

P0/P1/P2 biểu thị thứ tự nghiên cứu, không phải cam kết triển khai.

### 5.2. Khoảng trống và cơ hội (giả thuyết cần xác nhận)

- **Trust & grounding:** Paperguide có citation; khác biệt tiềm năng của DocumentAssistant không phải chỉ thêm citation mà là chứng minh citation đúng, truy xuất đúng quyền và từ chối khi thiếu nguồn. Chưa có kết quả cho thấy Paperguide kém ở các tiêu chí này.
- **Định hướng người dùng:** nếu nhóm chọn tài liệu học tập tiếng Việt hoặc tài liệu đa mục đích, khảo sát nhu cầu metadata linh hoạt, OCR tiếng Việt và phân quyền theo tài liệu. Chưa kết luận Paperguide không hỗ trợ các nhu cầu đó.
- **Chi phí:** có thể khảo sát pipeline ít tốn tài nguyên, lập chỉ mục dùng lại và xử lý theo yêu cầu; chưa biết chi phí nội bộ Paperguide nên không khẳng định giải pháp của nhóm rẻ hơn.
- **Minh bạch:** hiển thị trạng thái xử lý, nguồn, ô dữ liệu chưa đủ căn cứ và lịch sử hiệu chỉnh để giảm rủi ro sử dụng AI.

**Recommendation:** Đề xuất chọn Paperguide làm ứng viên R-05 vì độ bao phủ workflow và nguồn hướng dẫn đủ để thiết kế khảo sát có bằng chứng. Không sao chép toàn bộ nền tảng; ưu tiên xác định bài toán người dùng và kiểm chứng nhóm tính năng cốt lõi trước khi chốt MVP. Nếu trùng ứng viên, điều chỉnh phân công theo Planning.

## 6. Nguồn chính thức, bằng chứng và kế hoạch kiểm chứng

### 6.1. Test plan — chưa chạy

Dùng tài khoản Free nếu được nhóm chọn; chuẩn bị 3 PDF được phép sử dụng có văn bản và đáp án chuẩn theo trang, thêm 1 PDF scan tự tạo nếu cần. Ghi ngày, gói, file đầu vào, prompt, kết quả thực tế, ảnh và lý do nếu bị chặn. Không mua gói trả phí khi chưa được đồng ý.

| ID | Thao tác dự kiến | Tiêu chí quan sát | Trạng thái |
| --- | --- | --- | --- |
| EXP-01 | Upload PDF, kiểm tra metadata và tìm lại | Đối chiếu tên/tác giả; mở đúng tài liệu | Not run |
| EXP-02 | Tạo folder/tag, highlight, thêm note | Dữ liệu còn sau khi tải lại trang | Not run |
| EXP-03 | Hỏi 5 câu có đáp án trong PDF | Ghi số câu đúng và số citation mở đúng trang/đoạn | Not run |
| EXP-04 | Hỏi 2 câu không có trong nguồn | Ghi nhận từ chối, suy diễn hoặc citation sai | Not run |
| EXP-05 | Hỏi so sánh nhiều PDF | Kiểm tra tên nguồn và đáp án từng tài liệu | Not run |
| EXP-06 | Tạo matrix 3 bài × 3 trường | So từng ô với nguồn; đánh dấu giá trị thiếu/sai | Not run |
| EXP-07 | Upload PDF scan | Ghi giới hạn gói hoặc kết quả đọc | Not run |
| EXP-08 | Kiểm tra quyền chia sẻ và export | Ghi chức năng khả dụng, thử quyền bằng tài khoản được phép nếu có | Not run |
| EXP-09 | Xem Usage/Billing trước và sau khi dùng AI | Ghi credits, gói và giới hạn thực tế | Not run |

Chỉ số đề xuất: QA accuracy = số câu đúng / số câu có đáp án đã thử; citation accuracy = số citation hỗ trợ đúng nhận định và vị trí / số citation đã kiểm tra; matrix accuracy = số ô đúng / số ô đã đối chiếu. Chưa có số liệu, không gán PASS/FAIL trước khi chạy.

### 6.2. Evidence log

| ID | Minh chứng dự kiến | Trạng thái |
| --- | --- | --- |
| E01 | Giao diện thư viện và metadata | Pending |
| E02 | Annotation và ghi chú | Pending |
| E03 | Chat PDF và citation được mở | Pending |
| E04 | Câu hỏi ngoài nguồn | Pending |
| E05 | Literature matrix và nguồn từng ô | Pending |
| E06 | Usage/Billing, giới hạn gói | Pending |
| E07 | Export/chia sẻ hoặc thông báo giới hạn | Pending |

Đường dẫn lưu ảnh đề xuất: `02-research/market/evidence/R-05-paperguide/`. Chưa có thư mục/ảnh được tạo trong repo. Ảnh tài liệu của nhà cung cấp (nếu sử dụng) phải ghi rõ nguồn, không được xem là ảnh thực nghiệm. Không đưa dữ liệu cá nhân vào ảnh.

### 6.3. References

Tất cả nguồn dưới đây là tài liệu chính thức được tra cứu ngày 05/12/2026; nội dung sản phẩm và giá có thể thay đổi.

- S01 — [Paperguide — Homepage](https://paperguide.ai/)
- S02 — [Introduction](https://helpcenter.paperguide.ai/introduction)
- S03 — [Add Papers](https://helpcenter.paperguide.ai/reference-manager/add-papers)
- S04 — [Organize Folders & Tags](https://helpcenter.paperguide.ai/reference-manager/organize-folders-tags)
- S05 — [Notes & Annotation](https://helpcenter.paperguide.ai/reference-manager/notes-annotation)
- S06 — [Chat with PDF](https://helpcenter.paperguide.ai/chat-with-pdf)
- S07 — [Extract Data](https://helpcenter.paperguide.ai/extract-data/overview)
- S08 — [Literature Review](https://helpcenter.paperguide.ai/literature-review-agent)
- S09 — [Share Papers](https://helpcenter.paperguide.ai/reference-manager/share-library-workspace)
- S10 — [Organizations & Workspaces](https://helpcenter.paperguide.ai/organizations-workspaces)
- S11 — [AI Writer — Share, versions and export](https://helpcenter.paperguide.ai/ai-writer/share-versions-export)
- S12 — [Pricing](https://paperguide.ai/pricing/)
- S13 — [Privacy Policy](https://paperguide.ai/privacy/)
- S14 — [Grammar and plagiarism check](https://helpcenter.paperguide.ai/ai-writer/grammar-and-plagiarism-check)
- S15 — [AI Search](https://helpcenter.paperguide.ai/ai-search)
- S16 — [AI Credits](https://helpcenter.paperguide.ai/ai-credits)
- S17 — [Disclaimer](https://paperguide.ai/disclaimer/)

### 6.4. Điều kiện hoàn thành và review

- [x] Có ứng viên, URL và lý do lựa chọn.
- [x] Có bản desk research theo sáu mục, nguồn chính thức và các giới hạn đã biết.
- [ ] Nhóm xác nhận ứng viên và phân công.
- [ ] Thực nghiệm và đính kèm evidence; ghi rõ trường hợp không truy cập được.
- [ ] Cập nhật báo cáo, tạo PR vào `docs`, gắn link PR/file/evidence vào card.
- [ ] Reviewer phản hồi, xử lý feedback và xác nhận tiêu chí hoàn thành.

**Verdict hiện tại:** Proposed / chưa đủ điều kiện Done. Reviewer feedback: TBD.
