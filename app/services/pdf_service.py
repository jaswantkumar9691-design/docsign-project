import base64
import hashlib
import re

import pymupdf

from app.models.signature import FieldType


def get_page_count(pdf_path: str) -> int:
    with pymupdf.open(pdf_path) as doc:
        return doc.page_count


def compute_sha256(file_path: str) -> str:
    sha256 = hashlib.sha256()
    with open(file_path, "rb") as f:
        for chunk in iter(lambda: f.read(8192), b""):
            sha256.update(chunk)
    return sha256.hexdigest()


def _decode_base64_image(value: str) -> bytes:
    """Accepts either a raw base64 string or a data URL like
    'data:image/png;base64,....' and returns raw image bytes."""
    match = re.match(r"^data:image/\w+;base64,(.+)$", value)
    b64 = match.group(1) if match else value
    return base64.b64decode(b64)


def embed_signatures(input_path: str, output_path: str, fields: list) -> None:
    """
    Burns every SignatureField into the PDF at its normalized (page-fraction)
    position, then saves a flattened, finalized copy. The original upload is
    left untouched; `output_path` becomes the immutable, signed document.

    fields: list of SignatureField ORM objects (or anything with the same
    attributes: page_number, x, y, width, height, field_type, value).
    """
    with pymupdf.open(input_path) as doc:
        for field in fields:
            if field.page_number < 0 or field.page_number >= doc.page_count:
                continue  # ignore stale references to a page that no longer exists
            page = doc[field.page_number]
            page_w, page_h = page.rect.width, page.rect.height

            # Convert normalized (0-1) fractions to absolute PDF points.
            x0 = field.x * page_w
            y0 = field.y * page_h
            box_w = field.width * page_w
            box_h = field.height * page_h
            rect = pymupdf.Rect(x0, y0, x0 + box_w, y0 + box_h)

            if field.field_type == FieldType.IMAGE:
                image_bytes = _decode_base64_image(field.value)
                page.insert_image(rect, stream=image_bytes, keep_proportion=True)
            else:
                # TEXT signature: fit the text inside the box, roughly
                # sized to the box height, in an italic "signature-ish" font.
                fontsize = max(8, min(box_h * 0.7, 28))
                page.insert_textbox(
                    rect,
                    field.value,
                    fontsize=fontsize,
                    fontname="helv",
                    color=(0.05, 0.05, 0.4),
                    align=0,
                )

        # garbage=4 + deflate compacts the file; this is also the point
        # at which the document becomes the immutable "signed" artifact.
        doc.save(output_path, garbage=4, deflate=True)
