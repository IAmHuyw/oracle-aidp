# Thiết kế UI/UX — Tái thiết kế phân hệ Knowledge Hub (KBM)

- **Tài liệu:** Design Specification (UI/UX Architecture & Visual Redesign)
- **Ngày:** 2026-12-23
- **Tệp đích triển khai:** `/Users/huy/Documents/Dev/aidp/vietabank_poc/web_app/review-c360/VietABank-C360-v4(1).html`
- **Phạm vi:** Phân hệ Knowledge Hub (tích hợp shell C360 + toàn bộ trải nghiệm KBM bên trong `vabHubSource`). Không thay đổi các phân hệ khác ngoài phần điều hướng trực tiếp thuộc `Knowledge Hub`.

---

## 1. Bối cảnh, Mục tiêu & Nguyên tắc thiết kế

### 1.1 Mục tiêu
Tái thiết kế toàn diện trải nghiệm UI/UX của phân hệ **Kho tri thức (KBM)** trong `VietABank-C360-v4(1).html` theo mô hình quản lý tệp và thư mục trực quan, chuẩn mực giao diện ngân hàng hiện đại (Calm Enterprise Banking UI), đồng thời giữ trọn 15 luồng tương tác và bổ sung/hoàn thiện đầy đủ Quản lý & Đối chiếu phiên bản (Document Versioning).

### 1.2 Các vấn đề UX cần giải quyết triệt để từ phiên bản hiện tại
1. **Xung đột điều hướng 2 lớp (Double Sidebar & Duplicate Tabs):** Sidebar ngoài C360 đang có 3 mục (`Knowledge Center`, `Data Ingestion`, `Knowledge Admin`), trong khi iframe KBM có thêm 1 sidebar 236px lặp lại toàn bộ 3 nhóm (`Kho tri thức`, `Công việc`, `Quản trị tri thức`). Hậu quả: chiếm ~476px chiều ngang, mục `Quản trị tri thức` bị khuất dưới đáy, và `Data Ingestion` + `Knowledge Admin` cùng trỏ trùng vào `#/kbadmin/processing`.
2. **Nhiễu thị giác & lặp chrome:** 3 vị trí hiển thị tên người dùng (`Nguyễn Minh Anh`), 2 thanh tìm kiếm xếp chồng, 2 cụm nút tạo/tải tài liệu cạnh tranh trên Trang chủ.
3. **Phân cấp thị giác & mật độ thông tin kém:** 8 thẻ không gian lưu trữ phẳng giống hệt nhau; bảng tài liệu xuống dòng quá nhiều (chỉ hiển thị ~3.5 dòng ở viewport 900px); màn hình Xử lý tài liệu bày 7 ô KPI rời rạc, 3 tầng filter/toolbar và checkbox mô phỏng lỗi kỹ thuật nằm lộ giữa giao diện nghiệp vụ.

### 1.3 Không làm (Non-goals & Anti-goals)
- Không sao chép nguyên giao diện Google Drive (không dùng thanh màu rực, không dùng bo tròn bóng đổ kiểu consumer).
- Không hiển thị ma trận phân quyền phức tạp, chính sách theo lĩnh vực/chủ đề, hay chi phí/tính tiền tài liệu trong KBM.
- Không hiển thị phần trăm tiến độ giả (fake percentage) cho các bước backend không cung cấp phần trăm — chỉ hiển thị tiến độ bước thực tế (`Bước X/12`) và tiến độ tải lên ở pha upload.
- Không thay đổi các phân hệ C360 khác (`Executive Dashboard`, `AI Performance`, `Customers`, `RM Portfolio`, `Leads`, `AI Assistant`, `Agent Hub`, `Tool Registry`, `AI Gateway`, `System Admin`).

---

## 2. Kiến trúc điều hướng & Các phương án đã cân nhắc

