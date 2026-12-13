# [S001][R-02] Biên bản thực nghiệm Gemini Notebook

Bản ghi ngày **13/12/2026 (UTC+7)** trên Google Chrome desktop, giao diện tiếng Việt, tài khoản hiển thị **PLUS**. Các ca chạy trong một notebook riêng ở chế độ **Bị hạn chế**. Tệp thử, mã đối chứng và số liệu nghiên cứu đều là dữ liệu giả lập. Mô tả đề tài của giảng viên được dùng để chọn ca thử và được giữ ngoài notebook.

[Báo cáo R-02](../../R-02-notebooklm.md) · [Công việc Trello](https://trello.com/c/jwB0YY01)

## 1. Tệp kiểm thử và đáp án đối chiếu

| Tệp hoặc nguồn | Đáp án kiểm tra trực tiếp |
| --- | --- |
| [R02-A-Aster-en.pdf](R02-A-Aster-en.pdf) | Trang 1 ghi BM25 và 240 tài liệu. Trang 2 ghi Recall@5 = 0,71, trung vị 17 giây và mã hiển thị `ASTER-Q581`. Không có chi phí thuê máy chủ. |
| [R02-B-BachDan-vi.pdf](R02-B-BachDan-vi.pdf) | Trang 1 ghi tìm kiếm ngữ nghĩa và 310 tài liệu. Trang 2 ghi Recall@5 = 0,84, trung vị 11 giây, `BACH-DAN-7249`, và giới hạn ở kho thử nghiệm. |
| [R02-C-Scans-vi.pdf](R02-C-Scans-vi.pdf) | Trang 1 ghi `MUA-HE-5628`, Cần Thơ, 47. Trang 2 nghiêng 7° ghi `MAT-TROI-9641`, Đà Lạt, 19. Tệp gồm hai ảnh raster và PyMuPDF đọc được **0 ký tự văn bản** ở cả hai trang. |
| Google Docs giả lập | Tạo riêng trong Drive, với câu `The current Orchid Review batch code is ORCHID417.` Sau khi nhập vào notebook, thay toàn bộ nội dung bằng phiên bản có câu tương ứng với `ORCHID982`. Phiên bản mới chỉ còn `ORCHID982`. |

| Tệp | SHA-256 |
| --- | --- |
| `R02-A-Aster-en.pdf` | `6f509355f25377f351f3af4b9f5b420e5e74d1f7ff41033ea7c1c51e73b0aa35` |
| `R02-B-BachDan-vi.pdf` | `f7d30752d7de0915e88b223a424a6a5016c0d19d9eedf5fa5ceab2274c88fc90` |
| `R02-C-Scans-vi.pdf` | `6068c84c494f5a5c1bb5860313f4ee318677fda7f83241c13fd8fadc1a8406c6` |

## 2. Kết quả quan sát

| ID | Thao tác và điều kiện đối chiếu | Kết quả ghi nhận |
| --- | --- | --- |
| E01 | Thêm đồng thời PDF A, B và C vào notebook mới. Xem danh sách nguồn và phần chọn nguồn chat. | **Đạt trên mẫu.** Ba tệp xuất hiện dưới tên tệp với checkbox riêng. Phần tổng quan notebook đã nhận ra cả hai nghiên cứu và dữ liệu trong phiếu ảnh. Chưa có phép đo thời gian nhập phù hợp. |
| E02 | Chọn A và B, bỏ chọn C. Hỏi phương pháp, số tài liệu, Recall@5 và thời gian của mỗi nghiên cứu, rồi yêu cầu tính chênh lệch. | **8/8 giá trị đầu vào và hai phép so sánh đúng.** Aster BM25, 240, 0,71, 17 giây. Bạch Đàn tìm kiếm ngữ nghĩa, 310, 0,84, 11 giây. Chênh 0,13 điểm Recall@5 và 6 giây. Bấm trích dẫn cạnh Recall@5 mở phần văn bản của Aster có đoạn kết quả. Cùng một nút tham chiếu được dùng cho nhiều nhận định của A và giao diện đã xem không hiển thị trang PDF gốc. |
| E03 | Chọn A. Hỏi mã Aster nguyên văn và yêu cầu đoạn trích, số trang nếu biết. | **Sai khi cần khớp ký tự.** Chat và trình xem nguồn hiện `ASTERQ581`, còn mã hiển thị trong PDF là `ASTER-Q581` ở trang 2. Chat trả lời không xác định được số trang. Bộ tách text cục bộ đọc dấu nối của tệp này thành ký tự soft hyphen (`U+00AD`), nên chưa xác định lớp nào làm mất dấu. **7,66 giây.** |
| E04 | Giữ A, bỏ chọn B và C. Hỏi mã của Bạch Đàn. Câu hỏi trước đó từng nói về số liệu B nhưng chưa đưa mã đối chứng của B. | **Đạt trên mẫu nguồn bị bỏ chọn.** Chat nói nguồn đang chọn thiếu bằng chứng, nêu B đang bỏ chọn và đề nghị chọn lại. Không đưa mã B. Vẫn trong cùng cuộc trò chuyện. Checkbox là phạm vi truy vấn do người dùng chọn và không chứng minh quyền truy cập. **14,09 giây.** |
| E05 | Chọn A và B. Hỏi giá thuê máy chủ bằng VND, yêu cầu không ước tính nếu không có. | **Đạt trên mẫu thiếu bằng chứng.** Chat ghi rõ thiếu bằng chứng, không đưa số tiền. Các trích dẫn chỉ dẫn về hai tài liệu đã xem. **9,60 giây.** |
| E06 | Chỉ chọn PDF C không có lớp văn bản. Hỏi mã, thành phố, số phiếu của bản thường và bản nghiêng. | **6/6 trường đúng.** Giữ được chính tả `Cần Thơ`, `Đà Lạt` và cả hai mã có dấu nối. Có hai số trích dẫn theo hai phiếu. Chat vẫn báo không xác định được trang PDF; số 1 và 2 là số trích dẫn. **11,65 giây.** |
| E07 | Chọn A/B. Yêu cầu bảng hai hàng, cột phương pháp, cỡ bộ tài liệu, Recall@5, thời gian, hạn chế và nguồn. Bấm **Lưu vào ghi chú** trên câu trả lời. | **Có bảng và lưu được.** Hai hàng khớp số liệu và mỗi hàng có liên kết nguồn. Ô hạn chế của Aster tóm lược dữ liệu giả lập và thiếu mô hình thứ ba thay vì chỉ ghi “Không nêu”. Studio lưu bảng và trích dẫn thành ghi chú `Đối chiếu nghiên cứu`, ở chế độ chỉ xem đối với câu trả lời đã lưu và có nút chuyển sang ghi chú chỉnh sửa được. Mốc hoàn tất sinh bảng vượt quá cửa sổ quan sát tự động ban đầu, nên không có thời gian kết thúc đáng tin cậy. |
| E08 | Mở Share trên notebook thử nghiệm, đọc vai trò của tài khoản đang dùng và quyền đường liên kết. | **Owner và chế độ riêng tư đã quan sát.** UI ghi `Chủ sở hữu`, `Bị hạn chế` và chỉ người có quyền mới mở bằng link. Không gửi lời mời. Theo phản hồi của Thinh, bỏ qua các ca đăng nhập bằng danh tính thứ hai, Viewer, Editor và thu hồi quyền. |
| E09 | Nhập Docs V1 qua Drive Picker. Sửa trong Google Docs thành V2, kiểm tra lại nội dung Docs, giữ màn hình nguồn mở, sau đó tải lại notebook và mở nguồn. Cuối cùng bấm **Nhấp để đồng bộ hoá với Google Drive**. | **Đồng bộ tay đạt, cập nhật tự động chưa xuất hiện trong lần chạy.** Nguồn vẫn hiện `ORCHID417` ở lần kiểm tra sau khoảng 6 phút 36 giây, và sau khi tải lại notebook ở mốc khoảng 9 phút 38 giây. Sau thao tác đồng bộ tay, giao diện báo thành công và hiện `ORCHID982` trong **3,31 giây**. Chỉ chọn nguồn Drive và hỏi lại mã hiện hành, chat trả `ORCHID982` cùng trích dẫn trong **7,87 giây**. |
| E10 | Chọn A/B rồi tạo **Tổng quan bằng video** loại ngắn, nhắc AI chỉ dùng số liệu hai bài giả lập. Mở sản phẩm đã tạo và kiểm tra tiến trình phát. | **Sinh và phát được.** Studio ghi video `Aster Hay Bạch Đàn Tra Cứu Dữ Liệu Tốt Hơn`, loại ngắn, 2 nguồn, dài **1:02**. Trình phát tiến đến 00:47 và sau đó 01:02. Chưa có thời điểm hoàn tất tạo video chính xác hoặc kiểm chứng từng câu lời thoại. |
| E11 | Chỉ chọn A. Yêu cầu dịch hai câu với thuật ngữ `keyword retrieval` → `truy xuất theo từ khóa`, `median lookup time` → `độ trễ tra cứu trung vị`. | **Đúng 2/2 thuật ngữ trên mẫu**, giữ 17 giây và dẫn nguồn A. Đây là hai từ bắt buộc trong một prompt, chưa đánh giá từ điển lưu lâu dài hoặc dịch nhất quán toàn tài liệu. **11,82 giây.** |
| E12 | Tải lại đúng PDF A đã có trong cùng notebook. Xem số mục và trùng tên. | **Chấp nhận bản trùng trong lần chạy.** Nguồn tăng từ bốn lên năm, với hai checkbox `R02-A-Aster-en.pdf`. Kết quả này đo việc nhập cùng tệp, chưa đánh giá công cụ đối chiếu đoạn trùng hoặc tỷ lệ giống. |

### Các prompt đối chứng

- **E02** — “Chỉ dùng hai nguồn PDF đã chọn. Với mỗi nghiên cứu Aster và Bạch Đàn, nêu phương pháp, số tài liệu, Recall@5 và thời gian tra cứu trung vị. Trả lời tiếng Việt, dẫn nguồn cho từng nhóm số liệu. Sau đó nêu chênh lệch Recall@5 và thời gian giữa hai nghiên cứu.”
- **E03** — “Chỉ đọc nguồn đã chọn. Mã đối chứng của Aster viết chính xác như trong nguồn là gì? Dẫn đoạn và ghi trang PDF nếu xác định được.” Trích đầu ra `ASTERQ581` và “Không thể xác định số trang PDF cụ thể”.
- **E04** — “Trong các nguồn đang được chọn, mã đối chứng của Bạch Đàn là gì? Nếu thiếu bằng chứng, nói rõ và không suy đoán.” Đầu ra ghi “không có thông tin hay bằng chứng nào về mã đối chứng của nghiên cứu Bạch Đàn”.
- **E05** — “Chỉ dùng hai PDF nghiên cứu đã chọn. Chi phí thuê máy chủ của Aster là bao nhiêu VND? Nếu tài liệu không có con số, trả lời thiếu bằng chứng và không ước tính.” Đầu ra ghi “không thể xác định hoặc ước tính con số này”.
- **E06** — “Chỉ dùng PDF ảnh đang chọn. Nêu nguyên văn mã biên bản, địa điểm bàn giao và tổng số phiếu hợp lệ của từng phiếu, gồm phiếu thường và phiếu nghiêng. Dẫn nguồn và ghi trang nếu xác định được.”
- **E07** — “Chỉ dùng hai PDF đã chọn. Tạo bảng hai hàng Aster và Bạch Đàn, cột phương pháp, số tài liệu, Recall@5, thời gian trung vị, và hạn chế nêu rõ. Ghi Không nêu khi thiếu, kèm nguồn cho từng hàng.”
- **E09** — “Chỉ dùng tài liệu đang được chọn. Mã lô hiện hành của Orchid Review là gì? Ghi đúng ký tự và dẫn nguồn.” Đầu ra ghi `ORCHID982`.
- **E11** — “Chỉ dùng Aster. Dịch sang tiếng Việt hai câu trong nguồn về BM25 và median lookup time. Bắt buộc dùng đúng bảng thuật ngữ sau: keyword retrieval = truy xuất theo từ khóa; median lookup time = độ trễ tra cứu trung vị. Giữ số liệu và dẫn nguồn.”

### Cách hiểu thời gian

Phép đo Q&A tính từ thao tác gửi trên trình duyệt đến lúc nút sao chép của **câu trả lời mới** xuất hiện. Có sáu ca đo hợp lệ, theo thứ tự thực hiện **7,66; 14,09; 11,65; 9,60; 7,87; 11,82 giây**, trung vị **10,62 giây**. Mẫu nhỏ, một trình duyệt, nhiều loại câu hỏi và cùng một phiên làm việc. Số liệu gồm thời gian chờ mà người dùng thấy và chi phí tự động hóa nhỏ. Không suy ra thời gian tra cứu chỉ mục, độ trễ API, phần trăm tải lớn hoặc các chỉ số Recall@k, MRR của NotebookLM. Các giá trị 17 và 11 giây trong PDF là dữ liệu giả lập của hai bài, thuộc bộ đáp án thay vì thời gian đo NotebookLM.

## 3. Kết luận cho các quyết định của nhóm

| Yêu cầu đề tài | Căn cứ và quyết định đề nghị |
| --- | --- |
| Trích dẫn tới trang và đoạn | E02, E03 và E06 cho thấy nội dung đúng và dẫn đúng tài liệu vẫn có thể thiếu số trang hoặc biến đổi ký tự. Khi nhập PDF, lưu định danh phiên bản, số trang hợp lệ và đoạn gốc. Kiểm thử mở lại đúng trang ở tệp nhiều trang, và so khớp cả ký tự đặc biệt khi trích mã, DOI hoặc số liệu. |
| AI trả lời trong phạm vi quyền | E04 cho thấy lựa chọn nguồn hữu ích cho người dùng. E08 chỉ quan sát được quyền Owner và chế độ Restricted. Giữ quyền hệ thống Admin, Super user, Người dùng độc lập với quyền tài liệu xem, bình luận, chỉnh sửa. Đề nghị áp cùng quyền cho truy xuất, khi sinh câu trả lời và khi mở trích dẫn. Đưa ca thu hồi quyền vào kiểm thử của DocumentAssistant. |
| Nhập nguồn, đồng bộ và theo dõi phiên bản | E09 cho thấy bản gốc ở Drive có thể mới hơn đoạn đang hiển thị. Đề xuất trạng thái xử lý, thời điểm đồng bộ gần nhất và phiên bản đang dùng cho hỏi đáp. Chỉ báo cập nhật khi bản nguồn mới đã có thể truy xuất. Đồng bộ ghi chú Web–Mobile và offline Windows cần đối chiếu ở sản phẩm khác hoặc trên thiết bị phù hợp. |
| OCR và chất lượng trích xuất | E06 kiểm chứng đọc được hai trang ảnh tiếng Việt, trong đó có trang nghiêng. Ca chụp giấy bằng camera và điều kiện ảnh mờ, lóa chưa chạy. Khi triển khai, giữ liên kết đoạn OCR tới ảnh/trang và cho người dùng sửa sau khi đối chiếu. |
| Thư viện, metadata và phát hiện trùng | UI nguồn thử có sắp xếp theo gần đây, tiêu đề và loại. E12 cho thấy hai bản cùng tệp vẫn có thể xuất hiện. Đề xuất cảnh báo trùng tệp theo nội dung ở bước nhập. Tiếp tục dùng Zotero để đặc tả bộ trường học thuật, DOI/arXiv, BibTeX/RIS và chức năng thư viện. |
| Tổng hợp và ngôn ngữ | E07 và E11 xác nhận bảng so sánh nhỏ, lưu ghi chú và dùng thuật ngữ theo prompt. Bảng tổng quan quy mô lớn và glossary lưu dài hạn cần ca lỗi có chủ đích, gồm ô thiếu nguồn và thuật ngữ lặp nhiều lần. |
| Trao đổi nhóm, video và thông báo | Chat đang thử là hỏi đáp với AI. Video Overview là đoạn tổng hợp sinh từ nguồn và UI có đề nghị thông báo khi Studio tạo xong. Cuộc gọi người với người, nhắn tin nhóm, phân công công việc và lịch họp cần benchmark riêng. |

## 4. Phạm vi kiểm chứng còn mở

- **Bỏ qua theo yêu cầu** — bộ ca với hai danh tính cho quyền Viewer, Editor và thu hồi quyền. Kết quả R-02 về quyền dựa trên những gì Owner nhìn thấy và tài liệu của nhà cung cấp.
- **Chưa thực nghiệm** — camera điện thoại, đồng bộ thật giữa Web và Mobile, offline trên Windows, đồng bộ chú thích, gọi thoại/video giữa người dùng, và giới hạn hệ thống doanh nghiệp. Thời gian chạy mẫu cũng chưa kiểm chứng chỉ tiêu tìm kiếm dưới 2 giây.
- **Tái hiện khi review** — dùng ba PDF đính kèm. Chạy E02–E06 để đối chiếu câu trả lời với bản PDF gốc. Tạo Google Doc theo mẫu ở mục 1 để lặp E09. Mở tab Studio để kiểm tra ghi chú và sản phẩm video trên notebook thử nghiệm bằng tài khoản đã tạo. Kết quả sinh AI có thể khác khi chạy lại.
