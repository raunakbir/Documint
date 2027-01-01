import io
import sys
from pathlib import Path

import fitz
from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "web"))
from app import app  # noqa: E402

client = TestClient(app)


def _make_pdf_bytes(text: str = "Hello DocuMint") -> bytes:
    doc = fitz.open()
    page = doc.new_page()
    page.insert_text((72, 72), text)
    data = doc.tobytes()
    doc.close()
    return data


def test_seo_and_logo():
    r = client.get("/")
    assert r.status_code == 200
    assert "DocuMint" in r.text
    assert "application/ld+json" in r.text
    assert client.get("/robots.txt").status_code == 200
    assert client.get("/sitemap.xml").status_code == 200
    assert client.get("/static/logo.svg").status_code == 200


def test_donations_config():
    r = client.get("/api/config/donations")
    assert r.status_code == 200
    assert "upi_id" in r.json()


def test_auth_merge_edit_convert_and_storage():
    # Register & login
    r = client.post("/api/auth/register", data={"email": "test@documint.app", "password": "password123"})
    assert r.status_code in (200, 409)
    r = client.post("/api/auth/login", data={"email": "test@documint.app", "password": "password123"})
    assert r.status_code == 200

    pdf1 = _make_pdf_bytes("Page One")
    pdf2 = _make_pdf_bytes("Page Two")

    # Merge
    r = client.post(
        "/api/merge",
        files=[
            ("files", ("a.pdf", io.BytesIO(pdf1), "application/pdf")),
            ("files", ("b.pdf", io.BytesIO(pdf2), "application/pdf")),
        ],
    )
    assert r.status_code == 200
    fid = r.json()["file_id"]
    assert client.get(f"/api/download/{fid}").status_code == 200

    # Keep & Delete
    assert client.post(f"/api/storage/keep/{fid}").status_code == 200
    listed = client.get("/api/storage/list").json()["files"]
    assert any(f["id"] == fid for f in listed)
    assert client.delete(f"/api/storage/delete/{fid}").status_code == 200

    # Edit
    r = client.post(
        "/api/edit",
        files={"file": ("a.pdf", io.BytesIO(pdf1), "application/pdf")},
        data={"add_text": "Signed", "find_text": "Page One", "replace_text": "Page 1"},
    )
    assert r.status_code == 200

    # Text to PDF
    r = client.post(
        "/api/to-pdf",
        files={"file": ("note.txt", io.BytesIO(b"Hello from text"), "text/plain")},
    )
    assert r.status_code == 200

    # PDF to Word, PPTX, Images
    assert client.post("/api/pdf-to-word", files={"file": ("a.pdf", io.BytesIO(pdf1), "application/pdf")}).status_code == 200
    assert client.post("/api/pdf-to-pptx", files={"file": ("a.pdf", io.BytesIO(pdf1), "application/pdf")}).status_code == 200
    assert client.post("/api/pdf-to-images", files={"file": ("a.pdf", io.BytesIO(pdf1), "application/pdf")}).status_code == 200