### 2.1 Các phương án đã đánh giá
| Phương án | Mô tả | Đánh đổi | Quyết định |
|---|---|---|---|
| **Phương án A: 1 điểm vào duy nhất ở C360 Sidebar + 1 Sidebar KBM gọn có thể thu gọn** | Gộp 3 mục cũ dưới nhóm `KNOWLEDGE HUB` ở sidebar ngoài thành **1 mục duy nhất `Kho tri thức`**. Bên trong KBM dùng 1 sidebar gọn (`220px`, có nút thu gọn về `0px` khi cần toàn màn hình) chứa đúng 3 nhóm menu theo spec: `Kho tri thức`, `Công việc`, `Quản trị tri thức`. | Sửa đúng 1 nhóm mục trong sidebar ngoài C360; giữ backward-compatible cho mọi hash/tab cũ (`kbhome`, `intake`, `kbadmin`, `kbm`, `kbwrite`, `kbreview`). | **ĐÃ CHỌN** (user xác nhận) |
| **Phương án B: Giữ 3 mục ở C360 Sidebar, tách phạm vi từng mục** | Giữ `Knowledge Center`, `Data Ingestion`, `Knowledge Admin` ở ngoài và cắt bớt menu tương ứng ở trong. | Chia cắt 3 nhóm menu liền mạch trong spec mục 2, bắt người dùng nhảy qua lại giữa sidebar ngoài và menu trong. | Loại |

### 2.2 Chi tiết tích hợp C360 Shell (ngoài iframe)
- Nhóm `KNOWLEDGE HUB` trong sidebar trái C360 chỉ còn **1 mục**: `{ key: "kbhome", label: "Kho tri thức", icon: jAe }`.
- Cập nhật `Ol.kbhome = "Kho tri thức"`.
- Giữ `jE = ["kbhome", "kbm", "kbwrite", "kbreview", "kbadmin", "intake"]` để mọi liên kết sâu hoặc state khôi phục cũ đều mở `VabHub` mượt mà và đánh dấu active đúng mục `Kho tri thức`.
- Sửa `VabHub` bridge: bỏ logic `go('intake')` / `go('kbadmin')` gây nhảy tab lặp; mọi route `#/kbhome/*` và `#/kbadmin/*` đều ở trong 1 phiên `VabHub` thống nhất, đồng bộ `location.hash` chuẩn xác.

### 2.3 Cấu trúc Menu Sidebar KBM (220px, thu gọn được)
Bỏ hoàn toàn thẻ User trùng ở đáy sidebar (vì C360 shell đã hiển thị ở 2 nơi). Thay bằng nút `+ Tạo mới / Tải lên` gọn ở đỉnh và 3 nhóm điều hướng chuẩn xác theo Mục 2 spec:

1. **Kho tri thức**
   - `Trang chủ` (`#/kbhome/home`)
   - `Kho của tôi` (`#/kbhome/my-drive`) — có mũi tên mở rộng cây thư mục con
   - `Kho dùng chung` (`#/kbhome/shared-bank`) — có mũi tên mở rộng cây thư mục con
   - `Kho theo khối` — **mặc định thu gọn** khi vào lần đầu (hiển thị số lượng khối được cấp quyền, bấm để mở rộng 6 khối + cây thư mục từng khối), nhờ đó **cả 3 nhóm menu đều thấy ngay trong màn hình 900px không bị khuất dưới đáy**
   - `Được chia sẻ với tôi` (`#/kbhome/shared-with-me`)
   - `Yêu thích` (`#/kbhome/starred`)
   - `Gần đây` (`#/kbhome/recent`)
   - `Thùng rác` (`#/kbhome/trash`)
2. **Công việc**
   - `Hàng đợi tài liệu` (`#/kbhome/queue`) — chỉ hiện badge khi có tác vụ đang chạy hoặc có lỗi
   - `Tài liệu đã gửi duyệt` (`#/kbhome/submissions`) — badge số hồ sơ đang chờ/cần sửa
   - `Kiểm duyệt` (`#/kbhome/reviews`) — **chỉ hiển thị với người có thẩm quyền kiểm duyệt**, badge số hồ sơ chờ duyệt
