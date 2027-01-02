import json
import os
import shutil
import sqlite3
import uuid
from pathlib import Path
from typing import List, Optional

from fastapi import Depends, FastAPI, File, Form, HTTPException, Request, Response, UploadFile
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from itsdangerous import BadSignature, URLSafeSerializer
from passlib.context import CryptContext

from pdf_engine import (
    convert_to_pdf,
    edit_pdf,
    merge_pdfs,
    pdf_to_images_zip,
    pdf_to_pptx,
    pdf_to_word,
)

BASE_DIR = Path(__file__).resolve().parent
ROOT_DIR = BASE_DIR.parent
STORAGE_DIR = BASE_DIR / "storage"
TEMP_DIR = BASE_DIR / "temp"
DB_PATH = BASE_DIR / "documint.db"
CONFIG_PATH = ROOT_DIR / "config.json"

STORAGE_DIR.mkdir(parents=True, exist_ok=True)
TEMP_DIR.mkdir(parents=True, exist_ok=True)

SECRET_KEY = os.environ.get("DOCUMINT_SECRET", "documint-local-dev-secret-change-in-prod")
serializer = URLSafeSerializer(SECRET_KEY, salt="documint-session")
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

app = FastAPI(title="DocuMint — PDF Editor, Converter & Signer", version="1.0.0")
app.mount("/static", StaticFiles(directory=str(BASE_DIR / "static")), name="static")


