import base64
import io
import os
import zipfile
from pathlib import Path
from typing import List, Optional

import fitz  # PyMuPDF
from pdf2docx import Converter
from PIL import Image
from pptx import Presentation
from pptx.util import Inches


def merge_pdfs(pdf_paths: List[str], output_path: str) -> str:
    """Merge multiple PDF files into a single PDF."""
    merged = fitz.open()
    try:
        for path in pdf_paths:
            with fitz.open(path) as doc:
                merged.insert_pdf(doc)
        merged.save(output_path)
    finally:
        merged.close()
    return output_path


def edit_pdf(
    pdf_path: str,
    output_path: str,
    page_num: int = 0,
    add_text: Optional[str] = None,
    text_x: float = 72.0,
    text_y: float = 72.0,
    font_size: float = 14.0,
    find_text: Optional[str] = None,
    replace_text: Optional[str] = None,
    image_path: Optional[str] = None,
    img_x: float = 72.0,
    img_y: float = 150.0,
    img_w: float = 150.0,
    img_h: float = 100.0,
    signature_data_url: Optional[str] = None,
    sig_x: float = 72.0,
    sig_y: float = 650.0,
    sig_w: float = 180.0,
    sig_h: float = 60.0,
) -> str:
    """Edit a PDF: add text, find/replace text, insert image, and/or add signature."""
    doc = fitz.open(pdf_path)
    try:
        if page_num < 0 or page_num >= len(doc):
            page_num = 0
        page = doc[page_num]

        if find_text and replace_text is not None:
            areas = page.search_for(find_text)
            for rect in areas:
                page.add_redact_annot(rect, text=replace_text, fontsize=font_size, fill=(1, 1, 1))
            if areas:
                page.apply_redactions()

        if add_text:
            page.insert_text(
                fitz.Point(text_x, text_y),
                add_text,
                fontsize=font_size,
                color=(0.05, 0.05, 0.05),
            )

        if image_path and os.path.exists(image_path):
            rect = fitz.Rect(img_x, img_y, img_x + img_w, img_y + img_h)
            page.insert_image(rect, filename=image_path)

        if signature_data_url and "," in signature_data_url:
            _, b64 = signature_data_url.split(",", 1)
            sig_bytes = base64.b64decode(b64)
            rect = fitz.Rect(sig_x, sig_y, sig_x + sig_w, sig_y + sig_h)
            page.insert_image(rect, stream=sig_bytes)

        doc.save(output_path)
    finally:
        doc.close()
    return output_path


def convert_to_pdf(input_path: str, output_path: str) -> str:
    """Convert an image, text file, or supported document into a PDF."""
    ext = Path(input_path).suffix.lower()
    if ext in {".png", ".jpg", ".jpeg", ".webp", ".bmp", ".tiff"}:
        with Image.open(input_path) as img:
            rgb = img.convert("RGB")
            rgb.save(output_path, "PDF", resolution=150.0)
        return output_path

    if ext in {".txt", ".md", ".csv", ".log"}:
        doc = fitz.open()
        page = doc.new_page()
        with open(input_path, "r", encoding="utf-8", errors="replace") as f:
            text = f.read()
        page.insert_textbox(fitz.Rect(50, 50, 545, 792), text, fontsize=11)
        doc.save(output_path)
        doc.close()
        return output_path

    # Fallback: try opening with PyMuPDF (supports XPS, EPUB, SVG, etc.)
    with fitz.open(input_path) as src:
        pdf_bytes = src.convert_to_pdf()
        with open(output_path, "wb") as f:
            f.write(pdf_bytes)
    return output_path


def pdf_to_word(pdf_path: str, output_path: str) -> str:
    """Convert a PDF file to a Word (.docx) document."""
    cv = Converter(pdf_path)
    try:
        cv.convert(output_path)
    finally:
        cv.close()
    return output_path


def pdf_to_pptx(pdf_path: str, output_path: str) -> str:
    """Convert each page of a PDF into a slide in a PowerPoint (.pptx) presentation."""
    prs = Presentation()
    prs.slide_width = Inches(13.333)
    prs.slide_height = Inches(7.5)
    blank_layout = prs.slide_layouts[6]

    with fitz.open(pdf_path) as doc:
        for page in doc:
            pix = page.get_pixmap(dpi=150)
            img_stream = io.BytesIO(pix.tobytes("png"))
            slide = prs.slides.add_slide(blank_layout)
            slide.shapes.add_picture(img_stream, Inches(0), Inches(0), width=prs.slide_width, height=prs.slide_height)

    prs.save(output_path)
    return output_path


def pdf_to_images_zip(pdf_path: str, output_zip_path: str, fmt: str = "png") -> str:
    """Render every page of a PDF to images and bundle them into a ZIP archive."""
    with fitz.open(pdf_path) as doc, zipfile.ZipFile(output_zip_path, "w", zipfile.ZIP_DEFLATED) as zf:
        for idx, page in enumerate(doc, start=1):
            pix = page.get_pixmap(dpi=150)
            img_bytes = pix.tobytes(fmt)
            zf.writestr(f"page_{idx:03d}.{fmt}", img_bytes)
    return output_zip_path