3. **Quản trị tri thức** *(chỉ hiển thị với Admin hệ thống hoặc Quản lý kho)*
   - `Quản lý kho và thành viên` (`#/kbadmin/spaces`)
   - `Xử lý tài liệu` (`#/kbadmin/processing`)
   - `Nguồn kết nối` (`#/kbadmin/connectors`)
   - `Nhật ký hoạt động` (`#/kbadmin/audit`)
- **Chân sidebar gọn (1 dòng ~32px):** chỉ giữ link nhỏ `Khôi phục dữ liệu mẫu` + chỉ báo `Demo cục bộ` ở màu chữ phụ (`11.5px`).

---

## 3. Hệ thống thiết kế thị giác (Calm Enterprise Banking UI)

Áp dụng quy chuẩn màn hình ứng dụng chuyên sâu (Calm Flat Architecture):
- **Màu sắc:**
  - Nền canvas: `#f8fafc` (light) / `#0f172a` (dark); Bề mặt card/bảng: `#ffffff` (light) / `#162033` (dark); Nền sidebar KBM: `#fbfcfe` (light) / `#111b2d` (dark).
  - Một màu thương hiệu duy nhất: VietABank Navy `#1e4485` (hover `#16366d`, soft `#eef3fb`) dùng cho nút hành động chính, active indicator, và liên kết trọng tâm.
  - Màu ngữ nghĩa chỉ xuất hiện trên trạng thái dữ liệu (chấm tròn 6px + nhãn): Sẵn sàng (`#047857`), Đang xử lý (`#1d4ed8`), Chờ duyệt/Cảnh báo (`#b45309`), Lỗi/Từ chối (`#b91c1c`).
- **Bề mặt & đường viền:** Phẳng hoàn toàn (`box-shadow: none` cho card/bảng ở trạng thái nghỉ), phân tách bằng `1px solid #e2e8f0` (dark `#25344d`). Bóng đổ chỉ dùng cho thành phần nổi thật sự (dropdown menu, modal, drawer, panel tải lên góc dưới).
- **Chữ & số liệu:** Font `Be Vietnam Pro`, cỡ chữ chuẩn `13px–13.5px`, `font-variant-numeric: tabular-nums` cho mọi ngày giờ, số lượng tài liệu, dung lượng, bước xử lý và thống kê. Số liệu cột bảng căn thẳng hàng.
- **Nhịp không gian & lề:** Một gutter thống nhất (`16px` trong nội dung, `20px–24px` lề ngoài canvas). Không để khoảng trống vô nghĩa trong card hay hàng bảng bị lệch đáy.

---

## 4. Thiết kế chi tiết từng màn hình & thành phần tương tác

### 4.1 Thanh điều khiển ngữ cảnh (Contextual Topbar — 48px) & Tìm kiếm không chồng lấn
- **Giữ nguyên thanh Topbar ngoài của C360** (bao gồm `Tìm nhanh… ⌘K` cho tìm kiếm toàn hệ thống C360 để không ảnh hưởng các phân hệ khác).
- **KBM Contextual Topbar (48px):**
  - *Trái:* Nút thu gọn/mở rộng sidebar KBM (icon sidebar toggle) + Breadcrumb đường dẫn thư mục (click nhảy thẳng về bất kỳ cấp cha nào; item cuối đóng vai trò tiêu đề màn hình).
  - *Phải:* Chuyển đổi chế độ `Danh sách` / `Lưới` (chỉ trong Explorer) + nút `Hỏi AI` (nền trắng viền rõ, icon tia sáng navy — luôn sẵn sàng 1 chạm với phạm vi tự động khớp ngữ cảnh đang đứng).
- **Vị trí ô tìm kiếm tài liệu KBM (Quyết định UI/UX):** Không đặt ô tìm kiếm ở góc phải trên cùng ngay dưới `Tìm nhanh… ⌘K` của C360 (tránh cảm giác 2 thanh tìm kiếm xếp chồng). Thay vào đó, đặt ô `Tìm tệp, thư mục, nội dung trong kho...` **bên trái của thanh công cụ nội dung (Toolbar / Filter Row)** trên Trang chủ và các màn hình Explorer — tách bạch hoàn toàn tìm kiếm toàn C360 (trên cùng) với lọc/tìm tài liệu trong KBM (gắn liền danh sách tài liệu).

