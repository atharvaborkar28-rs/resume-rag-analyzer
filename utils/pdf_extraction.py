from pypdf import PdfReader

def extract_text(pdf_file):
    reader = PdfReader(pdf_file)
    text_parts = []

    for page in reader.pages:
        page_text = page.extract_text() or ""
        text_parts.append(page_text)

    text = "\n".join(text_parts).strip()

    # Empty extracted text usually indicates a scanned/image-only PDF.
    return text
