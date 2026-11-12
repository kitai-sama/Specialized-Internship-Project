DOCCONVERT — HỆ THỐNG CHUYỂN ĐỔI ĐỊNH DẠNG TÀI LIỆU
Đồ án thực tập chuyên ngành
Cập nhật ngày 12/11/2026

1. GIỚI THIỆU VÀ PHẠM VI HIỆN TẠI

DocConvert là website chuyển đổi định dạng tài liệu. Người dùng chọn hoặc
kéo thả một tệp trên trình duyệt, gửi yêu cầu chuyển đổi và tải kết quả về
máy.

Công cụ                | Đầu vào -> đầu ra              | Trạng thái trong ZIP
-----------------------|--------------------------------|----------------------
PDF sang Word          | PDF có chữ -> DOCX             | Đã kết nối backend
Word sang PDF          | DOC/DOCX theo thẻ -> PDF       | Có thẻ giao diện
PDF sang JPG           | PDF -> JPG                     | Có thẻ giao diện
JPG/PNG sang PDF       | JPG/JPEG/PNG -> PDF            | Có thẻ giao diện

Word sang PDF đã được phát triển và bàn giao trong một gói riêng để duyệt.
chỉ nút chuyển PDF sang Word thực hiện chuyển đổi.

2. CẤU TRÚC DỰ ÁN

Specialized Internship Project/
  README.txt                       Tài liệu ở thư mục ngoài của dự án
  DocConvert/
    App.py                         Điểm khởi chạy Flask, định tuyến và xử lý PDF
    .venv/                         Môi trường Python đóng kèm từ máy tạo ZIP
    templates/
      index.html                   Trang chính, dùng mẫu Jinja của Flask
    static/
      css/
        header.css                 Logo, điều hướng và phần đầu trang
        main.css                   Bố cục, vùng tải tệp và các thẻ công cụ
        footer.css                 Phần chân trang
        mobile.css                 Bố cục responsive và menu ba gạch
      js/
        main.js                    Chọn tệp, kéo thả, gọi API và tải DOCX
      images/                      Thư mục ảnh, hiện trống trong ZIP

HTML, CSS và JavaScript thuần xử lý giao diện. Flask hiển thị trang và
nhận yêu cầu HTTP. PyMuPDF kiểm tra số trang, trạng thái mật khẩu và lớp
văn bản của PDF. pdf2docx phân tích tài liệu và tạo DOCX. Werkzeug hỗ trợ
Flask và chuẩn hóa tên tệp tải xuống qua API. Giao diện có tham chiếu đến
Font Awesome qua Internet.

3. CÀI ĐẶT VÀ CHẠY TRÊN WINDOWS

Bước 1. Trong VS Code chọn File > Open Folder rồi
mở thư mục DocConvert nằm bên trong Specialized Internship Project.
Mở Terminal > New Terminal và dùng PowerShell. Chạy:

    Get-Location
    Test-Path .\App.py
    py -0p
    py -3.13 --version

Test-Path phải hiện True. Bản đóng gói dùng Python 3.13.16. Nếu máy chưa
có Python 3.13, cài Python 3.13 bản 64-bit cùng trình khởi chạy Python
cho Windows rồi mở lại Terminal. Nếu máy dùng lệnh python và
python --version hiện 3.13.x, có thể dùng python thay cho py -3.13.

Bước 2. Tạo môi trường ảo mới. Thư mục .venv đi kèm chứa đường dẫn của
máy đóng gói. Nếu vừa giải nén và muốn giữ bản đó để đối chiếu, đổi tên
nó trong Explorer thành .venv-tu-zip trước khi tạo .venv mới. Nếu đã có
.venv do chính máy hiện tại tạo và vẫn chạy được, dùng lại môi trường đó.

    py -3.13 -m venv .venv
    .\.venv\Scripts\python.exe -m pip install Flask==3.1.3 pdf2docx==0.5.8 PyMuPDF==1.26.7 Werkzeug==3.1.9
    .\.venv\Scripts\python.exe -m pip check

