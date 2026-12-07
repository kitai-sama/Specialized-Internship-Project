"""DocConvert - Flask: PDF -> Word, Word -> PDF, PDF -> JPG va JPG/PNG -> PDF.

Chạy: python App.py
Luồng: nhan file -> kiem tra -> chuyen doi -> tai ket qua -> xoa file tam.
"""

from io import BytesIO
import os
from pathlib import Path
import shutil
import subprocess
from tempfile import TemporaryDirectory
from zipfile import BadZipFile, ZIP_DEFLATED, ZipFile

import pymupdf
from flask import Flask, jsonify, render_template, request, send_file
from pdf2docx import Converter
from werkzeug.utils import secure_filename

app = Flask(__name__)

MAX_FILE_SIZE = 20 * 1024 * 1024  # 20 MB
MAX_PDF_PAGES = 100
MAX_IMAGE_FILES = 30
ALLOWED_IMAGE_SUFFIXES = (".jpg", ".jpeg", ".png")
SUPPORTED_MODES = ("pdf-to-word", "word-to-pdf", "pdf-to-jpg", "jpg-to-pdf")
# Cộng thêm 1 MB cho thông tin form multipart.
app.config["MAX_CONTENT_LENGTH"] = MAX_FILE_SIZE + 1024 * 1024


@app.get("/")
def home():
    """Hiển thị trang chủ; giữ nguyên giao diện frontend cũ."""
    return render_template("index.html")


@app.get("/api/health")
def health():
    """Kiểm tra backend đang chạy."""
    return jsonify({"status": "ok", "features": list(SUPPORTED_MODES)})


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


def convert_pdf_to_jpg(pdf_data, safe_stem):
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

            # Trường hợp PDF chỉ có 1 trang: trả về trực tiếp 1 tệp JPG.
            if pdf.page_count == 1:
                pixmap = pdf[0].get_pixmap(dpi=150, alpha=False)
                jpg_bytes = pixmap.tobytes(output="jpeg", jpg_quality=90)
                return send_file(
                    BytesIO(jpg_bytes),
                    mimetype="image/jpeg",
                    as_attachment=True,
                    download_name=f"{safe_stem}.jpg",
                )

            # Trường hợp PDF có từ 2 trang trở lên: đóng gói tất cả thành file ZIP.
            zip_buffer = BytesIO()
            with ZipFile(zip_buffer, mode="w", compression=ZIP_DEFLATED) as archive:
                for index, page in enumerate(pdf, start=1):
                    pixmap = page.get_pixmap(dpi=150, alpha=False)
                    jpg_bytes = pixmap.tobytes(output="jpeg", jpg_quality=90)
                    image_name = f"{safe_stem}_trang_{index:03d}.jpg"
                    archive.writestr(image_name, jpg_bytes)

            zip_buffer.seek(0)
            return send_file(
                zip_buffer,
                mimetype="application/zip",
                as_attachment=True,
                download_name=f"{safe_stem}_jpg.zip",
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

    # Kích hoạt plugin AVIF nếu đã cài pillow-avif-plugin.
    try:
        import pillow_avif  # noqa: F401
    except ImportError:
        pass

    # Lớp 1: Đọc và chuẩn hóa bằng Pillow.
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

    # Lớp 2: Dự phòng bằng OpenCV (cv2).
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
        raise ValueError("Ảnh đang ở định dạng AVIF. Hãy chạy 'pip install pillow-avif-plugin' hoặc lưu lại ảnh bằng Paint.")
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
                    if not img_doc.is_image or img_doc.page_count == 0:
                        return jsonify({"error": f"Ảnh thứ {index} ({filename}) không hợp lệ."}), 422
                    single_pdf_bytes = img_doc.convert_to_pdf()
                with pymupdf.open(stream=single_pdf_bytes, filetype="pdf") as single_pdf:
                    output_pdf.insert_pdf(single_pdf)
            except ValueError as err:
                return jsonify({"error": f"Ảnh '{filename}': {err}"}), 422
            except Exception as err:
                app.logger.warning("Loi doc anh %s: %s", filename, err)
                return jsonify({
                    "error": f"Không thể đọc ảnh '{filename}' ({type(err).__name__})."
                }), 422

        pdf_bytes = output_pdf.tobytes(deflate=True)
    finally:
        output_pdf.close()

    download_name = f"{safe_stem}.pdf" if len(image_items) == 1 else f"{safe_stem}_gop.pdf"
    return send_file(
        BytesIO(pdf_bytes),
        mimetype="application/pdf",
        as_attachment=True,
        download_name=download_name,
    )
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

    # Nhánh riêng cho JPG/PNG -> PDF (hỗ trợ 1 hoặc nhiều ảnh gộp thành 1 PDF).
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

    # Các chế độ xử lý 1 tệp (pdf-to-word, word-to-pdf, pdf-to-jpg).
    uploaded_file = request.files.get("file")
    if uploaded_file is None or not uploaded_file.filename:
        return jsonify({"error": "Bạn chưa chọn tệp."}), 400

    # Loại bỏ đường dẫn nếu tên file do client truyền vào chứa / hoặc \\.
    original_name = uploaded_file.filename.replace("\\", "/").split("/")[-1]
    # Kiểm tra phần mở rộng từ tên gốc để không chặn tên tiếng Việt (vd: "đề.pdf").
    required_suffix = ".docx" if mode == "word-to-pdf" else ".pdf"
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

    if mode == "pdf-to-jpg":
        return convert_pdf_to_jpg(file_data, safe_stem)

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