"""DocConvert - Flask: PDF -> Word va Word -> PDF.

Chạy: python App.py
Luồng: nhan file -> kiem tra -> chuyen doi -> tai ket qua -> xoa file tam.
"""

from io import BytesIO
import os
from pathlib import Path
import shutil
import subprocess
from tempfile import TemporaryDirectory
from zipfile import BadZipFile, ZipFile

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
    """Hiển thị trang chủ; giữ nguyên giao diện frontend cũ."""
    return render_template("index.html")


@app.get("/api/health")
def health():
    """Kiểm tra backend đang chạy."""
    return jsonify({"status": "ok", "features": ["pdf-to-word", "word-to-pdf"]})


@app.errorhandler(413)
def handle_large_file(error):
    return jsonify({"error": "Tệp vượt quá giới hạn 20 MB."}), 413


def find_libreoffice():
    """Tim LibreOffice (soffice) tren Windows / Linux / macOS."""
    custom_path = os.environ.get("LIBREOFFICE_PATH", "").strip().strip('"')
    if custom_path and Path(custom_path).is_file():
        return custom_path

    for command in ("soffice", "libreoffice"):
        found = shutil.which(command)
        if found:
            return found

    # Tren Windows, soffice.exe thuong khong co san trong PATH.
    for env_name in ("ProgramFiles", "ProgramFiles(x86)"):
        root = os.environ.get(env_name)
        if root:
            possible = Path(root) / "LibreOffice" / "program" / "soffice.exe"
            if possible.is_file():
                return str(possible)
    return None


def convert_word_to_pdf(docx_data, safe_stem):
    """Kiem tra DOCX va chuyen thanh PDF bang LibreOffice headless."""
    try:
        with ZipFile(BytesIO(docx_data)) as archive:
            files = archive.infolist()
            names = {entry.filename for entry in files}
            if "[Content_Types].xml" not in names or "word/document.xml" not in names:
                return jsonify({"error": "Tệp không phải Word .docx hợp lệ."}), 422
            # Chan DOCX giai nen qua lon / qua nhieu thanh phan.
            if len(files) > 3000 or sum(entry.file_size for entry in files) > 100 * 1024 * 1024:
                return jsonify({"error": "Nội dung DOCX quá lớn hoặc phức tạp."}), 422
    except (BadZipFile, OSError, ValueError):
        return jsonify({"error": "DOCX bị hỏng hoặc không đọc được."}), 422

    soffice = find_libreoffice()
    if not soffice:
        return jsonify({
            "error": "Máy chủ chưa cài LibreOffice. Hãy cài LibreOffice để dùng Word sang PDF."
        }), 503

    try:
        with TemporaryDirectory(prefix="docconvert_word_") as folder:
            temp = Path(folder)
            word_path = temp / "input.docx"
            output_dir = temp / "output"
            output_dir.mkdir()
            word_path.write_bytes(docx_data)
            # Dung profile rieng de tranh tranh chap voi LibreOffice dang mo.
            profile_uri = (temp / "lo_profile").as_uri()
            command = [
                soffice,
                "-env:UserInstallation=" + profile_uri,
                "--headless",
                "--convert-to", "pdf:writer_pdf_Export",
                "--outdir", str(output_dir),
                str(word_path),
            ]
            result = subprocess.run(
                command, capture_output=True, text=True, timeout=120, check=False
            )
            pdf_path = output_dir / "input.pdf"
            if result.returncode != 0 or not pdf_path.is_file():
                app.logger.warning("LibreOffice khong tao duoc PDF: %s", result.stderr[-500:])
                return jsonify({"error": "Không thể chuyển DOCX sang PDF. Hãy thử tài liệu khác."}), 422

            pdf_data = pdf_path.read_bytes()
            if not pdf_data.startswith(b"%PDF-"):
                return jsonify({"error": "Tệp PDF đầu ra không hợp lệ."}), 422

        return send_file(
            BytesIO(pdf_data),
            mimetype="application/pdf",
            as_attachment=True,
            download_name=f"{safe_stem}.pdf",
        )
    except subprocess.TimeoutExpired:
        return jsonify({"error": "Chuyển đổi quá lâu (hơn 120 giây)."}), 504
    except (OSError, ValueError):
        app.logger.exception("Khong the chay LibreOffice")
        return jsonify({"error": "Lỗi khi chạy LibreOffice. Kiểm tra cài đặt."}), 500


@app.post("/api/convert")
def convert_file():
    """Nhan PDF/DOCX va tra file da chuyen doi."""
    mode = request.form.get("mode", "")
    if mode not in ("pdf-to-word", "word-to-pdf"):
        return jsonify({"error": "Công cụ này chưa được hỗ trợ."}), 400

    uploaded_file = request.files.get("file")
    if uploaded_file is None or not uploaded_file.filename:
        return jsonify({"error": "Bạn chưa chọn tệp."}), 400

    # Loại bỏ đường dẫn nếu tên file do client truyền vào chứa / hoặc \\.
    original_name = uploaded_file.filename.replace("\\", "/").split("/")[-1]
    # Kiểm tra phần mở rộng từ tên gốc để không chặn tên tiếng Việt (vd: "đề.pdf").
    required_suffix = ".pdf" if mode == "pdf-to-word" else ".docx"
    if Path(original_name).suffix.lower() != required_suffix:
        return jsonify({"error": f"Chỉ nhận tệp có đuôi {required_suffix}."}), 400
    safe_stem = secure_filename(Path(original_name).stem) or "tai_lieu"

    # Đọc thêm 1 byte để phát hiện tệp vượt quá 20 MB.
    file_data = uploaded_file.read(MAX_FILE_SIZE + 1)
    if not file_data:
        return jsonify({"error": "Tệp đang trống."}), 400
    if len(file_data) > MAX_FILE_SIZE:
        return jsonify({"error": "Tệp vượt quá giới hạn 20 MB."}), 413

    if mode == "word-to-pdf":
        return convert_word_to_pdf(file_data, safe_stem)

    pdf_data = file_data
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
