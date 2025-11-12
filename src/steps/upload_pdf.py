"""
PDF downloading and uploading to Gemini File API for Document Understanding
"""
from pathlib import Path
from typing import Optional, Any

from src.config import config
from src.io.arxiv_client import ArxivClient
from src.io.storage_local import Storage
from src.llm.gemini_client import GeminiClient


class PDFUploader:
    """Handles PDF downloading and uploading to Gemini File API"""

    def __init__(self):
        self.arxiv_client = ArxivClient(
            categories=config.ARXIV_CATEGORIES,
            batch_size=config.BATCH_SIZE
        )
        self.storage = Storage()
        self.gemini_client = GeminiClient(
            api_key=config.GOOGLE_API_KEY,
            model_name=config.GEMINI_MODEL
        )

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

    def upload_to_gemini(self, pdf_path: Path, arxiv_id: str) -> Optional[Any]:
        """
        Upload PDF to Gemini File API for Document Understanding

        Args:
            pdf_path: Path to PDF file
            arxiv_id: arXiv ID for display name

        Returns:
            File handle for Gemini API or None
        """
        try:
            # Upload PDF to Gemini
            uploaded_file = self.gemini_client.upload_pdf(
                pdf_path,
                display_name=f"{arxiv_id}.pdf"
            )

            return uploaded_file

        except Exception as e:
            print(f"Error uploading PDF to Gemini: {e}")
            return None

    def process_paper(self, paper: dict) -> Optional[Any]:
        """
        Download and upload PDF to Gemini File API

        Args:
            paper: Paper metadata

        Returns:
            Gemini File handle or None
        """
        print(f"=== Processing PDF for {paper['arxiv_id']} ===")

        # Download PDF
        pdf_path = self.download_paper(paper)
        if not pdf_path or not pdf_path.exists():
            return None

        # Upload to Gemini File API
        uploaded_file = self.upload_to_gemini(pdf_path, paper['arxiv_id'])

        if not uploaded_file:
            print("PDF upload to Gemini failed")
            return None

        print(f"PDF uploaded successfully to Gemini File API")
        print(f"File URI: {uploaded_file.uri}")

        return uploaded_file


def main():
    """Run PDF upload as standalone script"""
    storage = Storage()

    # Get selected candidate
    selected = storage.get_selected_candidate(config.CANDIDATE_STATE_FILE)

    if not selected:
        print("No selected candidate found")
        return

    uploader = PDFUploader()
    uploaded_file = uploader.process_paper(selected)

    if uploaded_file:
        print(f"\n=== PDF Upload Complete ===")
        print(f"File Name: {uploaded_file.name}")
        print(f"File URI: {uploaded_file.uri}")
        print(f"Display Name: {uploaded_file.display_name}")
        print(f"State: {uploaded_file.state.name}")
    else:
        print("\n=== PDF Upload Failed ===")


if __name__ == "__main__":
    main()
