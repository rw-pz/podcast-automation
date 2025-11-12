import json
from pathlib import Path
from typing import List, Dict, Any, Optional
from datetime import datetime


class Storage:
    """Handles local file storage and state management"""

    @staticmethod
    def load_json(file_path: Path, default: Any = None) -> Any:
        """Load JSON data from file"""
        if not file_path.exists():
            return default if default is not None else []

        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                return json.load(f)
        except json.JSONDecodeError:
            print(f"Warning: Could not parse {file_path}, returning default")
            return default if default is not None else []

    @staticmethod
    def save_json(file_path: Path, data: Any) -> None:
        """Save data as JSON to file"""
        file_path.parent.mkdir(parents=True, exist_ok=True)
        with open(file_path, 'w', encoding='utf-8') as f:
            json.dump(data, f, indent=2, ensure_ascii=False)

    @staticmethod
    def load_candidates(state_file: Path) -> List[Dict[str, Any]]:
        """Load candidate state from JSON"""
        return Storage.load_json(state_file, default=[])

    @staticmethod
    def save_candidates(state_file: Path, candidates: List[Dict[str, Any]]) -> None:
        """Save candidate state to JSON"""
        Storage.save_json(state_file, candidates)

    @staticmethod
    def load_processed_ids(processed_file: Path) -> List[str]:
        """Load list of processed arXiv IDs"""
        return Storage.load_json(processed_file, default=[])

    @staticmethod
    def save_processed_ids(processed_file: Path, ids: List[str]) -> None:
        """Save list of processed arXiv IDs"""
        Storage.save_json(processed_file, ids)

    @staticmethod
    def add_processed_id(processed_file: Path, arxiv_id: str) -> None:
        """Add a new processed arXiv ID"""
        ids = Storage.load_processed_ids(processed_file)
        if arxiv_id not in ids:
            ids.append(arxiv_id)
            Storage.save_processed_ids(processed_file, ids)

    @staticmethod
    def update_candidate_status(
        state_file: Path,
        arxiv_id: str,
        status: str,
        reason: Optional[str] = None
    ) -> None:
        """Update the status of a specific candidate"""
        candidates = Storage.load_candidates(state_file)

        for candidate in candidates:
            if candidate.get("arxiv_id") == arxiv_id:
                candidate["status"] = status
                candidate["timestamp"] = datetime.now().isoformat()
                if reason:
                    candidate["reason"] = reason
                break

        Storage.save_candidates(state_file, candidates)

    @staticmethod
    def get_candidate_by_id(state_file: Path, arxiv_id: str) -> Optional[Dict[str, Any]]:
        """Retrieve a specific candidate by arXiv ID"""
        candidates = Storage.load_candidates(state_file)
        for candidate in candidates:
            if candidate.get("arxiv_id") == arxiv_id:
                return candidate
        return None

    @staticmethod
    def get_selected_candidate(state_file: Path) -> Optional[Dict[str, Any]]:
        """Get the currently selected candidate"""
        candidates = Storage.load_candidates(state_file)
        for candidate in candidates:
            if candidate.get("status") == "SELECTED":
                return candidate
        return None

    @staticmethod
    def save_pdf(pdf_path: Path, content: bytes) -> None:
        """Save PDF content to file"""
        pdf_path.parent.mkdir(parents=True, exist_ok=True)
        with open(pdf_path, 'wb') as f:
            f.write(content)

    @staticmethod
    def save_text(text_path: Path, content: str) -> None:
        """Save text content to file"""
        text_path.parent.mkdir(parents=True, exist_ok=True)
        with open(text_path, 'w', encoding='utf-8') as f:
            f.write(content)

    @staticmethod
    def load_text(text_path: Path) -> str:
        """Load text content from file"""
        with open(text_path, 'r', encoding='utf-8') as f:
            return f.read()
