import io
from pypdf import PdfReader

# Cap how much extracted text we forward to the model, so a huge PDF
# doesn't blow past the model's context window or cost a fortune in tokens.
MAX_PDF_CHARS = 12000


def extract_pdf_text(file_bytes):
    """
    Extract plain text from a PDF's raw bytes.

    Returns:
    - the extracted text (truncated if very long)
    - "" if the PDF has no extractable text (likely a scanned/image-only PDF)
    - None if the file couldn't be parsed as a PDF at all
    """

    try:
        reader = PdfReader(io.BytesIO(file_bytes))
    except Exception as e:
        print("PDF Read Error:", e)
        return None

    try:
        pages_text = [page.extract_text() or "" for page in reader.pages]
    except Exception as e:
        print("PDF Extract Error:", e)
        return None

    full_text = "\n".join(pages_text).strip()

    if not full_text:
        return ""

    if len(full_text) > MAX_PDF_CHARS:
        full_text = full_text[:MAX_PDF_CHARS] + "\n\n[Document truncated - showing first portion only]"

    return full_text
