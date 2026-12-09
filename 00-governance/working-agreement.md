# Working Agreement — bản đề xuất

## Nhịp Sprint
Một Sprint một tuần (thứ Hai đến Chủ nhật, 5 ngày làm việc). Review và Retro thứ Sáu, cuối tuần nghỉ; chu kỳ kế tiếp bắt đầu thứ Hai. Không kéo dài Sprint vì task trễ. Giờ họp thống nhất tại Kickoff.

| Ngày | Hoạt động | Thời lượng gợi ý |
|---|---|---|
| T2 | Planning: goal, capacity, PBI, tasks, owner/reviewer/deadline | 60 phút |
| T2–T6 | Daily Scrum: kiểm tra goal và điều chỉnh kế hoạch | 15 phút/ngày |
| T4–T5 | Nộp PR, review, tích hợp, sửa lỗi | Theo task |
| T5 | Refinement cho Sprint sau | 30 phút |
| T6 | Sprint Review, Retrospective, đóng Sprint | 45 + 30 phút |

## Luồng Trello
Product Backlog → Ready → Sprint To Do → In Progress → In Review → Validation / QA → Done. Ready chỉ dành cho PBI đủ rõ; task kỹ thuật được tạo khi Planning và liên kết PBI cha. PBI cha chỉ Done khi đạt tiêu chí nghiệm thu và DoD. Nếu bị yêu cầu sửa, quay về In Progress. Blocked là nhãn, không cần cột riêng.

## Quy định
- PO sắp xếp PBI; Developers chọn lượng việc phù hợp, ước lượng và tự tổ chức. Cả team thống nhất Sprint Goal.
- Mỗi task có owner, reviewer, deadline nội bộ, acceptance criteria, liên kết PBI/Sprint; ưu tiên nộp review trước thứ Sáu.
- Daily comment trên card Daily Log: ngày, completed, next, blockers, risk, links. Báo blocker ngay, không đợi họp. Async là phương án điều chỉnh của nhóm nếu không họp được.
- Reviewer phản hồi ban đầu trong 24 giờ làm việc (quy ước đề xuất); ghi rõ lỗi, tiêu chí và verdict. Không tự duyệt thay cho reviewer.
- Tài liệu qua PR vào docs; code qua PR vào nhánh code đích. Gắn link PR/file/evidence vào card. Không tạo Word bắt buộc cho mọi thay đổi code.
- Không hạ chuẩn chất lượng để kịp hạn. Khi scope có nguy cơ trễ, Developers và PO thương lượng phạm vi mà không gây nguy hại Sprint Goal.
- Cuối Sprint: công việc chưa Done không tính hoàn thành; ghi phần còn lại, lý do, evidence, đưa PBI về Product Backlog để PO sắp xếp lại. Chọn lại ở Planning nếu phù hợp, không tự động carry over.
- Retro: thống nhất 1–2 cải tiến có owner và tiêu chí thành công; kiểm tra ở Sprint sau.

## Hồ sơ Sprint
Copy mẫu trong 99-templates/sprint; tạo card Sprint Hub và các card sự kiện từ Templates. Dán link họp vào card sự kiện; link PR biên bản và file đã merge vào card. Không lưu link họp riêng tư trong repo công khai.
