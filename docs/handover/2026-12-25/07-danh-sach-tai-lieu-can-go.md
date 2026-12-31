# Danh sách tài liệu đề nghị gỡ khỏi kho tri thức

Ngày lập: 25/12/2026. Người duyệt: chủ dự án.
**Trạng thái: chủ dự án đã quyết ngày 25/12/2026.**

| Nhóm | Quyết định | Kết quả |
|---|---|---|
| 3. File không liên quan (4) | Xóa | **Đã xóa hẳn** khỏi database và kho file. Bản gốc còn trên máy chủ dự án, trùng mã băm |
| 1. LPBank (8) và 2. PGBank (10) | Giữ lại để test | Không thay đổi |

Phần dưới là đề nghị ban đầu, giữ lại để tra cứu.

## Đề nghị ban đầu

Ẩn 22 tài liệu dưới đây để chatbot không dùng nữa. Ẩn thì khôi phục lại được, file gốc vẫn còn trong kho.
Cả 22 đang mang nhãn OFFICIAL và ghi nguồn là VietABank, trong khi nội dung không phải của VietABank.

### 1. Tài liệu nội bộ của LPBank (8)

| Số | Tên trong kho | Dấu hiệu |
|---|---|---|
| 22 | Quy định quản lý truy cập từ xa v1 | Có trang chữ ký số của lãnh đạo LPBank |
| 23 | Quy chế an toàn, bảo mật hệ thống thông tin v1 | Ghi LPBank, số 2216/2025/QC-HĐQT |
| 24 | Quy trình sao lưu và phục hồi dữ liệu v1 | Ghi "Lưu hành nội bộ" và "Cấm sao chép, copy, in ấn dưới bất cứ hình thức nào" |
| 25 | Quy chế tiền gửi có kỳ hạn và tiền gửi tiết kiệm dành cho KHCN 01 | Có trang chữ ký số của Chủ tịch HĐQT |
| 26 | quy trinh phe duyet truoc the tin dung khong tai san bao dam theo lo cho kh… | Có trang chữ ký số của lãnh đạo LPBank |
| 27 | Sản phẩm bảo lãnh dành cho KHDN | Nội dung nhắc LPBank xuyên suốt |
| 28 | Quy dinh ve viec mo dong quan ly va su dung tai khoan thanh toan danh cho K… | Nội dung nhắc LPBank xuyên suốt |
| 29 | Quy dinh phoi hop thu ngan sach nha nuoc va thanh toan song phuong dien tu… | Nội dung nhắc LPBank xuyên suốt |

Chatbot đã từng trích nội dung từ nhóm này, nên một phần nội dung đã được gửi tới Gemini. Riêng tài liệu 25 xuất hiện trong 43 lượt tìm kiếm.

### 2. Tài liệu của PGBank (10)

| Số | Tên trong kho |
|---|---|
| 12 | Huong dan dang ky va su dung Smart OTP (không ghi tên ngân hàng, nhưng nạp cùng đợt nên nhiều khả năng của PGBank) |
| 13 | Dieu kien dieu khoan phat hanh va su dung the 2022 |
| 14 | Dieu kien dieu khoan the PGBank 2024 phan 1 |
| 15 | Dieu kien dieu khoan Ngan hang dien tu KHTC 2025 11 |
| 16 | Goi tai khoan PG DIAMOND |
| 17 | Mo tai khoan truc tuyen eKYC PG APP |
| 18 | Dich vu thanh toan hoa don tu dong |
| 19 | Bieu lai suat co so KHCN 2026 03 18 |
| 20 | Bieu lai suat co so KHDN 2026 03 18 |
| 21 | Bieu lai suat co so KHCN 2026 05 15 |

### 3. File tải lên không liên quan (4)

| Số | Tên trong kho |
|---|---|
| 81 | CV HoCongHuy (dữ liệu cá nhân) |
| 82 | Final Nhom3 |
| 95 | SVTech VNA GiaiPhapKyThuat AI Agent Hub |
| 96 | MMT Nhom7 |

## Nếu sau này ẩn cả nhóm LPBank và PGBank, chatbot còn dùng được

- 6 tài liệu mẫu đã duyệt trong Knowledge Hub: Biểu phí dịch vụ ngân hàng 2026, Chính sách bảo lãnh doanh nghiệp SME 2026, Kiến trúc AI Gateway & Event Bus nội bộ, Quy chế bảo mật thông tin nội bộ, Quy trình thẩm định tín dụng KHCN 2026, Sổ tay hội nhập nhân viên mới. Mỗi tài liệu chỉ có 1 đến 2 đoạn ngắn.
- PDF quy định mẫu chứa Điều 11, sau khi phiên AI sửa xong phần tìm kiếm.

Câu hỏi về lãi suất, eKYC, tiền gửi, bảo lãnh chi tiết hoặc an toàn thông tin sẽ có ít hoặc không có căn cứ. Cần tài liệu thật của VietABank để thay thế.

Kịch bản demo hiện tại không bị ảnh hưởng. Câu hỏi chatbot duy nhất trong đó là về CIF 200001, dùng dữ liệu khách hàng và Điều 11.

## Việc để sau, cần duyệt riêng

- **Xóa hẳn 8 tài liệu LPBank và CV**, vì ẩn thì file vẫn nằm trong kho. Xóa hẳn không khôi phục được, nên cần chắc chắn bạn còn bản gốc hoặc không cần giữ.
- **Dọn 3 bản sao thừa** (109, 110, 111) còn sót lại từ các file đã xóa trong Knowledge Hub. Chatbot không đọc được chúng.
- **Bộ câu hỏi eval** có 20 trong 25 ca dựa trên các tài liệu này, phiên AI sẽ thay bằng câu hỏi trên tài liệu còn lại.

## Cách thực hiện khi được duyệt

Phiên chính đổi trạng thái từng tài liệu sang `ARCHIVED` qua API của kho, rồi tìm thử để xác nhận chatbot không còn thấy. Muốn khôi phục thì đổi lại `ACTIVE`.
