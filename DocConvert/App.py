"""DocConvert - Flask: PDF -> Word, Word -> PDF, PDF -> JPG, JPG/PNG -> PDF & SQL Server.

Chạy: python App.py
Luồng: nhan file -> kiem tra -> chuyen doi -> luu lich su (neu da dang nhap) -> tai ket qua.
"""

from io import BytesIO
import os
from pathlib import Path
import re
import shutil
import subprocess
from tempfile import TemporaryDirectory
from zipfile import BadZipFile, ZIP_DEFLATED, ZipFile

import pymupdf
import pyodbc
from flask import Flask, jsonify, render_template, request, send_file, session
from pdf2docx import Converter
from werkzeug.security import check_password_hash, generate_password_hash
from werkzeug.utils import secure_filename

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "docconvert-internship-secret-2026")

MAX_FILE_SIZE = 20 * 1024 * 1024  # 20 MB
MAX_PDF_PAGES = 100
MAX_IMAGE_FILES = 30
ALLOWED_IMAGE_SUFFIXES = (".jpg", ".jpeg", ".png")
SUPPORTED_MODES = ("pdf-to-word", "word-to-pdf", "pdf-to-jpg", "jpg-to-pdf")
EMAIL_PATTERN = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")

# Cấu hình kết nối SQL Server cục bộ (Windows Authentication).
DB_SERVER = os.environ.get("DB_SERVER", ".")
DB_NAME = os.environ.get("DB_NAME", "docconvert_db")

# Cộng thêm 1 MB cho thông tin form multipart.
app.config["MAX_CONTENT_LENGTH"] = MAX_FILE_SIZE + 1024 * 1024


def get_sqlserver_driver():
    """Tu dong chon driver ODBC cho SQL Server da cai tren Windows."""
    installed = pyodbc.drivers()
    preferred = (
        "ODBC Driver 18 for SQL Server",
        "ODBC Driver 17 for SQL Server",
        "SQL Server",
    )
    for driver in preferred:
        if driver in installed:
            return driver
    for driver in installed:
        if "SQL Server" in driver:
            return driver
    raise RuntimeError("Máy chưa cài ODBC Driver cho SQL Server.")


def get_db_connection():
    """Mo ket noi toi CSDL docconvert_db tren SQL Server."""
    driver = get_sqlserver_driver()
    conn_str = (
        f"DRIVER={{{driver}}};"
        f"SERVER={DB_SERVER};"
        f"DATABASE={DB_NAME};"
        "Trusted_Connection=yes;"
        "TrustServerCertificate=yes;"
    )
    return pyodbc.connect(conn_str, timeout=5)


def get_current_user():
    """Lay thong tin nguoi dung dang dang nhap tu session (neu co)."""
    user_id = session.get("user_id")
    if not user_id:
        return None
    try:
        with get_db_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(
                "SELECT id, full_name, email FROM dbo.users WHERE id = ?",
                (user_id,),
            )
            row = cursor.fetchone()
            if not row:
                session.pop("user_id", None)
                return None
            return {"id": row[0], "full_name": row[1], "email": row[2]}
    except Exception:
        app.logger.exception("Khong the truy van thong tin nguoi dung")
        return None


