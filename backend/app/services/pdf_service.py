"""PDF inspection and page-by-page text extraction service powered by PyMuPDF."""

from pathlib import Path

import pymupdf


def inspect_pdf(file_path: Path) -> dict:
    """Read basic page count and document metadata from a PDF file."""
    with pymupdf.open(file_path) as doc:
        return {
            "filename": file_path.name,
            "page_count": doc.page_count,
            "metadata": doc.metadata or {},
        }


def extract_pdf_pages(file_path: Path) -> dict:
    """Extract text page by page from a PDF without fabricating missing text."""
    try:
        doc = pymupdf.open(file_path)
    except Exception as exc:
        return {
            "status": "failed",
            "page_count": None,
            "pages": [],
            "warning_message": None,
            "error_message": f"Unable to open PDF with PyMuPDF: {exc}",
        }

    try:
        if doc.needs_pass:
            return {
                "status": "failed",
                "page_count": doc.page_count,
                "pages": [],
                "warning_message": None,
                "error_message": (
                    "PDF is password-protected or encrypted. "
                    "Text extraction cannot proceed without decryption."
                ),
            }

        page_count = doc.page_count
        if page_count == 0:
            return {
                "status": "failed",
                "page_count": 0,
                "pages": [],
                "warning_message": None,
                "error_message": "PDF document contains 0 pages.",
            }

        pages = []
        pages_with_text = 0

        for page_number, page in enumerate(doc, start=1):
            text_content = page.get_text("text") or ""
            stripped = text_content.strip()
            has_text = bool(stripped)
            if has_text:
                pages_with_text += 1

            image_count = len(page.get_images(full=False))
            pages.append(
                {
                    "page_number": page_number,
                    "text_content": text_content,
                    "char_count": len(stripped),
                    "image_count": image_count,
                    "has_text": has_text,
                }
            )

        if pages_with_text == 0:
            return {
                "status": "scanned_no_text",
                "page_count": page_count,
                "pages": pages,
                "warning_message": (
                    f"No extractable text layer found across {page_count} page(s). "
                    "This PDF appears to be scanned or image-only; OCR is not enabled, "
                    "so no text was fabricated."
                ),
                "error_message": None,
            }

        warning_message = None
        if pages_with_text < page_count:
            blank_pages = page_count - pages_with_text
            warning_message = (
                f"{blank_pages} of {page_count} page(s) contain no extractable text "
                "(possibly scanned or image-only pages)."
            )

        return {
            "status": "extracted",
            "page_count": page_count,
            "pages": pages,
            "warning_message": warning_message,
            "error_message": None,
        }
    except Exception as exc:
        return {
            "status": "failed",
            "page_count": None,
            "pages": [],
            "warning_message": None,
            "error_message": f"PDF extraction error: {exc}",
        }
    finally:
        doc.close()
