"""Bộ kiểm thử tự động (Unit & Integration Tests) cho hệ thống DocConvert.

Chạy kiểm thử:
    python -m unittest tests/test_app.py -v
"""

from datetime import datetime
from io import BytesIO
from pathlib import Path
import sys
import unittest
from unittest.mock import MagicMock, patch
from zipfile import ZipFile

import pymupdf
from PIL import Image
from werkzeug.security import generate_password_hash

# Đảm bảo import được App.py từ thư mục gốc dự án
PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import App as docconvert_app  # noqa: E402


def build_sample_pdf(pages_text):
    """Tạo tệp PDF mẫu trong bộ nhớ với danh sách nội dung từng trang."""
    pdf = pymupdf.open()
    for text in pages_text:
        page = pdf.new_page(width=595, height=842)
        if text:
            page.insert_text((72, 72), text, fontsize=12)
    data = pdf.tobytes()
    pdf.close()
    return data


def build_encrypted_pdf():
    """Tạo tệp PDF có mật khẩu để kiểm tra cơ chế từ chối."""
    pdf = pymupdf.open()
    page = pdf.new_page()
    page.insert_text((72, 72), "Noi dung bao mat")
    data = pdf.tobytes(
        encryption=pymupdf.PDF_ENCRYPT_AES_256,
        owner_pw="owner123",
        user_pw="user123",
    )
    pdf.close()
    return data


def build_sample_image(fmt="PNG", color=(46, 123, 230)):
    """Tạo ảnh PNG hoặc JPEG hợp lệ trong bộ nhớ."""
    img = Image.new("RGB", (200, 120), color=color)
    buf = BytesIO()
    img.save(buf, format=fmt)
    return buf.getvalue()


def build_minimal_docx():
    """Tạo cấu trúc tệp .docx hợp lệ tối thiểu trong bộ nhớ."""
    buf = BytesIO()
    with ZipFile(buf, "w") as archive:
        archive.writestr("[Content_Types].xml", "<Types></Types>")
        archive.writestr("word/document.xml", "<w:document><w:body/></w:document>")
    return buf.getvalue()


