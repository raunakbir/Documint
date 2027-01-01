"""DocuMint Windows Local-First Desktop App (100% Offline, Zero Server/Cloud)."""
import sys
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "web"))
from pdf_engine import (  # noqa: E402
    convert_to_pdf,
    edit_pdf,
    merge_pdfs,
    pdf_to_images_zip,
    pdf_to_pptx,
    pdf_to_word,
)


class DocuMintDesktop(tk.Tk):
    def __init__(self) -> None:
        super().__init__()
        self.title("DocuMint Local — 100% Offline PDF Suite")
        self.geometry("520x400")
        self.configure(bg="#f8fafc")

        tk.Label(
            self,
            text="DocuMint Local (Windows)",
            font=("Segoe UI", 16, "bold"),
            fg="#047857",
            bg="#f8fafc",
        ).pack(pady=(16, 4))

        tk.Label(
            self,
            text="All documents are processed & stored locally. Zero server uploads.",
            font=("Segoe UI", 9),
            fg="#475569",
            bg="#f8fafc",
        ).pack(pady=(0, 16))

        buttons = [
            ("Merge PDFs", self.do_merge),
            ("Add Text to PDF", self.do_add_text),
            ("Convert Image/Text to PDF", self.do_to_pdf),
            ("Convert PDF to Word (.docx)", self.do_to_word),
            ("Convert PDF to PowerPoint (.pptx)", self.do_to_pptx),
            ("Convert PDF to Images (.zip)", self.do_to_images),
        ]
        for label, cmd in buttons:
            tk.Button(
                self,
                text=label,
                command=cmd,
                width=34,
                pady=6,
                bg="#10b981",
                fg="white",
                font=("Segoe UI", 10, "bold"),
                relief="flat",
            ).pack(pady=5)

    def do_merge(self) -> None:
        files = filedialog.askopenfilenames(title="Select PDFs to Merge", filetypes=[("PDF", "*.pdf")])
        if len(files) < 2:
            return
        out = filedialog.asksaveasfilename(defaultextension=".pdf", filetypes=[("PDF", "*.pdf")])
        if out:
            merge_pdfs(list(files), out)
            messagebox.showinfo("DocuMint", f"Merged locally to:\n{out}")

    def do_add_text(self) -> None:
        src = filedialog.askopenfilename(title="Select PDF", filetypes=[("PDF", "*.pdf")])
        if not src:
            return
        out = filedialog.asksaveasfilename(defaultextension=".pdf", filetypes=[("PDF", "*.pdf")])
        if out:
            edit_pdf(src, out, add_text="Edited locally with DocuMint")
            messagebox.showinfo("DocuMint", f"Saved locally to:\n{out}")

    def do_to_pdf(self) -> None:
        src = filedialog.askopenfilename(title="Select Image or Text File")
        if not src:
            return
        out = filedialog.asksaveasfilename(defaultextension=".pdf", filetypes=[("PDF", "*.pdf")])
        if out:
            convert_to_pdf(src, out)
            messagebox.showinfo("DocuMint", f"Converted locally to:\n{out}")

    def do_to_word(self) -> None:
        src = filedialog.askopenfilename(title="Select PDF", filetypes=[("PDF", "*.pdf")])
        if not src:
            return
        out = filedialog.asksaveasfilename(defaultextension=".docx", filetypes=[("Word", "*.docx")])
        if out:
            pdf_to_word(src, out)
            messagebox.showinfo("DocuMint", f"Converted locally to:\n{out}")

    def do_to_pptx(self) -> None:
        src = filedialog.askopenfilename(title="Select PDF", filetypes=[("PDF", "*.pdf")])
        if not src:
            return
        out = filedialog.asksaveasfilename(defaultextension=".pptx", filetypes=[("PowerPoint", "*.pptx")])
        if out:
            pdf_to_pptx(src, out)
            messagebox.showinfo("DocuMint", f"Converted locally to:\n{out}")

    def do_to_images(self) -> None:
        src = filedialog.askopenfilename(title="Select PDF", filetypes=[("PDF", "*.pdf")])
        if not src:
            return
        out = filedialog.asksaveasfilename(defaultextension=".zip", filetypes=[("ZIP", "*.zip")])
        if out:
            pdf_to_images_zip(src, out)
            messagebox.showinfo("DocuMint", f"Exported images locally to:\n{out}")


if __name__ == "__main__":
    DocuMintDesktop().mainloop()