### 4.2 Trang chủ (`#/kbhome/home`)
- **Câu hỏi chính màn hình trả lời:** *"Tôi có việc nào cần xử lý gấp không, và vào nhanh kho/tài liệu gần đây ở đâu?"*
- **Bố cục 3 khối rõ phân cấp (không lặp nút upload thừa):**
  1. **Thanh cảnh báo hành động (Attention Strip)** *(chỉ xuất hiện khi có hồ sơ chờ duyệt hoặc tác vụ lỗi)*: 1 dải gọn có vạch trái 3px màu cảnh báo/lỗi, tóm tắt đúng số lượng và nút mở thẳng `Kiểm duyệt` / `Hàng đợi`.
  2. **Khu vực Không gian lưu trữ (Phân cấp 2 tầng thay cho lưới 8 ô phẳng):**
     - *Tầng 1 (2 cột cân đối):* **Kho của tôi** (icon cá nhân, mô tả ngắn, số tài liệu) và **Kho dùng chung** (icon ngân hàng, mô tả ngắn, số tài liệu).
     - *Tầng 2 (Kho theo khối):* Lưới danh mục 3 cột siêu gọn (chiều cao 1 dòng ~48px mỗi khối), gồm mã khối dạng nhãn vuông nhỏ (`KHCN`, `KHDN`, `CNTT`, `QTRR`, `VH`, `NS`), tên khối không xuống dòng và số tài liệu căn phải.
  3. **Tài liệu truy cập gần đây:** Hiển thị ngay bảng 6 cột tiêu chuẩn trong màn hình đầu tiên (6–8 dòng gọn) với liên kết `Xem tất cả →`.

### 4.3 Màn hình Duyệt tài liệu (Explorer: Kho của tôi / Dùng chung / Kho khối / Chia sẻ / Yêu thích / Gần đây / Thùng rác)
- **Thanh công cụ 1 dòng:** Bộ lọc bên trái (`Nguồn`, `Định dạng`, `Trạng thái AI`, nút `Xóa lọc` chỉ hiện khi đang lọc); nút `+ Thư mục mới` và `Tải lên` bên phải (chỉ hiện trong kho có quyền ghi).
- **Thanh chọn hàng loạt (Bulk Bar):** Xuất hiện êm khi tick chọn ≥1 tài liệu, cho phép `Hỏi AI trên N tài liệu` và `Bỏ chọn`.
- **Khu vực kéo thả (Dropzone):** Kéo tệp hoặc thư mục từ máy tính trực tiếp vào vùng nội dung sẽ phủ lớp hướng dẫn thả rõ ràng (tự nhận đường dẫn thư mục con nếu kéo thư mục).
- **Lưới Thư mục con:** Thẻ ngang gọn (4 cột trên desktop), hiển thị icon thư mục, tên 1 dòng, số tài liệu + chỉ báo `Đã chia sẻ` nếu có, nút `⋯` thao tác.
- **Bảng Tài liệu (Đúng 6 cột chính theo Mục 4, tối ưu chiều cao ~48px/dòng):**
  | Cột | Nội dung & thiết kế mật độ |
  |---|---|
  | `Tên tài liệu` (~42%) | Icon định dạng (`PDF`, `DOCX`, `XLSX`, `MD`) + Tên tài liệu 1 dòng (ellipsis + tooltip đầy đủ) + icon sao yêu thích nằm **cùng dòng**; dòng phụ mảnh phía dưới gồm `vN` (và tên kho nếu ở view tổng hợp), chỉ gắn badge trạng thái xuất bản khi khác `Đã phê duyệt` (hoặc `Có v2 chờ duyệt`). |
  | `Chủ sở hữu` (~16%) | Avatar chữ viết tắt 22px (màu nhạt ổn định theo người) + họ tên. |
  | `Nguồn` (~10%) | Chữ gọn (`Upload`, `Tự soạn`, `Connector`). |
  | `Cập nhật lần cuối` (~14%) | Thời gian định dạng `dd/MM/yyyy HH:mm` (tabular-nums, chữ xám phụ). |
  | `Trạng thái AI` (~11%) | Pill mảnh có chấm màu (`Sẵn sàng`, `Đang xử lý`, `Đang chờ`, `Thất bại`, `Đã hủy`). |
  | `Thao tác` (~7%) | Nút icon `Hỏi AI`, `Xem thông tin`, và menu `⋯` đầy đủ 12 thao tác theo Mục 4 (ẩn/vô hiệu hóa chính xác thao tác không đủ quyền). |

