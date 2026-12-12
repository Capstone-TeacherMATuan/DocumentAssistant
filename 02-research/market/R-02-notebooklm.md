# [S001][R-02] Khảo sát Gemini Notebook (NotebookLM)

| Thuộc tính | Nội dung |
| --- | --- |
| Dự án | DocumentAssistant |
| Sprint và công việc | S001 / [R-02](https://trello.com/c/jwB0YY01) thuộc [PBI-001](https://trello.com/c/Szgx0sFq) |
| Người phụ trách và reviewer đề xuất | Thinh Nguyen và Nhân Võ |
| Ngày khảo sát | 12/12/2026 (UTC+7) |
| Phiên bản | 0.1 — Khảo sát tài liệu công khai, sẵn sàng lấy ý kiến |
| Phạm vi bằng chứng | Tài liệu chính thức và báo cáo tham khảo của nhóm. Demo, ảnh chụp thực nghiệm và kết quả đo để lại cho đợt kiểm chứng sau. |
| Tình trạng nộp | Bản Markdown chuẩn bị cho `docs`. PR và phản hồi review đang chờ. |

## 1. Thông tin ứng dụng

| Tiêu chí | Kết quả |
| --- | --- |
| Tên và nhà cung cấp | **Gemini Notebook**, tên cũ **NotebookLM**. Google công bố đổi tên ngày 16/07/2026. Báo cáo giữ cả hai tên để nhóm dễ đối chiếu. [Google công bố đổi tên][rename] |
| Trang sản phẩm | [notebook.google.com][product] · [Trung tâm trợ giúp][help] |
| Nền tảng | Web trên máy tính và ứng dụng di động Android/iOS. Khả năng sử dụng một số chức năng tùy nền tảng, tài khoản và gói. [Trợ giúp sản phẩm][help] · [Hướng dẫn di động][mobile] |
| Nhóm người dùng phù hợp | Người học, giảng viên, nhà nghiên cứu và nhóm làm việc cần đọc, đặt câu hỏi và tổng hợp một tập tài liệu. Tình huống so sánh của R-02 là nhóm sinh viên đang đọc tài liệu cho đồ án. Đối tượng và phạm vi MVP của DocumentAssistant đang ở trạng thái TBD trong **Product Overview**. [Google giới thiệu sản phẩm][rename] · [Product Overview][overview] |
| Lý do chọn cho R-02 | Quy trình chọn nguồn, hỏi và mở lại đoạn trích liên quan trực tiếp đến đề xuất hỏi đáp RAG của DocumentAssistant. Báo cáo Zotero cũng đã đề xuất NotebookLM để nhóm có thêm một sản phẩm tham chiếu cho hỏi đáp trên tài liệu. [R-01 Zotero][zotero] · [Hướng dẫn chat][chat] |

## 2. Vấn đề giải quyết và quy trình sử dụng

### 2.1. Vấn đề người dùng

Một nhóm sinh viên có nhiều PDF cho cùng một đề tài. Khi viết tổng quan, họ cần biết bài nào dùng phương pháp gì, bài nào báo cáo một kết quả cụ thể và đoạn nào có thể dùng làm căn cứ. Mỗi câu hỏi có thể buộc họ mở lại nhiều tài liệu. Gemini Notebook gom các nguồn theo chủ đề, hỗ trợ hỏi và tổng hợp các nguồn, rồi cho người đọc quay lại phần văn bản liên quan để kiểm tra. [Hướng dẫn nhập nguồn][sources] · [Hướng dẫn chat][chat]

Ví dụ, nhóm thêm ba bài về tìm kiếm tài liệu, rồi hỏi “Bài nào đánh giá bằng Recall@k và tác giả dùng giá trị k nào?”. Một câu trả lời hữu ích cần phân biệt bài nào có dữ liệu, dẫn về đoạn chứa con số và báo rõ nếu nguồn được chọn thiếu thông tin. Đây là tình huống đề xuất cho review của nhóm. Hành vi thực tế của Gemini Notebook với câu hỏi này còn chờ kiểm chứng.

### 2.2. Quy trình được Google mô tả

1. **Tạo notebook theo chủ đề.** Một notebook tập hợp nguồn, cuộc trò chuyện và nội dung được tạo cho một chủ đề. [Tạo notebook][notebook]
2. **Thêm tài liệu.** Người dùng đưa PDF, tệp được hỗ trợ, nội dung dán, liên kết web hoặc tài liệu được hỗ trợ từ Drive vào danh sách nguồn. Mỗi nguồn có loại đầu vào và giới hạn riêng. [Hướng dẫn nhập nguồn][sources]
3. **Chọn phạm vi.** Người dùng chọn các nguồn muốn dùng cho câu hỏi. Một bài có thể được xem riêng hoặc được so sánh với nhiều bài trong cùng notebook. [Hướng dẫn nhập nguồn][sources] · [Hướng dẫn chat][chat]
4. **Đặt câu hỏi và kiểm chứng.** Chat dùng tài liệu làm căn cứ. Người đọc có thể xem phần được trích và mở nó trong ngữ cảnh. Với nguồn rất ngắn, Google ghi nhận trường hợp tham chiếu cả tài liệu. [Hướng dẫn chat][chat] · [FAQ về trích dẫn][faq]
5. **Lưu và tổng hợp.** Người dùng có thể lưu câu trả lời thành ghi chú hoặc tạo báo cáo, bảng dữ liệu và bản tổng quan âm thanh. Có thể xuất một số đầu ra sang Google Docs hoặc Sheets. [Ghi chú][notes] · [Tạo và xuất nội dung][notebook] · [Tổng quan âm thanh][audio]
6. **Chia sẻ.** Owner hoặc editor có thể cấp quyền phù hợp ở cấp notebook. Khi đánh giá luồng chia sẻ cần phân biệt quyền mở nguồn, quyền sửa nội dung và quyền truy cập tệp xuất. [Chia sẻ riêng tư và xuất nội dung][notebook] · [Chia sẻ công khai][sharing]

### 2.3. Liên hệ với RAG

Trong báo cáo này, **RAG** là cách tìm phần tài liệu liên quan rồi đưa phần đó cho AI để tạo câu trả lời. Nhóm có thể hình dung như việc mở đúng vài đoạn trong tập PDF trước khi trả lời câu hỏi. Gemini Notebook là ví dụ về trải nghiệm này qua thao tác chọn nguồn, hỏi và bấm vào trích dẫn. Cấu hình chia đoạn, mô hình embedding, cách xếp hạng và cơ chế lập chỉ mục nội bộ vẫn chưa được xác minh trong các nguồn đã đọc. [Định nghĩa RAG][rag] · [Hướng dẫn chat][chat]

Ba kết quả cần được đánh giá riêng trong DocumentAssistant. **Câu trả lời đúng** nghĩa là nhận định khớp với tài liệu. **Trích dẫn đúng** nghĩa là đoạn được dẫn thực sự hỗ trợ nhận định và người dùng mở được đúng vị trí. **Đúng quyền** nghĩa là tài liệu ngoài phạm vi được cấp quyền không tham gia vào kết quả. Chỉ thấy biểu tượng trích dẫn chưa đủ bằng chứng cho cả ba kết quả.

## 3. Bảng đối chiếu tính năng

**Có theo tài liệu** là hành vi đã được nhà cung cấp mô tả. **Một phần** là hành vi có liên quan với phạm vi hẹp hơn nhu cầu của dự án. **Chưa xác minh** là thiếu bằng chứng phù hợp trong đợt khảo sát. **Không trong phạm vi nêu rõ** chỉ áp dụng cho giới hạn cụ thể được Google công bố.

| Tiêu chí của nhóm | Kết quả khảo sát | Quan sát và giới hạn |
| --- | --- | --- |
| Nhập tài liệu | Có theo tài liệu | PDF, DOCX, TXT, Markdown, CSV, PPTX và các loại nguồn như Drive, URL, YouTube công khai, ảnh, âm thanh. Loại đầu vào không bảo đảm nội dung luôn được đọc đúng. [Nhập nguồn][sources] |
| Quản lý và tổ chức tài liệu | Có theo tài liệu | Người dùng gom nguồn theo notebook và chọn từng nguồn cho chat. Chưa xác minh cây thư mục, bộ sưu tập xuyên notebook và gắn nhãn theo mô hình thư viện học thuật của dự án. [Tạo notebook][notebook] · [Nhập nguồn][sources] |
| Siêu dữ liệu và phân loại | Một phần | Có tiêu đề nguồn và Source Guide tóm tắt nội dung. Chưa xác minh tự động bóc tách bộ trường thư mục học thuật như DOI, tác giả, năm và bộ từ khóa do dự án quy định. [Nhập nguồn][sources] |
| PDF scan, OCR và chụp bằng mobile | Một phần | Tài liệu ghi nhận nhập PDF và ảnh, đồng thời lưu ý mức hỗ trợ ảnh có thể khác nhau. Chưa xác minh OCR trên PDF chỉ có ảnh, tài liệu tiếng Việt, khôi phục số trang hoặc luồng camera quét và tự nhập. [Nhập nguồn][sources] · [Hướng dẫn di động][mobile] |
| Tìm kiếm và gợi ý | Một phần | Có tìm nguồn từ web hoặc Workspace để thêm vào notebook, và hỏi theo nội dung nguồn. Chưa xác minh tìm kiếm ngữ nghĩa trong kho nội bộ Việt–Anh, gợi ý tài liệu trong kho hoặc thời gian phản hồi dưới 2 giây. [Nhập và tìm nguồn][sources] · [Hướng dẫn chat][chat] |
| Đọc, chú thích và ghi chú | Một phần | Có phần xem nguồn và ghi chú riêng, gồm ghi chú lấy từ câu trả lời. Chưa xác minh chú thích PDF gắn tọa độ trang, đồng bộ chú thích đa thiết bị hoặc chỉnh sửa chú thích offline. [Nhập nguồn][sources] · [Ghi chú][notes] |
| Hỏi đáp theo tài liệu và nhiều nguồn | Có theo tài liệu | Chat hỗ trợ hỏi theo nguồn đã chọn. Tình huống thiếu bằng chứng cần đo riêng với nguồn và câu hỏi có đáp án đối chứng. [Hướng dẫn chat][chat] · [Nhập nguồn][sources] |
| Trích dẫn trang, đoạn và tài liệu | Một phần | Có trích dẫn dẫn tới phần nguồn liên quan trong trình xem. Nguồn rất ngắn có thể được tham chiếu ở cấp tài liệu. Chưa xác minh số trang PDF gốc xuất hiện và khớp cho mọi tệp. [Hướng dẫn chat][chat] · [FAQ][faq] |
| Tóm tắt có cấu trúc | Có theo tài liệu | Có tóm tắt từng nguồn trong Source Guide và tạo báo cáo theo mục đích. Chất lượng với PDF dài và độ đầy đủ của các mục cần thực nghiệm. [Nhập nguồn][sources] · [Tạo báo cáo][reports] |
| Bảng tổng quan tài liệu | Một phần | Có Data Tables và xuất sang Sheets. Đây là đầu ra bảng có thể dùng để so sánh tài liệu. Chưa xác minh bảng luôn có một hàng cho mỗi bài, trích dẫn đúng cho từng ô và xử lý ô thiếu dữ liệu như yêu cầu của nhóm. [Tạo và xuất bảng][notebook] |
| Tiếng Việt và dịch theo bảng thuật ngữ | Một phần | Tiếng Việt có trong danh sách ngôn ngữ đầu ra. Chưa xác minh chất lượng hỏi Việt–đọc Anh hoặc dịch theo bảng thuật ngữ bắt buộc, giữ nhất quán xuyên suốt tài liệu. [Ngôn ngữ đầu ra][language] |
| Cộng tác và chia sẻ | Có theo tài liệu | Có chia sẻ cấp notebook với Viewer và Editor. Chưa xác minh mô hình quyền theo cá nhân, dự án và đơn vị ở từng tài liệu. [Chia sẻ riêng tư][notebook] · [Chia sẻ công khai][sharing] |
| Xuất dữ liệu | Có theo tài liệu | Có xuất báo cáo sang Docs hoặc Sheets khi phù hợp, và xuất Data Tables sang Sheets. Google lưu ý quyền chia sẻ notebook không được sao chép sang tệp xuất. [Tạo và xuất nội dung][notebook] |
| Bảo mật và dữ liệu | Có theo tài liệu | Có mô tả xử lý dữ liệu theo loại tài khoản, quyền notebook và một số kiểm soát bổ sung cho gói doanh nghiệp. Các cam kết này được ghi theo tài liệu Google. Chưa đo kiểm hệ thống hay chứng minh cơ chế quyền trong pipeline nội bộ. [Quyền riêng tư][privacy] · [Các gói][plans] |
| Kiểm tra trùng lặp bản thảo và đánh giá RAG | Chưa xác minh | Chưa thấy bằng chứng về chức năng kiểm tra trùng văn bản hoặc trùng ngữ nghĩa cho bản thảo, cũng như màn hình tính Recall@k và MRR cho bộ truy vấn do người dùng tạo. |
| Tự nhập từ thư mục Desktop | Một phần | Nguồn Drive được nhập có thể tự cập nhật theo hướng dẫn hiện hành. Chưa xác minh việc quan sát thư mục cục bộ để tự thêm PDF mới. [Nhập và đồng bộ Drive][sources] |
| Nghe tóm tắt trên mobile | Có theo tài liệu | Có Audio Overview tạo từ nguồn. Đây là tham chiếu cho trải nghiệm nghe tổng quan. Chưa xác minh luồng chuyển nguyên văn một bản tóm tắt thành giọng đọc như đề xuất TTS của dự án. [Tổng quan âm thanh][audio] · [Hướng dẫn di động][mobile] |
| Tạo và đồng bộ lịch họp | Chưa xác minh | Chưa có bằng chứng về luồng tạo, đổi hoặc hủy lịch Zoom, Meet hay Teams từ notebook cho nhóm nghiên cứu. |
| Sửa notebook mẫu với vai trò viewer | Không trong phạm vi nêu rõ | Người xem notebook được giới thiệu có thể hỏi và chọn nguồn sẵn có. Muốn thêm nguồn hoặc tạo đầu ra của riêng mình, cần notebook do mình quản lý hoặc bản sao nếu được phép. [Notebook công khai và được giới thiệu][sharing] |

## 4. Gói, giới hạn, ưu và nhược điểm

### 4.1. Gói sử dụng

| Gói tài khoản cá nhân | Số nguồn tối đa mỗi notebook, ngoài ghi chú | Chi phí |
| --- | --- | --- |
| Standard | 50 | Dùng miễn phí với tài khoản Gmail đủ điều kiện |
| Google AI Plus | 100 | Thuê bao trả phí của Google One |
| Google AI Pro | 300 | Thuê bao trả phí của Google One |
| Google AI Ultra 20 TB | 500 | Thuê bao trả phí của Google One |
| Google AI Ultra 30 TB | 600 | Thuê bao trả phí của Google One |

Google tách hạn mức ghi chú khỏi các loại nguồn trong bảng. Standard, Plus và Pro có tối đa 500 ghi chú làm nguồn mỗi notebook. Hai gói Ultra có tối đa 600. Trang Google One Việt Nam là nơi đối chiếu giá bản địa. Báo cáo chưa xác minh số tiền VND cụ thể cho một tài khoản thanh toán hoặc điều kiện khuyến mãi. Workspace và bản doanh nghiệp có điều kiện cấp quyền riêng. [Các gói Gemini Notebook][plans] · [Google One Việt Nam][pricing]

- **Kích thước nguồn.** Google công bố giới hạn 500.000 từ mỗi nguồn hoặc tối đa 200 MB cho tệp tải lên. Một số loại như Slides hoặc Sheets có giới hạn riêng. [Hướng dẫn nhập nguồn][sources] · [FAQ][faq]
- **Hạn mức AI.** Tài liệu hiện hành mô tả hạn mức theo lượng tính toán, chịu ảnh hưởng bởi độ phức tạp của prompt, độ dài cuộc trò chuyện, mô hình và tính năng. Google hướng dẫn cách xem mức còn lại và thời điểm làm mới trong sản phẩm. Con số nguồn mỗi notebook không dùng để suy ra lượt chat hay chi phí mỗi truy vấn. [Quản lý hạn mức][limits] · [Các gói][plans]
- **Hàm ý cho DocumentAssistant.** Nên tách dung lượng nguồn, tải xử lý PDF và chi phí sinh câu trả lời hoặc tạo đầu ra. Khi thử nghiệm nội bộ, đo mỗi lượt hỏi đáp và mỗi thao tác tổng hợp theo số nguồn, độ dài hoặc mức sử dụng thực tế của hệ thống. Chưa có kết quả đo chi phí ở R-02.

### 4.2. Ưu và nhược điểm có căn cứ

| Quan sát | Ý nghĩa đối với người dùng và nhóm đồ án |
| --- | --- |
| Chọn nguồn trước khi hỏi, mở đoạn trích từ câu trả lời. [Hỏi đáp và trích dẫn][chat] · [Nhập nguồn][sources] | Người dùng kiểm soát phạm vi và có đường quay về bằng chứng. Có thể thiết kế màn hình DocumentAssistant theo cùng chuỗi thao tác, rồi đo riêng độ đúng của câu trả lời và vị trí. |
| Từ nguồn đã nhập có thể tạo ghi chú, báo cáo hoặc bảng và đưa một số đầu ra sang Docs/Sheets. [Ghi chú][notes] · [Tạo và xuất nội dung][notebook] | Các thao tác đọc, tổng hợp và chia sẻ kết quả liền mạch. Với MVP, một mẫu tóm tắt có căn cứ là bước nhỏ dễ đánh giá trước khi đầu tư vào nhiều kiểu nội dung. |
| Trình xem nguồn có thể trình bày nội dung khác định dạng gốc. Nguồn ngắn có thể được dẫn ở cấp tài liệu. [Nhập nguồn][sources] · [FAQ][faq] | Với khóa luận, nhóm vẫn cần phân biệt vị trí trong trình xem và số trang trên PDF gốc. Khi vị trí chưa xác định được, giao diện phải thể hiện mức độ cụ thể của trích dẫn. |
| Nội dung Studio đã tạo không tự cập nhật khi sửa hoặc xóa nguồn. Thay đổi trên Docs/Sheets đã xuất không đồng bộ ngược. [Nhập nguồn][sources] · [Tạo và xuất nội dung][notebook] | Người đọc có thể gặp bản tóm tắt cũ sau khi nguồn thay đổi. Nếu DocumentAssistant lưu đầu ra dài hạn, nên hiển thị bản nguồn đã dùng hoặc báo cần tạo lại. |
| Có giới hạn nguồn, hạn mức sinh nội dung và khác biệt giữa web và di động. [Các gói][plans] · [Hạn mức][limits] · [Hướng dẫn di động][mobile] | Việc so sánh nên ghi ngày, nền tảng và loại tài khoản. Kết quả một luồng trên web chỉ xác nhận luồng đó. |

### 4.3. Bảo mật và dữ liệu

- Google mô tả **Viewer** là người có quyền đọc nội dung được chia sẻ. **Editor** có thể thay đổi nguồn và ghi chú, đồng thời có thêm quyền chia sẻ. Với nguồn từ Drive, Google mô tả nguồn có thể trở thành không khả dụng nếu quyền Drive bị mất hoặc tệp bị xóa. Đây là căn cứ để nhóm khảo sát việc truyền quyền từ tài liệu đến tầng hỏi đáp. [Quyền notebook][notebook] · [Nhập nguồn Drive][sources]
- **Chat View** thay đổi phần nội dung hiển thị mặc định. Tài liệu Google ghi rõ chế độ này vẫn giữ khả năng truy cập bên dưới của viewer. Do đó, một màn hình ẩn tài liệu và một quyết định thu hồi quyền cần được đánh giá bằng các tiêu chí riêng. [Quyền notebook][notebook] · [Chia sẻ công khai][sharing]
- Chính sách Google phân biệt tài khoản cá nhân khi người dùng gửi phản hồi và tài khoản Workspace/Workspace for Education. Tài liệu công bố rằng với các tài khoản Workspace đủ điều kiện, nội dung làm việc không dùng để huấn luyện và không có người đánh giá xem theo điều kiện được mô tả. Khi so sánh, ghi đúng loại tài khoản và xem các quy định của tổ chức sử dụng. [Thông báo quyền riêng tư][privacy] · [Các gói][plans]

## 5. Giá trị tham khảo và đề xuất cho DocumentAssistant

### 5.1. Kết nối với các bài khảo sát khác

| Báo cáo của nhóm | Cách dùng kết quả cùng với R-02 |
| --- | --- |
| [R-01 Zotero][zotero] | Dùng cho quyết định về quản lý tài liệu, trường thư mục, đọc PDF và trích dẫn học thuật. So sánh với R-02 để tách yêu cầu trích dẫn trong câu trả lời AI khỏi nhu cầu tạo tài liệu tham khảo. |
| [R-03 Anara][anara] | Đối chiếu cùng một cặp PDF và cùng một câu hỏi về chọn nguồn, đoạn trích và đọc bên cạnh tài liệu. Hai thiết kế tương tự giúp nhóm xem bước nào là cần thiết trong giao diện của mình. |
| [R-04 Onyx][onyx] | Dùng khi thiết kế ingestion, truy xuất nội dung và truyền quyền vào RAG. R-02 bổ sung tiêu chí người dùng có thể quan sát khi hỏi và kiểm tra bằng chứng. |
| [R-05 Paperguide][paperguide] | Dùng để quyết định cấu trúc literature matrix. R-02 bổ sung cách đưa nội dung nguồn thành bảng và chuyển bảng sang luồng làm việc bên ngoài. |

### 5.2. Phạm vi v1 đề xuất

Đề xuất chỉ làm một luồng hoàn chỉnh trước **Tạo dự án → nhập PDF có lớp văn bản → chọn nguồn được phép → hỏi → mở đúng bằng chứng**. Luồng này giải quyết tình huống đọc và kiểm tra tài liệu của nhóm sinh viên. Ưu tiên dưới đây là kết quả phân tích R-02 để nhóm thảo luận.

| Ưu tiên | Tính năng đề xuất | Tiêu chí nghiệm thu gợi ý |
| --- | --- | --- |
| MVP | Nhập PDF vào dự án và hiển thị trạng thái | Tệp có lớp văn bản hiển thị đang xử lý, sẵn sàng hoặc lỗi có lý do. Tệp chưa sẵn sàng không được dùng để trả lời. Người dùng nhìn thấy tài liệu thuộc dự án nào. |
| MVP | Giới hạn nguồn theo quyền và theo lựa chọn của người dùng | Phạm vi truy vấn là phần giao giữa tài liệu được chọn, tài liệu xử lý xong và tài liệu người dùng có quyền đọc. Một phiên chat có thể chọn một hoặc nhiều nguồn trong dự án. |
| MVP | Câu trả lời có trích dẫn mở được và phản hồi khi thiếu bằng chứng | Với một nhận định từ PDF, trích dẫn hiện tên tệp, trang PDF gốc và đoạn hỗ trợ nếu xác định được. Bấm mở để kiểm tra. Khi không có bằng chứng đủ trong các nguồn hợp lệ, hiển thị thông báo thiếu căn cứ và cho biết phạm vi đã dùng. |
| MVP | Quyền tối thiểu ở cấp dự án | Owner quản lý thành viên, Editor thêm tài liệu, Viewer đọc và hỏi trên nguồn được cấp quyền. Sau khi quyền tài liệu bị thu hồi, truy vấn mới không lấy nội dung từ tài liệu đó và liên kết nguồn không cấp quyền mở tệp. |
| Nếu nhóm còn năng lực | Một mẫu tóm tắt nghiên cứu | Mẫu gồm mục tiêu, phương pháp, kết quả và hạn chế nếu nguồn có dữ liệu. Mục chưa có thông tin được đánh dấu rõ. Mỗi nhận định chính truy về nguồn. |
| Sau khi chứng minh luồng chính | Literature matrix nhiều tài liệu, OCR tiếng Việt trên bản scan và chú thích offline | Đo chi phí theo số tài liệu trước khi triển khai bảng tự động. Dùng bộ scan nhỏ để đánh giá việc đọc chữ và giữ số trang. Xác nhận tần suất cần làm việc offline trước khi làm đồng bộ đa thiết bị. |

### 5.3. Quyết định đề nghị nhóm chốt

1. **V1 phục vụ ai và làm việc theo phạm vi nào?** Đề xuất một nhóm nghiên cứu nhỏ làm việc trong dự án có danh sách thành viên. Nếu nhóm chọn người dùng cá nhân trước, vẫn cần thiết kế rõ phạm vi tài liệu cho mỗi câu hỏi.
2. **Thế nào là trích dẫn đạt yêu cầu?** Đề xuất kiểm tra cả nội dung đoạn và vị trí khi bấm. Với PDF gốc, nhóm cần thống nhất cách hiển thị số thứ tự trang và nhãn trang in trong tệp nếu hai giá trị khác nhau.
3. **Đầu ra tổng hợp đầu tiên là gì?** Đề xuất ưu tiên một mẫu tóm tắt có căn cứ sau khi hỏi đáp ổn định. Đưa literature matrix vào MVP nếu người dùng mục tiêu cần so sánh nhiều bài thường xuyên và nhóm có kết quả đo chi phí phù hợp.

## 6. Bằng chứng và kiểm chứng sau khảo sát

| ID | Kết luận được dùng trong báo cáo | Bằng chứng công khai |
| --- | --- | --- |
| E01 | NotebookLM đổi tên thành Gemini Notebook. | [Thông báo Google][rename] |
| E02 | Người dùng có thể nhập và chọn nguồn cho câu hỏi. Trạng thái quyền Drive có thể ảnh hưởng khả năng dùng nguồn. | [Nhập và đồng bộ nguồn][sources] |
| E03 | Chat hỗ trợ xem đoạn dẫn và mở nguồn trong ngữ cảnh. Có trường hợp tham chiếu cả tài liệu. | [Hỏi đáp][chat] · [FAQ][faq] |
| E04 | Có ghi chú, báo cáo, bảng dữ liệu và xuất một số đầu ra. Quyền chia sẻ cần quản lý riêng ở tệp xuất. | [Ghi chú][notes] · [Tạo, chia sẻ và xuất nội dung][notebook] |
| E05 | Chia sẻ cấp notebook có Viewer/Editor. Chế độ chat view có phạm vi giao diện được mô tả. | [Quyền notebook][notebook] · [Chia sẻ công khai][sharing] |
| E06 | Giới hạn nguồn theo gói và cơ chế quản lý hạn mức AI. | [Các gói][plans] · [Hạn mức][limits] · [Google One Việt Nam][pricing] |
| E07 | Có lựa chọn tiếng Việt cho đầu ra và trải nghiệm Audio Overview trên thiết bị hỗ trợ. | [Ngôn ngữ đầu ra][language] · [Audio Overview][audio] · [Hướng dẫn di động][mobile] |
| E08 | Cách xử lý dữ liệu và phản hồi phụ thuộc loại tài khoản. | [Thông báo quyền riêng tư][privacy] |

### 6.1. Kịch bản dành cho đợt thực nghiệm

| Test | Cách làm trong đợt thực nghiệm | Ghi bằng chứng |
| --- | --- | --- |
| T01 — Nhập nguồn | Dùng hai PDF công khai có văn bản chọn được, một tiếng Việt và một tiếng Anh. Chọn tài liệu có đáp án tham chiếu đã biết. Nếu thử OCR, thêm một bản scan riêng để phân biệt. | Tên và đặc điểm tệp, nền tảng/gói, trạng thái, phần văn bản và trang đọc được. |
| T02 — Hỏi và trích dẫn | Hỏi một câu có căn cứ ở một PDF và một câu cần cả hai PDF. Mở từng trích dẫn. | Câu hỏi, câu trả lời, đoạn gốc, vị trí trong trình xem, số trang gốc và kết quả đối chiếu. |
| T03 — Phạm vi nguồn và thiếu bằng chứng | Bỏ chọn tài liệu duy nhất chứa đáp án, bắt đầu cuộc trò chuyện mới rồi hỏi lại. Thử thêm một câu chắc chắn không có đáp án trong cả hai nguồn. | Nguồn đã chọn, cách báo thiếu căn cứ và nhận định nào không được nguồn hỗ trợ. |
| T04 — Tổng hợp | Tạo một bản tóm tắt và bảng hai bài theo các trường phương pháp, kết quả, hạn chế. Kiểm tra ít nhất một ô có dữ liệu và một ô thiếu dữ liệu. | Trích dẫn của ô, nội dung xuất, sai lệch và cách ứng dụng biểu diễn ô thiếu. |
| T05 — Chia sẻ | Trong notebook thử nghiệm chỉ chứa nguồn công khai, so sánh quyền Owner/Editor/Viewer với một tài khoản kiểm thử. Dùng chức năng chính thức để đổi quyền rồi kiểm tra lại quyền xem nguồn. | Hành vi ở từng vai trò, tài khoản thử nghiệm và đặc điểm quyền được ghi ở mức cần thiết. |

**Tình trạng T01–T05** — chưa chạy. Các URL ở E01–E08 là bằng chứng tài liệu. Chưa có screenshot thao tác, kết quả đo độ đúng, thời gian phản hồi hoặc kiểm thử quyền. Khi có lần thực nghiệm, ghi ngày, nền tảng, gói, nguồn, prompt, kết quả và ảnh đã che thông tin không cần thiết. Bộ kết quả này có thể đặt dưới `02-research/market/evidence/R-02-notebooklm/` theo quy ước của các báo cáo trong sprint.

Khi so sánh với Anara, dùng cùng nguồn và câu hỏi. Ghi ba tỷ lệ riêng gồm câu có căn cứ được trả lời đúng trên tổng số câu có đáp án, trích dẫn đúng đoạn và mở đúng vị trí trên tổng số trích dẫn đã kiểm tra, và câu được báo thiếu căn cứ trên tổng số câu cố ý thiếu dữ liệu. Với DocumentAssistant, nhóm có thể dùng Recall@k và MRR để đánh giá việc tìm đoạn. Hai chỉ số này cần danh sách các đoạn hệ thống đã truy xuất và bộ đoạn chuẩn, nên không suy ra được chỉ từ câu trả lời hiển thị trong ứng dụng bên ngoài.

### 6.2. Điểm cần review

- Xác nhận mục tiêu chung của R-02 và đối tượng dùng v1 dựa trên [Product Overview][overview].
- Đối chiếu các dòng có/không/chưa xác minh với ma trận chung của [PBI-001](https://trello.com/c/Szgx0sFq).
- Thống nhất đề xuất về phạm vi nguồn, trích dẫn và phản hồi thiếu bằng chứng trước khi ghi vào yêu cầu chức năng. Reviewer đề xuất là Nhân Võ theo [R-02](https://trello.com/c/jwB0YY01).

[product]: https://notebook.google.com/
[help]: https://support.google.com/gemininotebook/
[rename]: https://blog.google/innovation-and-ai/products/gemini-notebook/notebooklm-gemini-notebook/
[sources]: https://support.google.com/gemininotebook/answer/16215270?co=GENIE.Platform%3DDesktop&hl=en
[chat]: https://support.google.com/gemininotebook/answer/16179559
[faq]: https://support.google.com/gemininotebook/answer/16269187
[notebook]: https://support.google.com/gemininotebook/answer/16206563?co=GENIE.Platform%3DDesktop&hl=en
[notes]: https://support.google.com/gemininotebook/answer/16262519
[reports]: https://support.google.com/gemininotebook/answer/18323649?hl=en
[audio]: https://support.google.com/gemininotebook/answer/16212820
[language]: https://support.google.com/gemininotebook/answer/16261963?co=GENIE.Platform%3DDesktop&hl=en
[mobile]: https://support.google.com/gemininotebook/answer/16296687
[sharing]: https://support.google.com/gemininotebook/answer/16322204?co=GENIE.Platform%3DDesktop&hl=en
[privacy]: https://support.google.com/gemininotebook/answer/17004255
[plans]: https://support.google.com/gemininotebook/answer/16213268
[limits]: https://support.google.com/gemininotebook/answer/17670842
[pricing]: https://one.google.com/intl/vi_vn/about/google-ai-plans/
[rag]: https://docs.cloud.google.com/docs/ai-ml/generative-ai/glossary?hl=en
[overview]: https://github.com/Capstone-TeacherMATuan/DocumentAssistant/blob/docs/01-product/product-overview.md
[zotero]: https://github.com/Capstone-TeacherMATuan/DocumentAssistant/blob/doc-task/R-01-zotero/02-research/market/R-01-zotero.md
[anara]: https://github.com/Capstone-TeacherMATuan/DocumentAssistant/blob/doc-task/R-03-anara/02-research/market/R-03-Anara.md
[onyx]: https://github.com/Capstone-TeacherMATuan/DocumentAssistant/blob/doc-task/R-04-onyx/02-research/market/R-04-onyx.md
[paperguide]: https://github.com/Capstone-TeacherMATuan/DocumentAssistant/blob/doc-task/R-05-paperguide/02-research/market/R-05-paperguide.md
