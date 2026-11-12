I. Lộ trình xây dựng đồ án
Trước tiên, chúng ta chia dự án thành 5 giai đoạn:
1	Thiết lập môi trường và tạo website Flask	Website chạy trên localhost
2	Xây dựng chức năng PDF → Word	Chuyển đổi tài liệu thành công
3	Bổ sung Word → PDF, PDF → JPG, JPG → PDF	Website có nhiều công cụ
4	Xây dựng MySQL, đăng nhập và lịch sử chuyển đổi	Hệ thống quản lý người dùng
5	Hoàn thiện giao diện, kiểm thử và viết báo cáo	Đồ án hoàn chỉnh

sơ đồ cấu trúc làm :
Specialized Internship Project/
│
├── .git/
│
├── DocConvert/
│   │
│   ├── .venv/
│   │
│   ├── App.py
│   │
│   ├── static/
│   │   ├── css/
│   │   │   └── footer.css
|   |   |   └── header.css
│   │   │   └── main.css
|   |   |   └── mobile.css
│   │   │
│   │   ├── images/
│   │   │
│   │   └── js/
│   │       └── main.js
│   │
│   └── templates/
│       └── index.html
│
└── README.txt

Thành phần	
Môi trường Python .venv	// done
Backend App.py	
Giao diện index.html	// done
CSS style.css	
JavaScript main.js
Thư mục hình ảnh 

II. Thiết lập môi trường và tạo website Flask	Website chạy trên localhost
Tạo môi trường ảo Python
nên sử dụng py 3.13 cho đồ án thực tập chuyên ngành và đồ án phân tích thiết kế hệ thống
sau khi tải xong thì ta cài đặt powershell và cài đặt flask

2. khởi chạy flask  
trong terminal của vsc
di chuyển đến thư mục DocConvert
và dùng lệnh ".\.venv\Scripts\Activate.ps1"
tiếp đến dùng lệnh "python App.py" để khởi chạy app 

III. Xây dựng chức năng PDF → Word	Chuyển đổi tài liệu thành công
1. cài thư viện chuyển đổi PDF


IV. Backend
1. một số thư viện cần cài đặt 

Flask>=3.1,<4
pdf2docx==0.5.8
PyMuPDF>=1.24,<1.27 
Werkzeug

2. giải thích các thư viện đang dùng 
PyMuPDF là một thư viện Python hiệu năng cao dùng để trích xuất dữ liệu,
phân tích, chuyển đổi và xử lý tài liệu PDF (và các định dạng khác).

pdf2docx là thư viện Python kết hợp PyMuPDF và python-docx để phân tích bố cục và chuyển đổi PDF sang DOCX.
Flask là một micro web framework phổ biến được viết bằng ngôn ngữ lập trình Python

Werkzeug là một thư viện tiện ích WSGI (Web Server Gateway Interface)
bằng Python, do tổ chức Pallets phát triển và được sử dụng làm nền tảng cốt lõi cho framework Flask

nếu gặp lỗi báo hiện vàng khi import thư viện, thì hãy chọn thư viện trong .venv 
"D:\Specialized Internship Project\DocConvert\.venv\Scripts\python.exe" kiểu như thế này
"Python: Select Interpreter" sử dụng lệnh này để tìm thư viện