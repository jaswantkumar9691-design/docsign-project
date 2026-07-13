import os
import shutil

from fastapi import UploadFile

from app.config import settings

ALLOWED_CONTENT_TYPES = {"application/pdf"}
MAX_UPLOAD_BYTES = settings.MAX_UPLOAD_MB * 1024 * 1024


def ensure_dirs() -> None:
    os.makedirs(settings.UPLOAD_DIR, exist_ok=True)
    os.makedirs(settings.SIGNED_DIR, exist_ok=True)


def validate_pdf_upload(file: UploadFile) -> None:
    if file.content_type not in ALLOWED_CONTENT_TYPES and not file.filename.lower().endswith(".pdf"):
        raise ValueError("Only PDF files are accepted.")


def save_upload(file: UploadFile, document_id: int) -> str:
    """Streams the upload to disk in chunks, enforcing the size limit, and
    returns the path it was saved to."""
    ensure_dirs()
    doc_dir = os.path.join(settings.UPLOAD_DIR, str(document_id))
    os.makedirs(doc_dir, exist_ok=True)
    dest_path = os.path.join(doc_dir, "original.pdf")

    size = 0
    with open(dest_path, "wb") as out:
        while chunk := file.file.read(1024 * 1024):
            size += len(chunk)
            if size > MAX_UPLOAD_BYTES:
                out.close()
                os.remove(dest_path)
                raise ValueError(f"File exceeds the {settings.MAX_UPLOAD_MB}MB limit.")
            out.write(chunk)

    return dest_path


def signed_output_path(document_id: int) -> str:
    ensure_dirs()
    doc_dir = os.path.join(settings.SIGNED_DIR, str(document_id))
    os.makedirs(doc_dir, exist_ok=True)
    return os.path.join(doc_dir, "signed.pdf")


def delete_document_files(document_id: int) -> None:
    for base_dir in (settings.UPLOAD_DIR, settings.SIGNED_DIR):
        doc_dir = os.path.join(base_dir, str(document_id))
        if os.path.isdir(doc_dir):
            shutil.rmtree(doc_dir, ignore_errors=True)