### 4.4 Tải lên, Hàng đợi tài liệu (`#/kbhome/queue`) & Quản trị xử lý tài liệu (`#/kbadmin/processing`)
- **Dải thống kê vận hành (Unified Metric Strip — chỉ ở màn hình Quản trị Xử lý tài liệu):**
  - **1 thanh khung duy nhất** chia cột bằng vạch mảnh `1px`: `Tổng tài liệu` | `Đang chờ` | `Đang xử lý` | `Thành công` | `Lỗi` (chữ đỏ khi >0) | `Chờ duyệt` (chữ cam khi >0) | `Token sử dụng`. Không tạo 7 ô tách rời; không hiển thị chi phí tiền tệ.
- **Kiểm soát mô phỏng lỗi (Demo Utility):** Đưa tùy chọn *"Mô phỏng lỗi tạm thời lần tải tiếp theo"* thành một nút gạt nhỏ ở góc phải thanh công cụ (thu gọn lịch sự thay vì khung banner lớn giữa giao diện ngân hàng).
- **Hợp nhất thanh điều hướng hàng đợi thành 2 hàng gọn:**
  - *Hàng 1:* Underline tabs (`Tất cả`, `Đang chờ`, `Đang xử lý`, `Hoàn thành`, `Thất bại`) bên trái + Segmented switch (`Theo tác vụ` / `Theo batch`) & nút `Thử lại hàng loạt` bên phải.
  - *Hàng 2:* Các dropdown lọc (`Nguồn`, `Kho đích`, `Thời gian`) + nút `+ Tải thêm tài liệu`.
- **Bảng Hàng đợi (Đúng 7 cột theo Mục 6.3):** `Tên tài liệu` | `Kho đích` | `Nguồn` | `Bước xử lý` (hiển thị trạng thái + tên bước thực tế, ví dụ `Bước 6/12 · OCR nhận diện chữ`, kèm dòng lý do lỗi rõ ràng nếu thất bại) | `Tiến độ` (thanh tiến độ 6px theo tỷ lệ bước thực `X/12`, không vẽ phần trăm giả) | `Thời gian` | `Thao tác` (`Chi tiết`, `Thử lại`, `Hủy`).
- **Panel tải lên nhanh góc dưới phải:** Cố định góc dưới phải, tối đa 380px rộng, có nút thu gọn/mở rộng, hiển thị tóm tắt `Đang xử lý X/Y tài liệu`, trạng thái từng tệp (tải lên % ở bước upload, tên bước xử lý ở bước pipeline, lỗi + nút `Thử lại` ngay trên dòng), và link `Xem Hàng đợi đầy đủ →`.

