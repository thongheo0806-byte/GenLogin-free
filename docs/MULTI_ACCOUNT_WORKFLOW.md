# Quản lý nhiều tài khoản và nhiều trang

Mỗi profile giữ một thư mục trình duyệt riêng. Dùng một profile cho một tài
khoản để lưu phiên đăng nhập qua các lần đóng và mở trình duyệt.

1. Trong tab Profiles, tạo hồ sơ bằng + New profile. Đặt tên dễ nhận biết, chọn Group
   theo dự án và dùng Tags để ghi trạng thái công việc. Chọn Chrome, Edge
   hoặc Chromium đã được cài trên máy.
2. Mở profile, đăng nhập tài khoản trong cửa sổ tương ứng và mở các tab cần
   dùng cho dự án. Các tab trong cùng profile chia sẻ phiên của profile đó.
3. Dùng Group và Search để chọn hồ sơ. Đóng rồi mở lại profile để kiểm tra
   phiên đã được lưu trước khi tạo thêm hồ sơ.
4. Chuẩn bị workflow và kiểm tra trên một profile trước. Recorder giữ thông
   tin tab và iframe cho thao tác đã ghi. Khi cấu trúc tab thay đổi, ghi lại
   thao tác để cập nhật đích.
5. Dùng Batch tasks để chạy workflow đã kiểm tra trên một nhóm. Có thể chọn
   tối đa 200 profile, với tối đa sáu phiên chạy đồng thời. Theo dõi kết quả
   và yêu cầu hủy từ tab này khi cần.
6. Đóng profile trước khi tạo bản sao lưu phiên bằng định dạng mã hóa .aglb.
   Kiểm tra khôi phục vào một profile mới trước khi chuyển sang máy khác.

Các bài browser integration hiện có kiểm tra tách cookie/localStorage,
lưu lại phiên, nhiều profile dùng chung driver, recorder nhiều tab/iframe,
thực thi batch và hủy workflow. Các bài kiểm tra cloud và backup kiểm tra
xung đột dữ liệu, mã hóa và khôi phục.

Việc nghiệm thu một dự án airdrop cụ thể cần thêm danh sách website, các
bước thao tác và kết quả mong đợi trên từng trang. Kết quả trên fixture nội
bộ xác nhận các luồng đã kiểm tra của ứng dụng. Hành vi của từng website cần
được kiểm tra riêng khi đưa vào workflow.