def save_conversion_history(mode, original_filename, output_filename, file_size_bytes, status="success"):
    """Luu lich su chuyen doi vao SQL Server neu nguoi dung da dang nhap."""
    user_id = session.get("user_id")
    if not user_id:
        return
    try:
        with get_db_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(
                """
                INSERT INTO dbo.conversion_history
                    (user_id, mode, original_filename, output_filename, file_size_bytes, status)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    int(user_id),
                    mode[:30],
                    original_filename[:255],
                    output_filename[:255],
                    int(file_size_bytes),
                    status[:20],
                ),
            )
            conn.commit()
    except Exception:
        # Không làm hỏng quá trình tải file nếu ghi log CSDL gặp sự cố tạm thời.
        app.logger.exception("Khong the luu lich su chuyen doi")


@app.get("/")
def home():
    """Hiển thị trang chủ; giữ nguyên giao diện frontend cũ."""
    return render_template("index.html")


@app.get("/api/health")
def health():
    """Kiểm tra backend và trạng thái kết nối CSDL."""
    db_ok = False
    try:
        with get_db_connection() as conn:
            conn.cursor().execute("SELECT 1")
            db_ok = True
    except Exception:
        db_ok = False
    return jsonify({
        "status": "ok",
        "features": list(SUPPORTED_MODES),
        "database": "connected" if db_ok else "unavailable",
    })


@app.get("/api/me")
def api_me():
    """Tra ve trang thai dang nhap hien tai."""
    user = get_current_user()
    if not user:
        return jsonify({"authenticated": False, "user": None})
    return jsonify({"authenticated": True, "user": user})


@app.post("/api/register")
def api_register():
    """Dang ky tai khoan moi va tu dong dang nhap."""
    payload = request.get_json(silent=True) or {}
    full_name = (payload.get("full_name") or "").strip()
    email = (payload.get("email") or "").strip().lower()
    password = payload.get("password") or ""

    if len(full_name) < 2 or len(full_name) > 100:
        return jsonify({"error": "Họ tên phải từ 2 đến 100 ký tự."}), 400
    if not EMAIL_PATTERN.match(email) or len(email) > 120:
        return jsonify({"error": "Địa chỉ email không hợp lệ."}), 400
    if len(password) < 6:
        return jsonify({"error": "Mật khẩu phải có ít nhất 6 ký tự."}), 400

    password_hash = generate_password_hash(password)

    try:
        with get_db_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT id FROM dbo.users WHERE email = ?", (email,))
            if cursor.fetchone():
                return jsonify({"error": "Email này đã được đăng ký."}), 409

            cursor.execute(
                """
                INSERT INTO dbo.users (full_name, email, password_hash)
                OUTPUT INSERTED.id
                VALUES (?, ?, ?)
                """,
                (full_name, email, password_hash),
            )
            new_id = int(cursor.fetchone()[0])
            conn.commit()

        session["user_id"] = new_id
        return jsonify({
            "message": "Đăng ký thành công!",
            "user": {"id": new_id, "full_name": full_name, "email": email},
        }), 201
    except Exception:
        app.logger.exception("Loi khi dang ky tai khoan")
        return jsonify({"error": "Không thể kết nối SQL Server để đăng ký. Kiểm tra dịch vụ SQL Server."}), 500


@app.post("/api/login")
def api_login():
    """Dang nhap bang email va mat khau."""
    payload = request.get_json(silent=True) or {}
    email = (payload.get("email") or "").strip().lower()
    password = payload.get("password") or ""

    if not email or not password:
        return jsonify({"error": "Vui lòng nhập đầy đủ email và mật khẩu."}), 400

    try:
        with get_db_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(
                "SELECT id, full_name, email, password_hash FROM dbo.users WHERE email = ?",
                (email,),
            )
            row = cursor.fetchone()

        if not row or not check_password_hash(row[3], password):
            return jsonify({"error": "Email hoặc mật khẩu không chính xác."}), 401

        session["user_id"] = int(row[0])
        return jsonify({
            "message": "Đăng nhập thành công!",
            "user": {"id": int(row[0]), "full_name": row[1], "email": row[2]},
        })
    except Exception:
        app.logger.exception("Loi khi dang nhap")
        return jsonify({"error": "Không thể kết nối SQL Server để đăng nhập."}), 500


@app.post("/api/logout")
def api_logout():
    """Dang xuat tai khoan."""
    session.pop("user_id", None)
    return jsonify({"message": "Đã đăng xuất."})


@app.get("/api/history")
def api_get_history():
    """Lay danh sach 20 luot chuyen doi gan nhat cua nguoi dung dang dang nhap."""
    user_id = session.get("user_id")
    if not user_id:
        return jsonify({"error": "Bạn cần đăng nhập để xem lịch sử."}), 401

    try:
        with get_db_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(
                """
                SELECT TOP 20 id, mode, original_filename, output_filename, file_size_bytes, status, created_at
                FROM dbo.conversion_history
                WHERE user_id = ?
                ORDER BY created_at DESC, id DESC
                """,
                (int(user_id),),
            )
            rows = cursor.fetchall()

        items = []
        for row in rows:
            created_str = row[6].strftime("%d/%m/%Y %H:%M") if row[6] else ""
            items.append({
                "id": int(row[0]),
                "mode": row[1],
                "original_filename": row[2],
                "output_filename": row[3],
                "file_size_bytes": int(row[4] or 0),
                "status": row[5],
                "created_at": created_str,
            })
        return jsonify({"history": items})
    except Exception:
        app.logger.exception("Loi khi tai lich su chuyen doi")
        return jsonify({"error": "Không thể tải lịch sử từ SQL Server."}), 500


@app.delete("/api/history")
def api_clear_history():
    """Xoa toan bo lich su chuyen doi cua nguoi dung hien tai."""
    user_id = session.get("user_id")
    if not user_id:
        return jsonify({"error": "Bạn cần đăng nhập để thực hiện thao tác này."}), 401

    try:
        with get_db_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(
                "DELETE FROM dbo.conversion_history WHERE user_id = ?",
                (int(user_id),),
            )
            conn.commit()
        return jsonify({"message": "Đã xóa toàn bộ lịch sử chuyển đổi."})
    except Exception:
        app.logger.exception("Loi khi xoa lich su chuyen doi")
        return jsonify({"error": "Không thể xóa lịch sử trên SQL Server."}), 500


@app.errorhandler(413)
def handle_large_file(error):
    return jsonify({"error": "Tệp (hoặc tổng dung lượng các tệp) vượt quá giới hạn 20 MB."}), 413


def find_libreoffice():
    """Tim LibreOffice (soffice) tren Windows / Linux / macOS."""
    custom_path = os.environ.get("LIBREOFFICE_PATH", "").strip().strip('"')
    if custom_path and Path(custom_path).is_file():
        return custom_path

    for command in ("soffice", "libreoffice"):
        found = shutil.which(command)
        if found:
            return found

    for env_name in ("ProgramFiles", "ProgramFiles(x86)"):
        root = os.environ.get(env_name)
        if root:
            possible = Path(root) / "LibreOffice" / "program" / "soffice.exe"
            if possible.is_file():
                return str(possible)
    return None


def convert_word_to_pdf(docx_data, safe_stem, original_name):
    """Kiem tra DOCX va chuyen thanh PDF bang LibreOffice headless."""
    try:
        with ZipFile(BytesIO(docx_data)) as archive:
            files = archive.infolist()
            names = {entry.filename for entry in files}
            if "[Content_Types].xml" not in names or "word/document.xml" not in names:
                return jsonify({"error": "Tệp không phải Word .docx hợp lệ."}), 422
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

        download_name = f"{safe_stem}.pdf"
        save_conversion_history("word-to-pdf", original_name, download_name, len(docx_data))
        return send_file(
            BytesIO(pdf_data),
            mimetype="application/pdf",
            as_attachment=True,
            download_name=download_name,
        )
    except subprocess.TimeoutExpired:
        return jsonify({"error": "Chuyển đổi quá lâu (hơn 120 giây)."}), 504
    except (OSError, ValueError):
        app.logger.exception("Khong the chay LibreOffice")
        return jsonify({"error": "Lỗi khi chạy LibreOffice. Kiểm tra cài đặt."}), 500


def convert_pdf_to_jpg(pdf_data, safe_stem, original_name):
    """Chuyen PDF sang 1 file JPG (1 trang) hoac file ZIP (tu 2 trang tro len)."""
    if not pdf_data[:1024].lstrip().startswith(b"%PDF-"):
        return jsonify({"error": "Nội dung tải lên không phải PDF hợp lệ."}), 400

    try:
        with pymupdf.open(stream=pdf_data, filetype="pdf") as pdf:
            if pdf.needs_pass:
                return jsonify({"error": "Chưa hỗ trợ PDF có mật khẩu."}), 422
            if pdf.page_count == 0:
                return jsonify({"error": "Tệp PDF không có trang."}), 422
            if pdf.page_count > MAX_PDF_PAGES:
                return jsonify({"error": f"PDF vượt quá {MAX_PDF_PAGES} trang."}), 422

            if pdf.page_count == 1:
                pixmap = pdf[0].get_pixmap(dpi=150, alpha=False)
                jpg_bytes = pixmap.tobytes(output="jpeg", jpg_quality=90)
                download_name = f"{safe_stem}.jpg"
                save_conversion_history("pdf-to-jpg", original_name, download_name, len(pdf_data))
                return send_file(
                    BytesIO(jpg_bytes),
                    mimetype="image/jpeg",
                    as_attachment=True,
                    download_name=download_name,
                )

            zip_buffer = BytesIO()
            with ZipFile(zip_buffer, mode="w", compression=ZIP_DEFLATED) as archive:
                for index, page in enumerate(pdf, start=1):
                    pixmap = page.get_pixmap(dpi=150, alpha=False)
                    jpg_bytes = pixmap.tobytes(output="jpeg", jpg_quality=90)
                    image_name = f"{safe_stem}_trang_{index:03d}.jpg"
                    archive.writestr(image_name, jpg_bytes)

            zip_buffer.seek(0)
            download_name = f"{safe_stem}_jpg.zip"
            save_conversion_history("pdf-to-jpg", original_name, download_name, len(pdf_data))
            return send_file(
                zip_buffer,
                mimetype="application/zip",
                as_attachment=True,
                download_name=download_name,
            )
    except Exception:
        app.logger.exception("Lỗi chuyển đổi PDF sang JPG")
        return jsonify({"error": "PDF bị hỏng hoặc không thể chuyển sang ảnh JPG."}), 422


def detect_image_filetype(img_bytes):
    """Nhan dien dinh dang that cua tep tu cac byte dau tien (magic bytes)."""
    head = img_bytes[:64].lstrip(b"\xef\xbb\xbf \t\r\n")
    if head.lower().startswith((b"<!doctype html", b"<html", b"<?xml", b"{")):
        return "html"
    if len(img_bytes) >= 12 and img_bytes[4:8] == b"ftyp":
        brand = img_bytes[8:12]
        if brand in (b"avif", b"avis", b"heic", b"heix", b"mif1"):
            return "avif"
    if img_bytes.startswith(b"\xff\xd8\xff"):
        return "jpeg"
    if img_bytes.startswith(b"\x89PNG\r\n\x1a\n"):
        return "png"
    if len(img_bytes) >= 12 and img_bytes[:4] == b"RIFF" and img_bytes[8:12] == b"WEBP":
        return "webp"
    if img_bytes[:6] in (b"GIF87a", b"GIF89a"):
        return "gif"
    if img_bytes.startswith(b"BM"):
        return "bmp"
    return None


def prepare_image_for_pdf(img_bytes, suffix):
    """Chuan hoa du lieu anh (ho tro JPG, PNG, WebP, AVIF, anh thieu byte cuoi)."""
    detected = detect_image_filetype(img_bytes)
    if detected == "html":
        raise ValueError("Tệp này thực chất là trang web HTML bị lưu nhầm thành đuôi ảnh.")

    try:
        import pillow_avif  # noqa: F401
    except ImportError:
        pass

    try:
        from PIL import Image, ImageFile, ImageOps

        ImageFile.LOAD_TRUNCATED_IMAGES = True
        with Image.open(BytesIO(img_bytes)) as img:
            img = ImageOps.exif_transpose(img)
            if getattr(img, "is_animated", False):
                img.seek(0)

            if img.mode in ("RGBA", "LA") or (img.mode == "P" and "transparency" in img.info):
                rgba = img.convert("RGBA")
                background = Image.new("RGB", rgba.size, (255, 255, 255))
                background.paste(rgba, mask=rgba.getchannel("A"))
                clean_img = background
            elif img.mode != "RGB":
                clean_img = img.convert("RGB")
            else:
                clean_img = img

            buffer = BytesIO()
            clean_img.save(buffer, format="JPEG", quality=92)
            return buffer.getvalue(), "jpeg"
    except Exception:
        pass

    try:
        import cv2
        import numpy as np

        arr = np.frombuffer(img_bytes, dtype=np.uint8)
        mat = cv2.imdecode(arr, cv2.IMREAD_COLOR)
        if mat is not None:
            ok, encoded = cv2.imencode(".jpg", mat, [int(cv2.IMWRITE_JPEG_QUALITY), 92])
            if ok:
                return encoded.tobytes(), "jpeg"
    except Exception:
        pass

    if detected == "avif":
        raise ValueError("Ảnh đang ở định dạng AVIF. Hãy cài pillow-avif-plugin hoặc lưu lại ảnh bằng Paint.")
    if detected in ("jpeg", "png", "webp", "gif", "bmp"):
        return img_bytes, detected

    header_hex = img_bytes[:8].hex()
    raise ValueError(f"Không nhận diện được định dạng ảnh (mã đầu tệp: {header_hex}).")


def convert_images_to_pdf(image_items, safe_stem):
    """Gop mot hoac nhieu anh JPG/PNG theo thu tu thanh 1 file PDF."""
    output_pdf = pymupdf.open()
    try:
        for index, (filename, img_bytes, suffix) in enumerate(image_items, start=1):
            try:
                clean_bytes, filetype = prepare_image_for_pdf(img_bytes, suffix)
                with pymupdf.open(stream=clean_bytes, filetype=filetype) as img_doc:
                    if img_doc.page_count == 0:
                        return jsonify({"error": f"Ảnh thứ {index} ({filename}) không hợp lệ."}), 422
                    rect = img_doc[0].rect
                    if rect.width <= 0 or rect.height <= 0:
                        return jsonify({"error": f"Kích thước ảnh ({filename}) không hợp lệ."}), 422
                    page = output_pdf.new_page(width=rect.width, height=rect.height)
                    page.insert_image(page.rect, stream=clean_bytes)
            except ValueError as err:
                return jsonify({"error": f"Ảnh '{filename}': {err}"}), 422
            except Exception as err:
                app.logger.warning("Loi doc anh %s: %s", filename, err)
                return jsonify({
                    "error": f"Không thể đọc ảnh '{filename}' ({type(err).__name__}: {err})."
                }), 422

        pdf_bytes = output_pdf.tobytes(deflate=True)
    finally:
        output_pdf.close()

    download_name = f"{safe_stem}.pdf" if len(image_items) == 1 else f"{safe_stem}_gop.pdf"
    original_summary = (
        image_items[0][0]
        if len(image_items) == 1
        else f"{image_items[0][0]} (+{len(image_items) - 1} ảnh)"
    )
    total_bytes = sum(len(item[1]) for item in image_items)
    save_conversion_history("jpg-to-pdf", original_summary, download_name, total_bytes)

    return send_file(
        BytesIO(pdf_bytes),
        mimetype="application/pdf",
        as_attachment=True,
        download_name=download_name,
    )


@app.post("/api/convert")
def convert_file():
    """Nhan PDF/DOCX/Anh va tra file da chuyen doi."""
    mode = request.form.get("mode", "")
    if mode not in SUPPORTED_MODES:
        return jsonify({"error": "Công cụ này chưa được hỗ trợ."}), 400

    if mode == "jpg-to-pdf":
        uploaded_images = request.files.getlist("files") or request.files.getlist("file")
        uploaded_images = [f for f in uploaded_images if f and f.filename]
        if not uploaded_images:
            return jsonify({"error": "Bạn chưa chọn ảnh nào."}), 400
        if len(uploaded_images) > MAX_IMAGE_FILES:
            return jsonify({"error": f"Chỉ được gộp tối đa {MAX_IMAGE_FILES} ảnh mỗi lần."}), 400

        image_items = []
        total_size = 0
        for img_file in uploaded_images:
            clean_name = img_file.filename.replace("\\", "/").split("/")[-1]
            suffix = Path(clean_name).suffix.lower()
            if suffix not in ALLOWED_IMAGE_SUFFIXES:
                return jsonify({"error": f"Ảnh '{clean_name}' không đúng định dạng JPG/JPEG/PNG."}), 400

            remaining = MAX_FILE_SIZE - total_size
            img_data = img_file.read(remaining + 1)
            if not img_data:
                return jsonify({"error": f"Ảnh '{clean_name}' đang trống."}), 400
            total_size += len(img_data)
            if total_size > MAX_FILE_SIZE:
                return jsonify({"error": "Tổng dung lượng các ảnh vượt quá giới hạn 20 MB."}), 413

            image_items.append((clean_name, img_data, suffix))

        first_stem = secure_filename(Path(image_items[0][0]).stem) or "hinh_anh"
        return convert_images_to_pdf(image_items, first_stem)

    uploaded_file = request.files.get("file")
    if uploaded_file is None or not uploaded_file.filename:
        return jsonify({"error": "Bạn chưa chọn tệp."}), 400

    original_name = uploaded_file.filename.replace("\\", "/").split("/")[-1]
    required_suffix = ".docx" if mode == "word-to-pdf" else ".pdf"
    if Path(original_name).suffix.lower() != required_suffix:
        return jsonify({"error": f"Chỉ nhận tệp có đuôi {required_suffix}."}), 400
    safe_stem = secure_filename(Path(original_name).stem) or "tai_lieu"

    file_data = uploaded_file.read(MAX_FILE_SIZE + 1)
    if not file_data:
        return jsonify({"error": "Tệp đang trống."}), 400
    if len(file_data) > MAX_FILE_SIZE:
        return jsonify({"error": "Tệp vượt quá giới hạn 20 MB."}), 413

    if mode == "word-to-pdf":
        return convert_word_to_pdf(file_data, safe_stem, original_name)

    if mode == "pdf-to-jpg":
        return convert_pdf_to_jpg(file_data, safe_stem, original_name)

    pdf_data = file_data
    if not pdf_data[:1024].lstrip().startswith(b"%PDF-"):
        return jsonify({"error": "Nội dung tải lên không phải PDF hợp lệ."}), 400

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

        name_for_download = f"{safe_stem}.docx"
        save_conversion_history("pdf-to-word", original_name, name_for_download, len(pdf_data))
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
    app.run(debug=True)