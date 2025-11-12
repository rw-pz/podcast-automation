import arxiv
import requests
import time
from typing import List, Dict, Any
from datetime import datetime, timedelta, timezone


class ArxivClient:
    """
    Client for fetching papers from arXiv

    Complies with arXiv API Terms of Use:
    - Rate limited to 1 request per 3 seconds
    - Only 1 connection at a time
    - For personal/research purposes
    """

    # arXiv API rate limit: minimum 3 seconds between requests
    RATE_LIMIT_SECONDS = 3.0

    def __init__(
        self,
        search_mode: str = "keywords",
        categories: List[str] = None,
        keywords: List[str] = None,
        batch_size: int = 20
    ):
        """
        Initialize ArXiv client

        Args:
            search_mode: "categories" for category-based search, "keywords" for keyword search
            categories: List of arXiv categories (e.g., ["cs.AI", "cs.LG"])
            keywords: List of keywords to search for (e.g., ["machine learning", "AI"])
            batch_size: Maximum number of papers to fetch
        """
        self.search_mode = search_mode
        self.categories = categories or []
        self.keywords = keywords or []
        self.batch_size = batch_size
        self.last_request_time = 0

    def _wait_for_rate_limit(self):
        """Enforce arXiv API rate limit of 1 request per 3 seconds"""
        current_time = time.time()
        time_since_last_request = current_time - self.last_request_time

        if time_since_last_request < self.RATE_LIMIT_SECONDS:
            sleep_time = self.RATE_LIMIT_SECONDS - time_since_last_request
            print(f"Rate limiting: waiting {sleep_time:.1f} seconds...")
            time.sleep(sleep_time)

        self.last_request_time = time.time()

    def fetch_recent_papers(self, days_back: int = 30) -> List[Dict[str, Any]]:
        """
        Fetch recent papers using categories or keywords

        Respects arXiv API rate limits (1 request per 3 seconds)

        Args:
            days_back: Number of days to look back for papers

        Returns:
            List of paper metadata dictionaries
        """
        papers = []
        cutoff_date = datetime.now(timezone.utc) - timedelta(days=days_back)

        # Respect rate limit before making request
        self._wait_for_rate_limit()

        # Build date filter for arXiv query (format: YYYYMMDD)
        # arXiv uses submittedDate filter in query
        date_from = cutoff_date.strftime("%Y%m%d")
        date_to = datetime.now(timezone.utc).strftime("%Y%m%d")
        date_filter = f"submittedDate:[{date_from} TO {date_to}]"

        # Build search query based on mode
        if self.search_mode == "keywords" and self.keywords:
            # Keyword-based search across ALL arXiv categories
            # Search in title, abstract, and comments
            keyword_parts = []
            for keyword in self.keywords:
                keyword = keyword.strip()
                # Escape special characters and wrap in quotes for exact phrase matching
                if " " in keyword:
                    keyword_parts.append(f'all:"{keyword}"')
                else:
                    keyword_parts.append(f'all:{keyword}')

            keyword_query = " OR ".join(keyword_parts)
            query = f"({keyword_query}) AND {date_filter}"
            print(f"Searching arXiv with keywords across all disciplines...")
            print(f"Date range: {date_from} to {date_to}")

        elif self.search_mode == "categories" and self.categories:
            # Category-based search with date filter
            if len(self.categories) == 1:
                cat_query = f"cat:{self.categories[0]}"
            else:
                cat_query = " OR ".join([f"cat:{cat}" for cat in self.categories])

            query = f"({cat_query}) AND {date_filter}"
            print(f"Searching arXiv by categories: {', '.join(self.categories)}")
            print(f"Date range: {date_from} to {date_to}")

        else:
            print("Error: No valid search configuration (need keywords or categories)")
            return []

        search = arxiv.Search(
            query=query,
            max_results=self.batch_size * 2,  # Fetch extra for safety
            sort_by=arxiv.SortCriterion.SubmittedDate,
            sort_order=arxiv.SortOrder.Descending
        )

        try:
            client = arxiv.Client()

            for result in client.results(search):
                # Date filter is now in query, no need to filter here

                paper_id = result.entry_id.split("/")[-1]
                paper_data = {
                    "arxiv_id": paper_id,
                    "title": result.title,
                    "authors": [author.name for author in result.authors],
                    "abstract": result.summary,
                    "published": result.published.isoformat(),
                    "categories": result.categories,
                    "pdf_url": f'http://arxiv.org/pdf/{paper_id}',  # Construct PDF URL manually
                    "primary_category": result.primary_category,
                    "status": "NEW",
                    "timestamp": datetime.now(timezone.utc).isoformat()
                }

                papers.append(paper_data)

                if len(papers) >= self.batch_size:
                    break

        except Exception as e:
            print(f"Error fetching papers from arXiv: {e}")
            return []

        return papers

    def download_pdf(self, pdf_url: str, save_path: str) -> bool:
        """
        Download PDF from arXiv

        Note: PDFs are stored locally for personal/research use only,
        in compliance with arXiv Terms of Use. PDFs are NOT redistributed.

        Args:
            pdf_url: URL to the PDF
            save_path: Local path to save the PDF

        Returns:
            True if successful, False otherwise
        """
        # Respect rate limit before downloading
        self._wait_for_rate_limit()

        try:
            response = requests.get(pdf_url, timeout=30)
            response.raise_for_status()

            with open(save_path, 'wb') as f:
                f.write(response.content)

            return True

        except Exception as e:
            print(f"Error downloading PDF from {pdf_url}: {e}")
            return False

    @staticmethod
    def extract_arxiv_id(paper_id: str) -> str:
        """
        Extract clean arXiv ID from various formats

        Args:
            paper_id: Paper identifier (can be URL or ID)

        Returns:
            Clean arXiv ID
        """
        # Handle full URL
        if "arxiv.org" in paper_id:
            paper_id = paper_id.split("/")[-1]

        # Remove version suffix if present (e.g., v1, v2)
        if "v" in paper_id:
            paper_id = paper_id.split("v")[0]

        return paper_id