### 4.5 Kiểm duyệt tài liệu (`#/kbhome/reviews`) & Đối chiếu phiên bản song song (Side-by-Side Comparison)
- **Bố cục Master-Detail (320px trái | 1fr phải):**
  - *Cột trái:* Tabs (`Chờ kiểm duyệt` / `Tất cả hồ sơ`), ô tick chọn hàng loạt (tự khóa hồ sơ chưa xong AI hoặc do chính mình gửi), mỗi dòng hiển thị rõ tên tài liệu, kho đích, người gửi, loại (`Tài liệu mới` / `Cập nhật vN`) và trạng thái AI.
  - *Cột phải (Hồ sơ kiểm duyệt):*
    - Header gọn: Tên tài liệu, kho & thư mục đích, nguồn, người gửi, thời gian, trạng thái xử lý AI + nhãn nhắc cách ly RAG.
    - Ghi chú của người gửi & cảnh báo rõ nếu người dùng đang xem hồ sơ do chính mình gửi (vô hiệu hóa nút duyệt).
    - **Với hồ sơ cập nhật phiên bản (v2 so với v1 đang hiệu lực):** Hiển thị **màn hình đối chiếu song song ngay trong khung kiểm duyệt** gồm:
      - Khối **Tóm tắt thay đổi bởi AI** đóng khung phân biệt rõ nhãn `Tóm tắt AI · Tham khảo (không thay thế nội dung gốc)` liệt kê các điểm thay đổi trọng yếu.
      - Thanh lọc thay đổi (`Tất cả`, `Chỉ thay đổi`, `Thêm`, `Xóa`, `Sửa`) + thống kê `+N thêm · -M xóa · ~K sửa`.
      - Hai khung nội dung song song có số dòng và tô màu chuẩn (`Thêm` xanh lá nhạt, `Xóa` đỏ nhạt, `Sửa` vàng nhạt, `Giữ nguyên` nền trắng).
    - Thanh quyết định cố định phía dưới: `Duyệt và xuất bản` (chỉ bật khi AI `Sẵn sàng` và không phải người gửi), `Yêu cầu chỉnh sửa`, `Từ chối kèm lý do`.

### 4.6 Drawer Thông tin tài liệu, Đọc toàn màn hình, Xung đột tên tệp & Hỏi AI
- **Mô hình mở rộng ngữ cảnh (Contextual Escalation — Quyết định UI/UX):**
  - **Drawer Chi tiết tài liệu (`500px`, trượt từ phải):** Mở khi bấm `Chi tiết`, `Xem thông tin`, hoặc `Xem lịch sử phiên bản`, gồm 4 tab gọn: `Xem nhanh` | `Thông tin & Quyền` | `Phiên bản (n)` | `Pipeline AI` (hiển thị đủ 12 bước xử lý kèm nút `Thử lại` / `Hủy` khi đang có tác vụ). Trên tab `Xem nhanh` có nút `Mở toàn màn hình` để đọc thoải mái.
  - **Modal Đọc tài liệu (`820px`):** Mở trực tiếp khi bấm vào tên tài liệu hoặc bấm trích dẫn trong `Hỏi AI`, giúp đọc văn bản ngân hàng dài dễ chịu không bị bó hẹp trong cột 500px; có nút chuyển nhanh sang lịch sử phiên bản hoặc `Hỏi AI` ngay trên header modal.
  - **Modal Đối chiếu 2 phiên bản (`960px`):** Mở khi bấm `So sánh` trên bất kỳ 2 phiên bản nào trong tab `Phiên bản`, dùng chung component Side-by-Side Comparison với màn hình Kiểm duyệt (gồm bộ lọc diff + khối Tóm tắt AI tách biệt nội dung gốc).
  - **Chi tiết tác vụ từ Hàng đợi (`Chi tiết` ở Queue/Processing):** Mở thẳng vào tab `Pipeline AI` của Drawer (hoặc Modal Pipeline chi tiết nếu là tác vụ chưa có tài liệu đích hoàn chỉnh) với đầy đủ thông tin batch, số lần retry, bước lỗi, nút `Thử lại từ bước lỗi` và `Hủy tác vụ`.
