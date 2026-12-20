# Giao diện web

```bash
pip install -r requirements-ui.txt        # Streamlit 1.65 trở lên, Python 3.10 trở lên
streamlit run streamlit_app.py            # chạy tại thư mục gốc của repo
```

Giao diện chỉ hiển thị. Mọi kết luận đi qua [lớp dịch vụ](services.md), nên phần lõi vẫn chạy được khi không cài Streamlit.

## Luồng sử dụng

1. **Về bạn**: tuổi, giới tính, mức vận động, cân nặng và chiều cao (không bắt buộc). Bên phải hiện nhu cầu năng lượng theo từng mức vận động.
2. **Dị ứng**: kiểu ăn, dị ứng, món cần tránh. Bên phải là bàn ăn gồm mọi món trong CSTT; món bị luật loại sẽ mờ đi ngay khi trả lời.
3. **Mục tiêu**: mục tiêu, món thích và không thích. Bên phải là ba món đứng đầu.
4. **Kết quả**: ba thực đơn, mỗi bữa một khối màu có bề ngang theo phần năng lượng của bữa đó; trang *Tất cả món* có cả món bị loại kèm lý do.

Dưới ba bữa ăn có ba phần, không lặp nhau: **Thực đơn này cho bạn gì** nói thực phẩm nào cho chất nào, và là nơi hiện [lời AI](llm_explanations.md) nếu bật; **Cân đối chất** hiện số gam và tỷ lệ; **Vì sao hệ thống chọn** hiện mức đạt mục tiêu và các luật xếp hạng khác.

Trang kết quả luôn ghi thực đơn **tính theo số đo của bạn** hay **theo người mẫu của Bộ Y tế**; trường hợp sau có nút quay lại nhập số đo.

Công tắc **Xem suy luận** hiện mã luật, cách tính nhu cầu năng lượng, bảng so ba thực đơn theo từng luật, và đường lan truyền khi mở một món.

"Mình chưa chắc" ở câu dị ứng được gửi thành `null`, khác với "Không dị ứng" là `[]`. Khi đó R05 không cho kết luận món nào là phù hợp, và trang kết quả [hỏi lại đúng điều còn thiếu](backward_chaining.md), mỗi lần một câu. Người vẫn chưa chắc thì vào *Tất cả món*: nhóm *Chờ khai dị ứng* ghi sẵn mỗi món có những chất nào.

## Hình món ăn

Dataset không có ảnh, nên `plate.py` vẽ đĩa từ chính nguyên liệu và số gam. Hình dạng và màu chọn theo từ khóa trong tên (`BY_NAME`); không khớp thì dùng hình của nhóm (`BY_GROUP`). Món mới tự có hình, không phải sửa mã. Thấy nguyên liệu nào chưa giống thì thêm một dòng vào `BY_NAME`. Canh và cháo vẽ thành tô có nước; món nhiều nguyên liệu chỉ vẽ 6 thứ nhiều nhất.

Cửa sổ chi tiết ghi nguyên liệu cho **một phần ăn**, đường dẫn tới công thức gốc và những lượng hệ thống tự ước lượng.

## Các tệp

| Tệp | Việc |
|---|---|
| `streamlit_app.py` | Điểm vào, chọn màn hình |
| `src/ui/wizard.py` | Ba bước hỏi và bảng bên phải |
| `src/ui/results.py` | Trang kết quả, danh sách món, cửa sổ chi tiết |
| `src/ui/ask.py` | Câu hỏi lại trên trang kết quả |
| `src/ui/state.py` | Câu trả lời và cách đổi thành hồ sơ |
| `src/ui/blocks.py`, `src/wording.py` | Khối HTML và cách viết số, tên |
| `src/ui/plate.py` | Vẽ đĩa ăn |
| `src/ui/theme.css` | Màu, chữ, khoảng cách; biến màu nằm ở đầu tệp |
| `.streamlit/config.toml`, `static/fonts` | Chủ đề và phông chữ (Bricolage Grotesque, Be Vietnam Pro, giấy phép OFL); không cần mạng |

Sửa tệp trong `src/ui/` xong cần tắt và chạy lại Streamlit, riêng `theme.css` chỉ cần tải lại trang.