def init_db() -> None:
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                email TEXT UNIQUE NOT NULL,
                password_hash TEXT NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS files (
                id TEXT PRIMARY KEY,
                owner_email TEXT,
                filename TEXT NOT NULL,
                filepath TEXT NOT NULL,
                kept INTEGER DEFAULT 0,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
            """
        )
        conn.commit()


init_db()


def load_config() -> dict:
    if CONFIG_PATH.exists():
        return json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
    return {"app_name": "DocuMint", "donations": {"upi_id": "your-upi@okaxis", "enabled": True}}


def get_current_user(request: Request) -> Optional[str]:
    token = request.cookies.get("documint_session")
    if not token:
        return None
    try:
        data = serializer.loads(token)
        return data.get("email")
    except BadSignature:
        return None


def register_output_file(filepath: Path, filename: str, owner_email: Optional[str]) -> str:
    file_id = uuid.uuid4().hex[:12]
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute(
            "INSERT INTO files (id, owner_email, filename, filepath, kept) VALUES (?, ?, ?, ?, 0)",
            (file_id, owner_email, filename, str(filepath)),
        )
        conn.commit()
    return file_id


@app.get("/", response_class=HTMLResponse)
async def home():
    html_path = BASE_DIR / "templates" / "index.html"
    return HTMLResponse(content=html_path.read_text(encoding="utf-8"))


@app.get("/robots.txt")
async def robots():
    return FileResponse(BASE_DIR / "static" / "robots.txt", media_type="text/plain")


@app.get("/sitemap.xml")
async def sitemap():
    return FileResponse(BASE_DIR / "static" / "sitemap.xml", media_type="application/xml")


@app.get("/api/config/donations")
async def get_donations():
    return load_config().get("donations", {})


@app.post("/api/auth/register")
async def register(response: Response, email: str = Form(...), password: str = Form(...)):
    email = email.strip().lower()
    if not email or len(password) < 6:
        raise HTTPException(status_code=400, detail="Valid email and password (min 6 chars) required.")
    pw_hash = pwd_context.hash(password)
    try:
        with sqlite3.connect(DB_PATH) as conn:
            conn.execute("INSERT INTO users (email, password_hash) VALUES (?, ?)", (email, pw_hash))
            conn.commit()
    except sqlite3.IntegrityError:
        raise HTTPException(status_code=409, detail="Email already registered.")
    token = serializer.dumps({"email": email})
    response.set_cookie("documint_session", token, httponly=True, samesite="lax")
    return {"status": "ok", "email": email}


@app.post("/api/auth/login")
async def login(response: Response, email: str = Form(...), password: str = Form(...)):
    email = email.strip().lower()
    with sqlite3.connect(DB_PATH) as conn:
        row = conn.execute("SELECT password_hash FROM users WHERE email = ?", (email,)).fetchone()
    if not row or not pwd_context.verify(password, row[0]):
        raise HTTPException(status_code=401, detail="Invalid email or password.")
    token = serializer.dumps({"email": email})
    response.set_cookie("documint_session", token, httponly=True, samesite="lax")
    return {"status": "ok", "email": email}


@app.post("/api/auth/logout")
async def logout(response: Response):
    response.delete_cookie("documint_session")
    return {"status": "ok"}


@app.get("/api/auth/me")
async def me(user: Optional[str] = Depends(get_current_user)):
    return {"email": user}


async def _save_upload(upload: UploadFile, dest_dir: Path) -> Path:
    safe_name = f"{uuid.uuid4().hex[:8]}_{Path(upload.filename or 'file').name}"
    dest = dest_dir / safe_name
    with open(dest, "wb") as f:
        shutil.copyfileobj(upload.file, f)
    return dest


@app.post("/api/merge")
async def api_merge(
    files: List[UploadFile] = File(...),
    user: Optional[str] = Depends(get_current_user),
):
    if len(files) < 2:
        raise HTTPException(status_code=400, detail="Please upload at least 2 PDF files to merge.")
    saved = [str(await _save_upload(f, TEMP_DIR)) for f in files]
    out_name = f"merged_{uuid.uuid4().hex[:6]}.pdf"
    out_path = STORAGE_DIR / out_name
    merge_pdfs(saved, str(out_path))
    for p in saved:
        Path(p).unlink(missing_ok=True)
    file_id = register_output_file(out_path, out_name, user)
    return {"file_id": file_id, "filename": out_name}


@app.post("/api/edit")
async def api_edit(
    file: UploadFile = File(...),
    page_num: int = Form(0),
    add_text: Optional[str] = Form(None),
    text_x: float = Form(72.0),
    text_y: float = Form(72.0),
    font_size: float = Form(14.0),
    find_text: Optional[str] = Form(None),
    replace_text: Optional[str] = Form(None),
    image: Optional[UploadFile] = File(None),
    signature_data_url: Optional[str] = Form(None),
    user: Optional[str] = Depends(get_current_user),
):
    src_path = await _save_upload(file, TEMP_DIR)
    img_path = await _save_upload(image, TEMP_DIR) if image and image.filename else None
    out_name = f"edited_{Path(file.filename or 'doc.pdf').stem}.pdf"
    out_path = STORAGE_DIR / f"{uuid.uuid4().hex[:6]}_{out_name}"
    edit_pdf(
        str(src_path),
        str(out_path),
        page_num=page_num,
        add_text=add_text,
        text_x=text_x,
        text_y=text_y,
        font_size=font_size,
        find_text=find_text,
        replace_text=replace_text,
        image_path=str(img_path) if img_path else None,
        signature_data_url=signature_data_url,
    )
    src_path.unlink(missing_ok=True)
    if img_path:
        img_path.unlink(missing_ok=True)
    file_id = register_output_file(out_path, out_name, user)
    return {"file_id": file_id, "filename": out_name}


@app.post("/api/to-pdf")
async def api_to_pdf(
    file: UploadFile = File(...),
    user: Optional[str] = Depends(get_current_user),
):
    src_path = await _save_upload(file, TEMP_DIR)
    out_name = f"{Path(file.filename or 'document').stem}.pdf"
    out_path = STORAGE_DIR / f"{uuid.uuid4().hex[:6]}_{out_name}"
    convert_to_pdf(str(src_path), str(out_path))
    src_path.unlink(missing_ok=True)
    file_id = register_output_file(out_path, out_name, user)
    return {"file_id": file_id, "filename": out_name}


@app.post("/api/pdf-to-word")
async def api_pdf_to_word(
    file: UploadFile = File(...),
    user: Optional[str] = Depends(get_current_user),
):
    src_path = await _save_upload(file, TEMP_DIR)
    out_name = f"{Path(file.filename or 'document').stem}.docx"
    out_path = STORAGE_DIR / f"{uuid.uuid4().hex[:6]}_{out_name}"
    pdf_to_word(str(src_path), str(out_path))
    src_path.unlink(missing_ok=True)
    file_id = register_output_file(out_path, out_name, user)
    return {"file_id": file_id, "filename": out_name}


@app.post("/api/pdf-to-pptx")
async def api_pdf_to_pptx(
    file: UploadFile = File(...),
    user: Optional[str] = Depends(get_current_user),
):
    src_path = await _save_upload(file, TEMP_DIR)
    out_name = f"{Path(file.filename or 'presentation').stem}.pptx"
    out_path = STORAGE_DIR / f"{uuid.uuid4().hex[:6]}_{out_name}"
    pdf_to_pptx(str(src_path), str(out_path))
    src_path.unlink(missing_ok=True)
    file_id = register_output_file(out_path, out_name, user)
    return {"file_id": file_id, "filename": out_name}


@app.post("/api/pdf-to-images")
async def api_pdf_to_images(
    file: UploadFile = File(...),
    fmt: str = Form("png"),
    user: Optional[str] = Depends(get_current_user),
):
    src_path = await _save_upload(file, TEMP_DIR)
    out_name = f"{Path(file.filename or 'pages').stem}_images.zip"
    out_path = STORAGE_DIR / f"{uuid.uuid4().hex[:6]}_{out_name}"
    pdf_to_images_zip(str(src_path), str(out_path), fmt=fmt)
    src_path.unlink(missing_ok=True)
    file_id = register_output_file(out_path, out_name, user)
    return {"file_id": file_id, "filename": out_name}


@app.get("/api/download/{file_id}")
async def download_file(file_id: str):
    with sqlite3.connect(DB_PATH) as conn:
        row = conn.execute("SELECT filename, filepath FROM files WHERE id = ?", (file_id,)).fetchone()
    if not row or not Path(row[1]).exists():
        raise HTTPException(status_code=404, detail="File not found or already deleted.")
    return FileResponse(row[1], filename=row[0])


APP_BUNDLES = {
    "windows": ("DocuMint-Windows.zip", BASE_DIR / "static" / "downloads" / "DocuMint-Windows.zip"),
    "android": ("DocuMint-Android.zip", BASE_DIR / "static" / "downloads" / "DocuMint-Android.zip"),
    "macos": ("DocuMint-macOS.zip", BASE_DIR / "static" / "downloads" / "DocuMint-macOS.zip"),
}


@app.get("/api/apps/download/{platform}")
async def download_app(platform: str):
    entry = APP_BUNDLES.get(platform.lower())
    if not entry or not entry[1].exists():
        raise HTTPException(status_code=404, detail="App bundle not found.")
    return FileResponse(entry[1], filename=entry[0])


@app.post("/api/storage/keep/{file_id}")
async def keep_file(file_id: str, user: Optional[str] = Depends(get_current_user)):
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute("UPDATE files SET kept = 1, owner_email = COALESCE(owner_email, ?) WHERE id = ?", (user, file_id))
        conn.commit()
    return {"status": "kept", "file_id": file_id}


@app.delete("/api/storage/delete/{file_id}")
async def delete_file(file_id: str):
    with sqlite3.connect(DB_PATH) as conn:
        row = conn.execute("SELECT filepath FROM files WHERE id = ?", (file_id,)).fetchone()
        if row:
            Path(row[0]).unlink(missing_ok=True)
            conn.execute("DELETE FROM files WHERE id = ?", (file_id,))
            conn.commit()
    return {"status": "deleted", "file_id": file_id}


@app.get("/api/storage/list")
async def list_storage(user: Optional[str] = Depends(get_current_user)):
    if not user:
        return {"files": []}
    with sqlite3.connect(DB_PATH) as conn:
        rows = conn.execute(
            "SELECT id, filename, created_at FROM files WHERE owner_email = ? AND kept = 1 ORDER BY created_at DESC",
            (user,),
        ).fetchall()
    return {"files": [{"id": r[0], "filename": r[1], "created_at": r[2]} for r in rows]}
