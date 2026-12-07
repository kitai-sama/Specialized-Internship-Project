================================================================================
DOCCONVERT - HỆ THỐNG CHUYỂN ĐỔI ĐỊNH DẠNG TÀI LIỆU TRỰC TUYẾN
Đồ án Thực tập Chuyên ngành
================================================================================

1. GIỚI THIỆU HỆ THỐNG
DocConvert là ứng dụng web hỗ trợ chuyển đổi qua lại giữa các định dạng tài liệu
phổ biến ngay trên trình duyệt. Hệ thống cho phép khách vãng lai sử dụng ngay
các công cụ chuyển đổi mà không bắt buộc đăng nhập; đồng thời cung cấp tính năng
đăng ký, đăng nhập tài khoản để lưu trữ và quản lý lịch sử chuyển đổi trên CSDL
Microsoft SQL Server.

2. CÁC CHỨC NĂNG CHÍNH
- Chuyển đổi PDF sang Word (pdf-to-word):
  Chuyển tệp PDF có lớp văn bản sang định dạng Microsoft Word (.docx). Tự động
  từ chối PDF đặt mật khẩu, PDF vượt quá 100 trang hoặc PDF dạng ảnh quét (OCR).
- Chuyển đổi Word sang PDF (word-to-pdf):
  Chuyển tài liệu .docx sang .pdf thông qua LibreOffice chế độ dòng lệnh (headless).
- Chuyển đổi PDF sang JPG (pdf-to-jpg):
  Xuất các trang PDF sang ảnh JPEG chất lượng cao (150 DPI). Nếu PDF có 1 trang
  sẽ tải trực tiếp tệp .jpg; nếu từ 2 trang trở lên sẽ tự động đóng gói thành .zip.
- Chuyển đổi JPG/PNG sang PDF (jpg-to-pdf):
  Cho phép chọn hoặc kéo thả từ 1 đến 30 ảnh (JPG, JPEG, PNG; hỗ trợ nhận diện
  magic bytes cho cả ảnh WebP/AVIF đổi đuôi) và gộp theo thứ tự thành 1 tệp .pdf.
- Quản lý Tài khoản & Lịch sử chuyển đổi (SQL Server):
  Đăng ký, đăng nhập, đăng xuất (mã hóa mật khẩu bằng Werkzeug PBKDF2-SHA256)
  và tự động lưu 20 lượt chuyển đổi gần nhất của người dùng vào SQL Server.

3. CÔNG NGHỆ SỬ DỤNG & CẤU TRÚC THƯ MỤC
- Backend       : Python 3, Flask, PyMuPDF, pdf2docx, Pillow, pyodbc
- Frontend      : HTML5, CSS3 (Responsive Desktop/Tablet/Mobile), JavaScript ES6
- Cơ sở dữ liệu : Microsoft SQL Server (CSDL: docconvert_db)
- Công cụ ngoài : LibreOffice (phục vụ chức năng Word sang PDF)

Cấu trúc dự án:
DocConvert/
├── App.py                  # Máy chủ Flask, API chuyển đổi, xác thực & CSDL
├── requirements.txt        # Danh sách thư viện Python cần cài đặt
├── README.txt              # Tài liệu hướng dẫn cài đặt và vận hành
├── database/
│   └── schema.sql          # Script khởi tạo CSDL docconvert_db (SQL Server)
├── static/
│   ├── css/                # main.css, header.css, footer.css, mobile.css
│   └── js/
│       └── main.js         # Xử lý giao diện, kéo thả file, gọi API & lịch sử
├── templates/
│   └── index.html          # Giao diện trang chủ và hộp thoại tài khoản
└── tests/
    └── test_app.py         # Bộ kiểm thử tự động (11 test cases)

4. YÊU CẦU MÔI TRƯỜNG & HƯỚNG DẪN CÀI ĐẶT
Bước 1: Cài đặt Python 3.10+ và tạo môi trường ảo (.venv)
    cd "D:\Specialized Internship Project\DocConvert"
    python -m venv .venv
    .\.venv\Scripts\Activate.ps1

Bước 2: Cài đặt các thư viện Python cần thiết
    python -m pip install -r requirements.txt

Bước 3: Cài đặt LibreOffice (để dùng chức năng Word -> PDF)
    - Tải và cài đặt LibreOffice bản mặc định trên Windows.
    - Hệ thống tự động tìm tệp soffice.exe trong thư mục Program Files.

Bước 4: Khởi tạo Cơ sở dữ liệu SQL Server
    - Mở SQL Server Management Studio (SSMS), kết nối tới SQL Server cục bộ.
    - Mở tệp database/schema.sql và nhấn Execute (F5) để tạo CSDL docconvert_db
      cùng 2 bảng dbo.users và dbo.conversion_history.
    - Mặc định App.py kết nối tới SERVER="." (Windows Authentication). Có thể
      đổi qua biến môi trường DB_SERVER và DB_NAME nếu cần.

5. HƯỚNG DẪN KHỞI CHẠY VÀ KIỂM THỬ
- Chạy ứng dụng web:
    python App.py
  Sau đó mở trình duyệt tại địa chỉ: http://127.0.0.1:5000

- Chạy bộ kiểm thử tự động:
    python -m unittest tests/test_app.py -v

6. QUY TẮC KIỂM TRA DỮ LIỆU & BẢO MẬT
- Giới hạn dung lượng tối đa: 20 MB cho mỗi lượt tải lên.
- Giới hạn số trang PDF: tối đa 100 trang; số lượng ảnh gộp: tối đa 30 ảnh.
- Tệp tạm trong quá trình chuyển đổi được quản lý bằng TemporaryDirectory và
  tự động xóa ngay sau khi trả kết quả về cho người dùng.
- Truy vấn SQL sử dụng tham số hóa (Parameterized Queries) phòng chống SQL Injection;
  mật khẩu được băm một chiều trước khi lưu xuống cơ sở dữ liệu.
================================================================================
