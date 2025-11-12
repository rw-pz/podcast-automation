"""
PDF parsing and text extraction
"""
from pathlib import Path
from typing import Optional
import re

try:
    from PyPDF2 import PdfReader
except ImportError:
    from pypdf import PdfReader

from src.config import config
from src.io.arxiv_client import ArxivClient
from src.io.storage_local import Storage


class PDFParser:
    """Handles PDF downloading and text extraction"""

    def __init__(self):
        self.arxiv_client = ArxivClient(
            categories=config.ARXIV_CATEGORIES,
            batch_size=config.BATCH_SIZE
        )
        self.storage = Storage()

    def download_paper(self, paper: dict) -> Optional[Path]:
        """
        Download PDF for a paper

        Args:
            paper: Paper metadata with pdf_url

        Returns:
            Path to downloaded PDF or None
        """
        pdf_url = paper.get("pdf_url")
        if not pdf_url:
            print(f"No PDF URL for {paper['arxiv_id']}")
            return None

        pdf_path = config.DIST_DIR / f"{paper['arxiv_id']}.pdf"

        print(f"Downloading PDF from {pdf_url}...")
        success = self.arxiv_client.download_pdf(pdf_url, str(pdf_path))

        if success:
            print(f"Downloaded to {pdf_path}")
            return pdf_path
        else:
            print("Download failed")
            return None

    def extract_text(self, pdf_path: Path) -> str:
        """
        Extract text from PDF

        Args:
            pdf_path: Path to PDF file

        Returns:
            Extracted text
        """
        try:
            reader = PdfReader(str(pdf_path))
            text_parts = []

            for page in reader.pages:
                text = page.extract_text()
                if text:
                    text_parts.append(text)

            full_text = "\n\n".join(text_parts)

            # Clean up text
            full_text = self.clean_text(full_text)

            return full_text

        except Exception as e:
            print(f"Error extracting text from PDF: {e}")
            return ""

    def clean_text(self, text: str) -> str:
        """
        Clean extracted PDF text

        Args:
            text: Raw extracted text

        Returns:
            Cleaned text
        """
        # Remove excessive whitespace
        text = re.sub(r'\s+', ' ', text)

        # Remove page numbers (simple heuristic)
        text = re.sub(r'\n\d+\n', '\n', text)

        # Remove common PDF artifacts
        text = text.replace('\x00', '')

        # Normalize line breaks
        text = re.sub(r'\n{3,}', '\n\n', text)

        return text.strip()

    def process_paper(self, paper: dict) -> Optional[str]:
        """
        Download and extract text from a paper

        Args:
            paper: Paper metadata

        Returns:
            Extracted text or None
        """
        print(f"=== Processing PDF for {paper['arxiv_id']} ===")

        # Download PDF
        pdf_path = self.download_paper(paper)
        if not pdf_path or not pdf_path.exists():
            return None

        # Extract text
        text = self.extract_text(pdf_path)

        if not text:
            print("No text extracted from PDF")
            return None

        # Save extracted text
        text_path = config.DIST_DIR / f"{paper['arxiv_id']}_text.txt"
        self.storage.save_text(text_path, text)
        print(f"Saved extracted text to {text_path}")
        print(f"Extracted {len(text)} characters")

        return text


def main():
    """Run PDF parsing as standalone script"""
    storage = Storage()

    # Get selected candidate
    selected = storage.get_selected_candidate(config.CANDIDATE_STATE_FILE)

    if not selected:
        print("No selected candidate found")
        return

    parser = PDFParser()
    text = parser.process_paper(selected)

    if text:
        print(f"\n=== PDF Processing Complete ===")
        print(f"Extracted {len(text)} characters")
        print(f"First 500 chars:\n{text[:500]}...")
    else:
        print("\n=== PDF Processing Failed ===")


if __name__ == "__main__":
    main()