Bốn phiên bản trên lấy từ thư mục .venv trong File. pip sẽ cài các phụ
thuộc gián tiếp. Lệnh cài cần mạng để tải gói nếu máy chưa có sẵn.

Bước 3. Chạy ứng dụng bằng Python trong môi trường ảo:
    
    .\.venv\Scripts\python.exe App.py

Có thể kích hoạt môi trường bằng .\.venv\Scripts\Activate.ps1 rồi chạy
python App.py. Nếu PowerShell chặn Activate.ps1, dùng lệnh gọi thẳng
python.exe ở trên. Nếu VS Code gạch vàng các import, nhấn Ctrl+Shift+P,
chọn Python: Select Interpreter, rồi chọn .venv\Scripts\python.exe.

Bước 4. Giữ Terminal mở và truy cập http://127.0.0.1:5000/ bằng trình
duyệt. Mở http://127.0.0.1:5000/api/health để kiểm tra Flask. Khi hoạt
động, API trả về {"status":"ok","feature":"pdf-to-word"}. Dừng bằng
Ctrl+C. App.py bật chế độ debug để chạy và sửa lỗi trên máy cá nhân.

4. HƯỚNG DẪN CHUYỂN PDF SANG WORD

1) Mở trang chủ và chọn công cụ PDF sang Word.
2) Bấm “Chọn tệp từ máy” hoặc kéo thả một PDF vào vùng tải tệp.
3) Bấm “Chuyển đổi sang Word” và đợi trình duyệt tải tệp .docx.
4) Mở DOCX trong Word hoặc ứng dụng tương thích. Kiểm tra chữ tiếng Việt,
   bảng, ảnh và thứ tự nội dung. PDF có bố cục phức tạp có thể cần chỉnh
   lại lề, bảng hoặc ngắt trang sau chuyển đổi.

Mỗi lần xử lý một PDF có ít nhất một trang chứa chữ trích xuất được, tối
đa 20 MB (20 × 1024 × 1024 byte) và 100 trang. PDF rỗng, bị hỏng, cần
mật khẩu hoặc chỉ chứa ảnh quét sẽ bị từ chối. Bản hiện tại chưa có OCR.

5. LUỒNG XỬ LÝ VÀ API

- GET / trả về templates/index.html và trình duyệt tải CSS/JavaScript.
- GET /api/health trả về trạng thái backend và tên tính năng.
- POST /api/convert nhận multipart/form-data với hai trường:
  mode=pdf-to-word và file là PDF cần chuyển.
- Backend kiểm tra đuôi tệp, dung lượng, dấu hiệu nhận dạng PDF, mật khẩu,
  số trang và khả năng trích xuất chữ. pdf2docx ghi DOCX trong thư mục tạm.
  Flask đọc DOCX vào bộ nhớ và trả về dưới dạng tệp đính kèm. Thư mục tạm
  được dọn khi kết thúc khối xử lý. Ứng dụng chưa có cơ sở dữ liệu hay
  lịch sử chuyển đổi.
- Mã lỗi 400: sai công cụ, thiếu tệp, sai đuôi, tệp rỗng hoặc sai dấu hiệu
  nhận dạng PDF. Mã 413: vượt giới hạn dung lượng. Mã 422: PDF không đọc
  được, cần mật khẩu, không có trang, quá số trang, không có lớp chữ hoặc
  chuyển đổi thất bại. API trả thông báo trong trường JSON “error”.

Có thể thử API từ PowerShell thứ hai. Thay mau.pdf bằng tệp thực tế trong
thư mục hiện tại và chọn tên đầu ra mới nếu cần:

    curl.exe -f -F "mode=pdf-to-word" -F "file=@mau.pdf" http://127.0.0.1:5000/api/convert -o ket-qua.docx

6. KIỂM THỬ NHANH VÀ XỬ LÝ LỖI