class DocConvertTestCase(unittest.TestCase):
    """Kiểm thử các API chuyển đổi tài liệu, xác thực dữ liệu và tài khoản."""

    def setUp(self):
        docconvert_app.app.config["TESTING"] = True
        self.client = docconvert_app.app.test_client()

    def test_01_home_page_renders(self):
        res = self.client.get("/")
        self.assertEqual(res.status_code, 200)
        html = res.get_data(as_text=True)
        self.assertIn("DocConvert", html)
        self.assertIn("Chuyển đổi PDF sang Word", html)

    def test_02_health_endpoint(self):
        res = self.client.get("/api/health")
        self.assertEqual(res.status_code, 200)
        data = res.get_json()
        self.assertEqual(data["status"], "ok")
        self.assertEqual(
            data["features"],
            ["pdf-to-word", "word-to-pdf", "pdf-to-jpg", "jpg-to-pdf"],
        )

    def test_03_reject_invalid_mode_and_missing_file(self):
        res_mode = self.client.post("/api/convert", data={"mode": "unknown-mode"})
        self.assertEqual(res_mode.status_code, 400)

        res_missing = self.client.post("/api/convert", data={"mode": "pdf-to-word"})
        self.assertEqual(res_missing.status_code, 400)

    def test_04_reject_wrong_extension_and_fake_pdf(self):
        res_ext = self.client.post(
            "/api/convert",
            data={"mode": "pdf-to-word", "file": (BytesIO(b"abc"), "note.txt")},
            content_type="multipart/form-data",
        )
        self.assertEqual(res_ext.status_code, 400)

        res_fake = self.client.post(
            "/api/convert",
            data={"mode": "pdf-to-word", "file": (BytesIO(b"not-a-pdf"), "fake.pdf")},
            content_type="multipart/form-data",
        )
        self.assertEqual(res_fake.status_code, 400)

    def test_05_reject_password_and_scanned_pdf(self):
        enc_pdf = build_encrypted_pdf()
        res_enc = self.client.post(
            "/api/convert",
            data={"mode": "pdf-to-word", "file": (BytesIO(enc_pdf), "secret.pdf")},
            content_type="multipart/form-data",
        )
        self.assertEqual(res_enc.status_code, 422)
        self.assertIn("mật khẩu", res_enc.get_json()["error"])

        blank_pdf = build_sample_pdf([""])
        res_scan = self.client.post(
            "/api/convert",
            data={"mode": "pdf-to-word", "file": (BytesIO(blank_pdf), "scan.pdf")},
            content_type="multipart/form-data",
        )
        self.assertEqual(res_scan.status_code, 422)
        self.assertIn("OCR", res_scan.get_json()["error"])

    def test_06_pdf_to_word_success(self):
        sample_pdf = build_sample_pdf(["DocConvert Automated Test 2026"])
        res = self.client.post(
            "/api/convert",
            data={"mode": "pdf-to-word", "file": (BytesIO(sample_pdf), "tai_lieu.pdf")},
            content_type="multipart/form-data",
        )
        self.assertEqual(res.status_code, 200)
        self.assertIn(
            "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            res.content_type,
        )
        # Tệp .docx hợp lệ luôn bắt đầu bằng chữ ký ZIP "PK"
        self.assertTrue(res.data.startswith(b"PK"))

    def test_07_pdf_to_jpg_single_and_multi_page(self):
        # 1 trang -> trả về trực tiếp file ảnh JPEG
        one_page_pdf = build_sample_pdf(["Trang 1"])
        res_single = self.client.post(
            "/api/convert",
            data={"mode": "pdf-to-jpg", "file": (BytesIO(one_page_pdf), "mot_trang.pdf")},
            content_type="multipart/form-data",
        )
        self.assertEqual(res_single.status_code, 200)
        self.assertEqual(res_single.mimetype, "image/jpeg")
        self.assertTrue(res_single.data.startswith(b"\xff\xd8\xff"))

        # 2 trang -> đóng gói thành file ZIP chứa 2 ảnh JPG
        two_page_pdf = build_sample_pdf(["Trang 1", "Trang 2"])
        res_multi = self.client.post(
            "/api/convert",
            data={"mode": "pdf-to-jpg", "file": (BytesIO(two_page_pdf), "hai_trang.pdf")},
            content_type="multipart/form-data",
        )
        self.assertEqual(res_multi.status_code, 200)
        self.assertEqual(res_multi.mimetype, "application/zip")
        with ZipFile(BytesIO(res_multi.data)) as archive:
            names = archive.namelist()
            self.assertEqual(len(names), 2)
            self.assertTrue(all(name.endswith(".jpg") for name in names))

    def test_08_jpg_to_pdf_merge_and_reject_fake_html_image(self):
        img1 = build_sample_image("PNG", (244, 67, 62))
        img2 = build_sample_image("JPEG", (46, 123, 230))
        res_ok = self.client.post(
            "/api/convert",
            data={
                "mode": "jpg-to-pdf",
                "files": [
                    (BytesIO(img1), "trang_1.png"),
                    (BytesIO(img2), "trang_2.jpg"),
                ],
            },
            content_type="multipart/form-data",
        )
        self.assertEqual(res_ok.status_code, 200)
        self.assertEqual(res_ok.mimetype, "application/pdf")
        with pymupdf.open(stream=res_ok.data, filetype="pdf") as merged:
            self.assertEqual(merged.page_count, 2)

        # Chặn tệp HTML lưu nhầm đuôi .jpg
        fake_html = b"<!DOCTYPE html><html><body>Access Denied</body></html>"
        res_html = self.client.post(
            "/api/convert",
            data={"mode": "jpg-to-pdf", "files": [(BytesIO(fake_html), "fake.jpg")]},
            content_type="multipart/form-data",
        )
        self.assertEqual(res_html.status_code, 422)
        self.assertIn("HTML", res_html.get_json()["error"])

    @patch("App.subprocess.run")
    @patch("App.find_libreoffice", return_value="soffice")
    def test_09_word_to_pdf_with_mocked_libreoffice(self, _mock_lo, mock_run):
        def fake_soffice(command, **_kwargs):
            out_dir = Path(command[command.index("--outdir") + 1])
            (out_dir / "input.pdf").write_bytes(build_sample_pdf(["Converted from DOCX"]))
            completed = MagicMock()
            completed.returncode = 0
            completed.stderr = ""
            return completed

        mock_run.side_effect = fake_soffice
        docx_bytes = build_minimal_docx()
        res = self.client.post(
            "/api/convert",
            data={"mode": "word-to-pdf", "file": (BytesIO(docx_bytes), "bao_cao.docx")},
            content_type="multipart/form-data",
        )
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.mimetype, "application/pdf")
        self.assertTrue(res.data.startswith(b"%PDF-"))

    @patch("App.get_db_connection")
    def test_10_register_login_and_logout_flow(self, mock_get_db):
        mock_conn = MagicMock()
        mock_cursor = MagicMock()
        mock_conn.__enter__.return_value = mock_conn
        mock_conn.cursor.return_value = mock_cursor
        mock_get_db.return_value = mock_conn

        # 1. Đăng ký tài khoản mới
        mock_cursor.fetchone.side_effect = [None, (7,)]
        res_reg = self.client.post(
            "/api/register",
            json={
                "full_name": "Nguyễn Văn A",
                "email": "sv.stu@example.com",
                "password": "password123",
            },
        )
        self.assertEqual(res_reg.status_code, 201)
        self.assertEqual(res_reg.get_json()["user"]["id"], 7)

        # 2. Đăng xuất
        res_out = self.client.post("/api/logout")
        self.assertEqual(res_out.status_code, 200)

        # 3. Đăng nhập lại
        pw_hash = generate_password_hash("password123")
        mock_cursor.fetchone.side_effect = [(7, "Nguyễn Văn A", "sv.stu@example.com", pw_hash)]
        res_in = self.client.post(
            "/api/login",
            json={"email": "sv.stu@example.com", "password": "password123"},
        )
        self.assertEqual(res_in.status_code, 200)
        self.assertEqual(res_in.get_json()["user"]["full_name"], "Nguyễn Văn A")

    @patch("App.get_db_connection")
    def test_11_history_get_and_delete(self, mock_get_db):
        mock_conn = MagicMock()
        mock_cursor = MagicMock()
        mock_conn.__enter__.return_value = mock_conn
        mock_conn.cursor.return_value = mock_cursor
        mock_get_db.return_value = mock_conn

        with self.client.session_transaction() as sess:
            sess["user_id"] = 7

        mock_cursor.fetchall.return_value = [
            (
                12,
                "jpg-to-pdf",
                "anh_bia.jpg",
                "anh_bia.pdf",
                204800,
                "success",
                datetime(2026, 12, 7, 14, 30),
            )
        ]
        res_list = self.client.get("/api/history")
        self.assertEqual(res_list.status_code, 200)
        history = res_list.get_json()["history"]
        self.assertEqual(len(history), 1)
        self.assertEqual(history[0]["original_filename"], "anh_bia.jpg")

        res_del = self.client.delete("/api/history")
        self.assertEqual(res_del.status_code, 200)


if __name__ == "__main__":
    unittest.main(verbosity=2)