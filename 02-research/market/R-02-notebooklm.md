# [S001][R-02] Khảo sát Gemini Notebook (NotebookLM)

| Thuộc tính | Nội dung |
| --- | --- |
| Dự án | DocumentAssistant |
| Sprint và công việc | S001 / [R-02](https://trello.com/c/jwB0YY01) thuộc [PBI-001](https://trello.com/c/Szgx0sFq) |
| Người phụ trách và reviewer đề xuất | Thinh Nguyen và Nhân Võ |
| Ngày khảo sát | 12–13/12/2026 (UTC+7) |
| Phiên bản | 0.2 — Khảo sát tài liệu và thực nghiệm trên Chrome desktop |
| Phạm vi bằng chứng | Tài liệu chính thức, bốn báo cáo S001 và 12 ca quan sát trên notebook thử nghiệm riêng với tệp giả lập. [Biên bản và tệp đối chứng][experiment] |
| Tình trạng nộp | [PR #3 vào nhánh `docs`](https://github.com/Capstone-TeacherMATuan/DocumentAssistant/pull/3) · [Theo dõi review trên Trello](https://trello.com/c/jwB0YY01) |

## Kết quả cần mang vào sprint review

- **Nội dung và trích dẫn cần được chấm riêng.** Chat trả đúng 8/8 thông tin và hai phép so sánh ở ca Aster/Bạch Đàn, đọc đúng 6/6 trường trên hai trang PDF ảnh. Trích dẫn đã kiểm tra mở văn bản nguồn mà chưa thấy số trang gốc. Một mã đọc từ PDF văn bản mất dấu nối. [Biên bản E02–E06][experiment]
- **Làm rõ phiên bản của tài liệu được dùng.** NotebookLM vẫn hiện mã Drive cũ sau khi mở lại ở mốc khoảng 9 phút 38 giây. Bấm đồng bộ tay cho thấy mã mới trong 3,31 giây và chat trả đúng mã mới. Tải lại đúng một PDF tạo thêm nguồn trùng. [Biên bản E09 và E12][experiment]
- **Tách thao tác cộng tác từ công cụ AI.** Notebook thử hiện Owner và chế độ Restricted. Người dùng yêu cầu bỏ qua ca hai tài khoản, nên quyền Viewer/Editor và thu hồi quyền chưa được thực nghiệm. Studio tạo và phát được video tổng quan 1:02 từ hai nguồn. Đề tài còn có nhắn tin, gọi và phân quyền ở cấp cá nhân, dự án và đơn vị. [Biên bản E08 và E10][experiment]
- **Số đo trải nghiệm.** Sáu lượt hỏi đáp đo từ gửi tới khi có nút sao chép câu trả lời mới, trung vị 10,62 giây và khoảng 7,66–14,09 giây. Đây là kết quả quan sát trên các truy vấn nhỏ ở một phiên, dùng để thảo luận cách báo trạng thái chờ trong v1. [Phương pháp đo][experiment]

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

Trong thực nghiệm, nhóm thêm hai PDF giả lập bằng tiếng Anh và tiếng Việt, rồi hỏi nghiên cứu nào có Recall@5 cao hơn. Phần nhận định và hai phép tính chênh lệch khớp nguồn. Khi hỏi chi phí máy chủ, hệ thống báo thiếu căn cứ. Trường hợp mã cần sao chép nguyên văn và số trang cho kết quả khác, nên phải kiểm tra riêng. [Biên bản E02–E05][experiment]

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

**Đã thử trên web** ghi nhận hành vi từ notebook thử nghiệm. **Có theo tài liệu** là hành vi được nhà cung cấp mô tả. **Một phần** là bằng chứng có phạm vi hẹp hơn nhu cầu dự án. **Chưa xác minh** dùng khi thiếu bằng chứng phù hợp. **Không trong phạm vi nêu rõ** áp dụng cho giới hạn cụ thể do Google công bố.

| Tiêu chí của nhóm | Kết quả khảo sát | Quan sát và giới hạn |
| --- | --- | --- |
| Nhập tài liệu | Đã thử trên web | Nhập đồng thời hai PDF có văn bản và một PDF ảnh, sau đó thêm một tài liệu qua Drive Picker. Các định dạng khác như DOCX, TXT, Markdown, CSV, PPTX, URL và YouTube công khai do Google mô tả. [Biên bản E01 và E09][experiment] · [Nhập nguồn][sources] |
| Quản lý và tổ chức tài liệu | Đã thử trên web | Gom nguồn trong notebook, chọn từng nguồn cho chat và quan sát ba lựa chọn sắp xếp theo gần đây, tiêu đề và loại. Cây thư mục, bộ sưu tập xuyên notebook và gắn nhãn học thuật chưa được xác minh. [Biên bản E01 và E12][experiment] · [Tạo notebook][notebook] |
| Siêu dữ liệu và phân loại | Một phần | Có tiêu đề nguồn và Source Guide tóm tắt nội dung. Chưa xác minh tự động bóc tách bộ trường thư mục học thuật như DOI, tác giả, năm và bộ từ khóa do dự án quy định. [Nhập nguồn][sources] |
| PDF scan, OCR và chụp bằng mobile | Một phần | Web đọc đúng sáu trường từ hai ảnh tiếng Việt, trong đó một ảnh nghiêng 7°. Chat chưa xác định được số trang PDF. Ca chụp bằng camera di động chưa chạy. [Biên bản E06][experiment] · [Hướng dẫn di động][mobile] |
| Tìm kiếm và gợi ý | Một phần | Có tìm nguồn từ web hoặc Workspace để thêm vào notebook, và hỏi theo nội dung nguồn. Chưa xác minh tìm kiếm ngữ nghĩa trong kho nội bộ Việt–Anh, gợi ý tài liệu trong kho hoặc thời gian phản hồi dưới 2 giây. [Nhập và tìm nguồn][sources] · [Hướng dẫn chat][chat] |
| Đọc, chú thích và ghi chú | Một phần | Có trình xem nguồn. Lưu bảng từ chat vào một ghi chú Studio giữ được trích dẫn, hiển thị chỉ xem và có lệnh chuyển sang bản chỉnh sửa được. Chú thích gắn tọa độ trang, đồng bộ đa thiết bị và offline chưa được thử. [Biên bản E02 và E07][experiment] · [Ghi chú][notes] |
| Hỏi đáp theo tài liệu và nhiều nguồn | Đã thử trên web | So sánh đúng hai nguồn, báo thiếu căn cứ khi câu hỏi vượt phạm vi và khi dữ kiện nằm trong tài liệu đang bỏ chọn. Kết quả xác nhận hành vi trong các ca đã chạy. [Biên bản E02, E04 và E05][experiment] · [Hướng dẫn chat][chat] |
| Trích dẫn trang, đoạn và tài liệu | Một phần | Mở được văn bản của đúng nguồn. Ca mã Aster không tìm được số trang và kết quả mất dấu nối có trong mã hiển thị, còn ca OCR dẫn được hai phần ảnh nhưng chưa có trang gốc. [Biên bản E02, E03 và E06][experiment] · [FAQ][faq] |
| Tóm tắt có cấu trúc | Đã thử trên web ở phạm vi hẹp | Có Source Guide và một bảng tóm tắt hai nghiên cứu qua chat. Một ô hạn chế được diễn giải thay vì chỉ đánh dấu thiếu dữ kiện. Báo cáo Studio và tài liệu dài chưa thử. [Biên bản E07][experiment] · [Tạo báo cáo][reports] |
| Bảng tổng quan tài liệu | Một phần | Chat tạo bảng hai hàng với trích dẫn theo hàng. Xuất Sheets và trích dẫn từng ô ở tính năng Data Tables là luồng cần kiểm tra riêng. [Biên bản E07][experiment] · [Tạo và xuất bảng][notebook] |
| Tiếng Việt và dịch theo bảng thuật ngữ | Một phần | Trả lời bằng tiếng Việt từ nguồn Anh–Việt. Một prompt dịch dùng đúng hai thuật ngữ được chỉ định và giữ số liệu. Từ điển lưu lâu dài và dịch toàn văn chưa thử. [Biên bản E02 và E11][experiment] · [Ngôn ngữ đầu ra][language] |
| Cộng tác và chia sẻ | Một phần | UI của notebook thử hiện Owner và Restricted. Google mô tả Viewer và Editor. Ca với hai tài khoản và thu hồi quyền được bỏ qua theo yêu cầu. [Biên bản E08][experiment] · [Chia sẻ riêng tư][notebook] |
| Xuất dữ liệu | Có theo tài liệu | Có xuất báo cáo sang Docs hoặc Sheets khi phù hợp, và xuất Data Tables sang Sheets. Google lưu ý quyền chia sẻ notebook không được sao chép sang tệp xuất. [Tạo và xuất nội dung][notebook] |
| Bảo mật và dữ liệu | Có theo tài liệu | Có mô tả xử lý dữ liệu theo loại tài khoản, quyền notebook và một số kiểm soát bổ sung cho gói doanh nghiệp. Các cam kết này được ghi theo tài liệu Google. Chưa đo kiểm hệ thống hay chứng minh cơ chế quyền trong pipeline nội bộ. [Quyền riêng tư][privacy] · [Các gói][plans] |
| Kiểm tra trùng lặp bản thảo và đánh giá RAG | Một phần | Tải cùng PDF hai lần tạo hai mục nguồn trong ca thử. Báo cáo phần trăm trùng bản thảo, đo trùng ngữ nghĩa và Recall@k/MRR của NotebookLM chưa xác minh. [Biên bản E12][experiment] |
| Đồng bộ và tự nhập từ thư mục Desktop | Một phần | Nguồn Drive đổi sang bản mới sau khi bấm đồng bộ tay, đồng thời câu trả lời dùng mã mới. Bản mở lại còn cũ ở lần kiểm tra trước thao tác tay. Theo dõi thư mục cục bộ Windows, sync chú thích và chế độ offline chưa thử. [Biên bản E09][experiment] · [Nhập và đồng bộ Drive][sources] |
| Nghe tóm tắt trên mobile | Có theo tài liệu | Có Audio Overview tạo từ nguồn. Đây là tham chiếu cho trải nghiệm nghe tổng quan. Chưa xác minh luồng chuyển nguyên văn một bản tóm tắt thành giọng đọc như đề xuất TTS của dự án. [Tổng quan âm thanh][audio] · [Hướng dẫn di động][mobile] |
| Video, nhắn tin và lịch họp | Một phần | Tổng quan bằng video từ hai nguồn sinh và phát được. Chưa thấy trong luồng thử một thao tác gọi người với người, nhắn tin thành viên hoặc tạo, đổi, hủy lịch họp. [Biên bản E10][experiment] |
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
| MVP | Quyền tối thiểu ở cấp dự án | Giữ ba vai trò hệ thống theo đề tài gồm quản trị viên, super user đại diện đơn vị và người dùng. Áp dụng các quyền xem, bình luận hoặc chỉnh sửa ở lớp đối tượng nếu được đưa vào v1. Khi mất quyền một tài liệu, truy vấn mới và đường dẫn trích dẫn phải tuân theo quyền hiện hành. |
| Nếu nhóm còn năng lực | Một mẫu tóm tắt nghiên cứu | Mẫu gồm mục tiêu, phương pháp, kết quả và hạn chế nếu nguồn có dữ liệu. Mục chưa có thông tin được đánh dấu rõ. Mỗi nhận định chính truy về nguồn. |
| Sau khi chứng minh luồng chính | Literature matrix nhiều tài liệu, OCR tiếng Việt trên bản scan và chú thích offline | Đo chi phí theo số tài liệu trước khi triển khai bảng tự động. Dùng bộ scan nhỏ để đánh giá việc đọc chữ và giữ số trang. Xác nhận tần suất cần làm việc offline trước khi làm đồng bộ đa thiết bị. |

### 5.3. Quyết định đề nghị nhóm chốt

1. **V1 phục vụ ai và làm việc theo phạm vi nào?** Đề xuất một nhóm nghiên cứu nhỏ làm việc trong dự án có danh sách thành viên. Nếu nhóm chọn người dùng cá nhân trước, vẫn cần thiết kế rõ phạm vi tài liệu cho mỗi câu hỏi.
2. **Thế nào là trích dẫn đạt yêu cầu?** Đề xuất kiểm tra cả nội dung đoạn và vị trí khi bấm. Với PDF gốc, nhóm cần thống nhất cách hiển thị số thứ tự trang và nhãn trang in trong tệp nếu hai giá trị khác nhau.
3. **Đầu ra tổng hợp đầu tiên là gì?** Đề xuất ưu tiên một mẫu tóm tắt có căn cứ sau khi hỏi đáp ổn định. Đưa literature matrix vào MVP nếu người dùng mục tiêu cần so sánh nhiều bài thường xuyên và nhóm có kết quả đo chi phí phù hợp.

## 6. Bằng chứng và điều kiện kiểm chứng

### 6.1. Kết quả thực nghiệm và giới hạn

[Tệp kiểm thử, đáp án, prompt, kết quả và phương pháp đo][experiment] là phần bằng chứng thực nghiệm của báo cáo. Biên bản ghi đầy đủ trường hợp đạt, sai lệch và các mục chưa kiểm chứng. Các liên kết Google trong báo cáo giúp đối chiếu phần nhà cung cấp mô tả.

Đề tài quy định ba vai trò **quản trị viên**, **super user** đại diện đơn vị và **người dùng**. Đề tài còn yêu cầu quyền theo cá nhân, dự án, đơn vị, chú thích đồng bộ, OCR camera, đọc ngoại tuyến và giao tiếp nhóm. Ca Owner/Restricted trong NotebookLM cung cấp căn cứ cho mô hình chia sẻ cấp notebook. Ca lọc nguồn cung cấp căn cứ cho thiết kế phạm vi chat. Hành vi Viewer/Editor qua danh tính thứ hai được bỏ qua theo yêu cầu. Chụp camera, đồng bộ native Web–Mobile, offline Windows và nhắn tin/gọi người với người chưa được thử trong phiên Chrome desktop.

Có thể trình bày ba minh chứng tại review. Mở [PDF A](evidence/R-02-notebooklm/R02-A-Aster-en.pdf) ở trang 2 để đối chiếu nguyên văn mã và trích dẫn. Dùng [PDF ảnh C](evidence/R-02-notebooklm/R02-C-Scans-vi.pdf) để lặp truy xuất hai trang OCR. Dùng bản Docs V1/V2 theo biên bản để kiểm tra phiên bản và thời điểm đồng bộ. Cấu hình notebook đã giữ riêng tư.

### 6.2. Điểm cần review

- Xác nhận mục tiêu chung của R-02 và đối tượng dùng v1 dựa trên [Product Overview][overview].
- Đối chiếu các dòng có/không/chưa xác minh với ma trận chung của [PBI-001](https://trello.com/c/Szgx0sFq).
- Thống nhất đề xuất về phạm vi nguồn, trích dẫn và phản hồi thiếu bằng chứng trước khi ghi vào yêu cầu chức năng. Reviewer đề xuất là Nhân Võ theo [R-02](https://trello.com/c/jwB0YY01).

[experiment]: evidence/R-02-notebooklm/ket-qua-thuc-nghiem.md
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
