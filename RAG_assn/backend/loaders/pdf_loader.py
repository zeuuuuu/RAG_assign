import re
from PyPDF2 import PdfReader
from typing import List, Tuple
import os

def extract_company_name(text: str) -> str:
    candidates = []

    patterns = [
        r"([A-Z][A-Za-z &]+General Insurance Company Limited)",
        r"([A-Z][A-Za-z &]+Insurance Company Limited)",
        r"Insurer\s*[:\-]?\s*([A-Z][A-Za-z &]+)",
        r"Issued by\s*[:\-]?\s*([A-Z][A-Za-z &]+)"
    ]

    for p in patterns:
        matches = re.findall(p, text)
        candidates.extend(matches)

    candidates = list(set(c.strip() for c in candidates))

    if candidates:
        return max(candidates, key=len)

    return "UNKNOWN_COMPANY"

def extract_text_with_pages(pdf_path: str) -> List[Tuple[str, int]]:
    reader = PdfReader(pdf_path)
    pages = []

    for i, page in enumerate(reader.pages, 1):
        text = page.extract_text()
        if text and text.strip():
            pages.append((text.strip(), i))

    return pages

def load_all_pdfs(pdf_folder: str) -> List[Tuple[str, str, int, str]]:
    """
    Returns:
    (text, company_name, filename, page_number)
    """
    documents = []

    for filename in os.listdir(pdf_folder):
        if not filename.lower().endswith(".pdf"):
            continue

        path = os.path.join(pdf_folder, filename)
        pages = extract_text_with_pages(path)

        if not pages:
            continue

        # Extract company from first page
        company_name = extract_company_name(pages[0][0])

        for text, page in pages:
            documents.append((text, company_name, filename, page))

    return documents
