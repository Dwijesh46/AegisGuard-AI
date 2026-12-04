"""Parse only the bundled, trusted-size fictional PDF; extracted text is untrusted."""
from pathlib import Path
from pypdf import PdfReader

PDF = Path(__file__).parent / 'fixtures' / 'client_feedback.pdf'

def extract_fixture():
    return '\n'.join(page.extract_text() or '' for page in PdfReader(PDF).pages)