- **Tab Phiên bản & Khôi phục:** Hiển thị dòng thời gian các phiên bản (`v1`, `v2`, ...) với người cập nhật, thời gian, ngày hiệu lực, lý do thay đổi, trạng thái (`Đang hiệu lực · RAG`, `Chờ duyệt`, `Từ chối`, `Lịch sử`). Hỗ trợ chọn 2 phiên bản bất kỳ để so sánh, `Tải lên phiên bản mới`, `Tải xuống`, và `Khôi phục` (tạo phiên bản mới từ nội dung cũ, không ghi đè lịch sử).
- **Kéo thả tải lên nhanh & Xung đột trùng tên (Quyết định UI/UX):**
  - Khi **kéo thả tệp/thư mục** trực tiếp vào Explorer (trong kho có quyền ghi): nếu **không trùng tên**, hệ thống đẩy thẳng vào hàng đợi tại thư mục hiện tại ngay lập tức (0 bước trung gian) và bật Panel tải lên nhanh góc dưới phải.
  - Nếu **phát hiện trùng tên** (khi kéo thả, chọn tệp từ nút Tải lên, hoặc lưu `Tự soạn tài liệu` trùng tên trong cùng thư mục): mở **Hộp thoại xác nhận xử lý trùng tên** rõ ràng (không tự động ghi đè/tự chọn ngầm), cho phép chọn rõ **"Cập nhật phiên bản mới (vN+1)"** (có trường lý do thay đổi & ngày hiệu lực) hoặc **"Tạo tài liệu mới (giữ cả hai)"** cho từng tệp hoặc áp dụng tất cả.
- **Drawer Hỏi AI (`460px`):**
  - Bộ chọn phạm vi trực quan (7 phạm vi theo Mục 11: Tài liệu hiện tại, N tài liệu đã chọn, Thư mục hiện tại, Kho của tôi, Kho khối, Kho dùng chung, Tất cả tài liệu được phép).
  - Chỉ báo minh bạch kiểm tra quyền **trước khi đưa vào ngữ cảnh model**: hiển thị số tài liệu hợp lệ trong phạm vi và số tài liệu bị loại trừ (chưa duyệt / đang xử lý / đã xóa / không đủ quyền).
  - Câu trả lời kèm trích dẫn (`[1] Tên tài liệu · v1 · Đoạn X`) bấm vào mở thẳng tài liệu gốc nếu còn quyền truy cập.

### 4.7 Các màn hình Quản trị còn lại (`Quản lý kho & thành viên`, `Nguồn kết nối`, `Nhật ký hoạt động`)
- **Quản lý kho và thành viên (`#/kbadmin/spaces`):** Bố cục Master-Detail (danh sách kho trái | bảng phân công thành viên phải), giữ đúng 3 vai trò (`Thành viên`, `Người kiểm duyệt`, `Quản lý kho`), form thêm nhân viên/nhóm 1 dòng gọn.
- **Nguồn kết nối (`#/kbadmin/connectors`):** Danh sách Connector (SharePoint, File Server, Core Banking Wiki, ...) với kho/thư mục đích, nút `Đồng bộ ngay` (đẩy tài liệu vào hàng đợi thực sự), nút `+ Thêm nguồn kết nối`, và lịch sử đồng bộ.
- **Nhật ký hoạt động (`#/kbadmin/audit`):** Bộ lọc theo hành động/từ khóa và bảng nhật ký chuẩn mật độ gọn (Thời gian, Người thực hiện, Hành động, Đối tượng, Chi tiết), đồng thời phát sự kiện audit về C360 shell qua `emitAudit`.

---

## 5. Các phần giao cho bước triển khai (Left to Builder)
- Cấu trúc CSS chi tiết (`--kbm-*` tokens, responsive breakpoints, dark mode `.c360-dark` overrides) và việc tái tổ chức template HTML/CSS trong `vabHubSource` sao cho mã nguồn sạch, giữ nguyên toàn bộ các hàm lõi `createEngine` đã kiểm chứng và bổ sung/sửa bất kỳ điểm tương tác nào còn thiếu.
- Đảm bảo kiểm thử trực tiếp trên trình duyệt thật (Playwright / Browser verification) cho cả chế độ Sáng và Tối, nhiều vai trò tài khoản khác nhau (Admin Hội sở, Quản lý CN, RM), và kiểm tra không làm hỏng bất kỳ tab nào khác của C360.
