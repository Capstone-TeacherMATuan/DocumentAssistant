# Git workflow

## Khởi tạo docs độc lập (một lần)
Tạo repository DocumentAssistant trên GitHub và clone về. Nếu chưa có commit nào, tạo commit ban đầu trên main trước. Kiểm tra `git status` sạch; không chạy lệnh xóa trên thư mục có dữ liệu chưa lưu. Dùng một clone mới riêng để tránh ảnh hưởng code.

```bash
git switch --orphan docs
# Kiểm tra git status và nội dung thư mục; không copy source code vào docs.
# Giải nén gói DocumentAssistant-docs rồi copy NỘI DUNG bên trong vào clone.
git add .
git commit -m "docs: initialize project documentation"
git push -u origin docs
```
Nếu nhánh docs đã tồn tại, không chạy orphan hay force-push; checkout nhánh đó và thêm file phù hợp. Giữ main làm default branch.

## Thành viên làm tài liệu
```bash
git fetch origin
git switch docs
git pull --ff-only origin docs
git switch -c doc-task/R-001-market-research
# chỉnh file, git add file cụ thể
git commit -m "docs(R-001): add market research"
git push -u origin doc-task/R-001-market-research
```
Tạo PR với base `docs`, compare là branch task. Gắn link Trello vào PR và link PR vào card. Reviewer comment, owner sửa, reviewer approve, merge vào docs. Gắn link file đã merge và nếu cần permalink theo commit. Không merge docs vào main hoặc ngược lại. Không push thẳng docs sau bootstrap; thiết lập protection nếu gói GitHub hỗ trợ.

Code dùng branch `feat/<task-id>-<slug>` từ nhánh code đích; PR vào nhánh code, không phải docs. Không lưu secret hay dữ liệu nhạy cảm. Word/PDF là binary khó diff; ưu tiên Markdown cho phần cần review.
