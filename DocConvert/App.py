from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory

import pymupdf
from flask import Flask, jsonify, render_template, request, send_file
from pdf2docx import Converter
from werkzeug.utils import secure_filename

app = Flask(__name__)

MAX_FILE_SIZE = 20 * 1024 * 1024  # 20 MB
MAX_PDF_PAGES = 100
# Cộng thêm 1 MB cho thông tin form multipart.
app.config["MAX_CONTENT_LENGTH"] = MAX_FILE_SIZE + 1024 * 1024


@app.get("/")
def home():
    """Hiển thị trang chủ"""
    return render_template("index.html")


@app.get("/api/health") #kiểm tra API backend.
def health():
    """Kiểm tra backend đang chạy."""
    return jsonify({"status": "ok", "feature": "pdf-to-word"})


@app.errorhandler(413)
def handle_large_file(error):
    return jsonify({"error": "Tệp vượt quá giới hạn 20 MB."}), 413


@app.post("/api/convert")
def convert_file():
    """Nhận 1 PDF, trả về 1 DOCX. Chưa hỗ trợ 3 chế độ khác."""
    mode = request.form.get("mode", "")
    if mode != "pdf-to-word":
        return jsonify({"error": "Giai đoạn này mới hỗ trợ PDF sang Word."}), 400

    uploaded_file = request.files.get("file")
    if uploaded_file is None or not uploaded_file.filename:
        return jsonify({"error": "Bạn chưa chọn tệp PDF."}), 400

    # Loại bỏ đường dẫn nếu tên file do client truyền vào chứa / hoặc \\.
    original_name = uploaded_file.filename.replace("\\", "/").split("/")[-1]
    # Kiểm tra phần mở rộng từ tên gốc để không chặn tên tiếng Việt (vd: "đề.pdf").
    if Path(original_name).suffix.lower() != ".pdf":
        return jsonify({"error": "Chỉ nhận tệp có đuôi .pdf."}), 400
    safe_stem = secure_filename(Path(original_name).stem) or "tai_lieu"

    # Đọc thêm 1 byte để phát hiện tệp vượt quá 20 MB.
    pdf_data = uploaded_file.read(MAX_FILE_SIZE + 1)
    if not pdf_data:
        return jsonify({"error": "Tệp PDF đang trống."}), 400
    if len(pdf_data) > MAX_FILE_SIZE:
        return jsonify({"error": "Tệp vượt quá giới hạn 20 MB."}), 413
    if not pdf_data[:1024].lstrip().startswith(b"%PDF-"):
        return jsonify({"error": "Nội dung tải lên không phải PDF hợp lệ."}), 400

    # Kiểm tra nội dung PDF trước khi đưa vào bộ chuyển đổi.
    try:
        with pymupdf.open(stream=pdf_data, filetype="pdf") as pdf:
            if pdf.needs_pass:
                return jsonify({"error": "Chưa hỗ trợ PDF có mật khẩu."}), 422
            if pdf.page_count == 0:
                return jsonify({"error": "Tệp PDF không có trang."}), 422
            if pdf.page_count > MAX_PDF_PAGES:
                return jsonify({"error": f"PDF vượt quá {MAX_PDF_PAGES} trang."}), 422
            has_text = any(page.get_text("text").strip() for page in pdf)
            if not has_text:
                return jsonify({"error": "PDF dạng ảnh quét cần OCR, hiện chưa hỗ trợ."}), 422
    except Exception:
        return jsonify({"error": "PDF bị hỏng hoặc không đọc được."}), 422

    try:
        # TemporaryDirectory tự xóa hai tệp tạm khi thoát khỏi khối with.
        with TemporaryDirectory(prefix="docconvert_") as temp_dir:
            pdf_path = Path(temp_dir) / "input.pdf"
            docx_path = Path(temp_dir) / "output.docx"
            pdf_path.write_bytes(pdf_data)

            converter = Converter(str(pdf_path))
            try:
                converter.convert(str(docx_path))
            finally:
                converter.close()

            docx_data = docx_path.read_bytes()

        # Không lưu lịch sử/nội dung vào CSDL trong giai đoạn này.
        name_for_download = f"{safe_stem}.docx"
        return send_file(
            BytesIO(docx_data),
            mimetype="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            as_attachment=True,
            download_name=name_for_download,
        )
    except Exception:
        app.logger.exception("Lỗi chuyển đổi PDF sang DOCX")
        return jsonify({"error": "Chuyển đổi thất bại. Hãy thử PDF khác."}), 422


if __name__ == "__main__":
    # Chạy local để học tập, không dùng debug server để triển khai Internet.
    app.run(debug=True)