- Kiểm tra khởi động: trang chủ mở được và /api/health trả status=ok.
- Kiểm tra thành công: dùng PDF 1–2 trang có thể bôi đen chữ, tải DOCX
  và đối chiếu nội dung. Thử cả nút chọn tệp và kéo thả.
- Kiểm tra từ chối: thử sai đuôi, tệp rỗng, PDF scan, PDF có mật khẩu,
  PDF vượt 20 MB hoặc quá 100 trang. Giao diện cần báo lỗi phù hợp.
- Kiểm tra giao diện: thu nhỏ cửa sổ, mở menu ba gạch, chọn một mục và
  xác nhận menu đóng. Ba công cụ chưa tích hợp phải báo đang phát triển.
- No module named flask/pdf2docx/pymupdf: chạy lại lệnh cài bằng đúng
  .venv\Scripts\python.exe rồi kiểm tra bằng pip check.
- Can't open file App.py: dùng Get-Location và Test-Path .\App.py để xác
  định Terminal đã ở đúng thư mục DocConvert.
- Trình duyệt không kết nối: kiểm tra Terminal còn chạy Flask và mở đúng
  địa chỉ được in. Nếu cổng 5000 đang bận, có thể chạy lệnh dưới rồi dùng
  http://127.0.0.1:5001/:

    .\.venv\Scripts\python.exe -m flask --app App run --port 5001

7. TIẾN TRÌNH TỪ ĐẦU ĐẾN HIỆN TẠI

25/10/2026 — Khảo sát và xác định đề tài
  Lập bản dự thảo khảo sát cho “Hệ thống chuyển đổi định dạng tài liệu”,
  xác định nhu cầu và phạm vi của đồ án.

29/10/2026 — Dựng frontend ban đầu
  Xây bản giao diện HTML/CSS/JavaScript, sau đó tách bản Header tối giản
  để xây lại từng phần theo cách dễ đọc và dễ trình bày.

05/11/2026 — Mở rộng và chỉnh giao diện theo mẫu
  Từ Header bổ sung Main và Footer. Hoàn thiện vùng tải tệp, danh sách
  công cụ, hướng dẫn, câu hỏi thường gặp và bố cục màn hình nhỏ. Giao
  diện mẫu là cơ sở cho bản có menu ba gạch trong ZIP hiện tại.

11–12/11/2026 — Thiết lập Flask và nối PDF sang Word
  Tạo môi trường Python, đưa trang chính vào templates/ và tài nguyên
  vào static/. Bổ sung API kiểm tra trạng thái, xử lý một PDF mỗi lần và
  trả DOCX cho trình duyệt. Thêm kiểm tra dung lượng, số trang, mật khẩu
  và lớp văn bản. Người dùng đã báo bản PDF sang Word chạy ổn. Các bước
  kiểm thử ở mục 6 có thể dùng để xác nhận lại trên máy mới.

12/11/2026 — Bàn giao bước 1 mở rộng: Word sang PDF
  Đã bàn giao hai gói riêng:
    DocConvert_Buoc1_ChiFileThayDoi.zip
    DocConvert_Buoc1_Word_sang_PDF_DayDu.zip
  Kiểm thử ở lần bàn giao đó dùng LibreOffice để tạo PDF, đọc lại nội
  dung và thử từ chối DOCX giả. Bước 1 đang chờ người dùng duyệt. Hướng
  dẫn ở mục 3–6 áp dụng cho ZIP hiện tại, nơi Word sang PDF chưa tích hợp.

8. CÁC MỐC CÒN LẠI

- Duyệt bản Word sang PDF đã bàn giao trước khi tiếp tục các công cụ
  chuyển đổi tiếp theo.
- Hoàn thiện PDF sang JPG và JPG/PNG sang PDF.
- Xây phần quản lý người dùng, đăng nhập và lịch sử với MySQL theo
  lộ trình đồ án.
- Hoàn thiện giao diện, kiểm thử tổng thể và cập nhật báo cáo.

Đặt README.txt này cạnh thư mục DocConvert khi muốn thay tài liệu cũ
trong bản đã giải nén.
