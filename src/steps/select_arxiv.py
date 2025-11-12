"""
Paper selection module with scoring and single-winner logic
"""
from pathlib import Path
from typing import List, Dict, Any, Optional
import re
from datetime import datetime, timedelta, timezone

from src.config import config
from src.io.arxiv_client import ArxivClient
from src.io.storage_local import Storage
from src.io.analytics import SelectionAnalytics
from src.llm.gemini_client import GeminiClient


class PaperSelector:
    """Handles paper discovery, scoring, and selection"""

    def __init__(self):
        self.arxiv_client = ArxivClient(
            search_mode=config.ARXIV_SEARCH_MODE,
            categories=config.ARXIV_CATEGORIES,
            keywords=config.ARXIV_KEYWORDS,
            batch_size=config.BATCH_SIZE
        )
        self.gemini_client = GeminiClient(api_key=config.GOOGLE_API_KEY, model_name=config.GEMINI_MODEL)
        self.storage = Storage()
        self.analytics = SelectionAnalytics(config.STATE_DIR / "selection_analytics.json")

    def score_paper_heuristic(self, paper: Dict[str, Any]) -> float:
        """
        Apply heuristic scoring before LLM
        Prioritizes accessibility and broader appeal over pure technical novelty

        Args:
            paper: Paper metadata

        Returns:
            Heuristic score (0-5.5, with bonus points for emerging trends)
        """
        score = 0.0

        # Recency (0-0.5 point) - less weight than before
        published = datetime.fromisoformat(paper["published"])
        days_old = (datetime.now(timezone.utc) - published).days
        if days_old <= 14:
            score += 0.5
        elif days_old <= 60:
            score += 0.25

        # Relevance (0-0.5 point) - still important but less weight
        if paper.get("primary_category") in config.ARXIV_CATEGORIES:
            score += 0.5

        # Accessibility indicators (0-2 points) - HIGHEST WEIGHT
        abstract_lower = paper["abstract"].lower()
        title_lower = paper["title"].lower()

        # Prefer papers with real-world applications or implications
        impact_keywords = [
            # Real-world applications
            "application", "real-world", "practical", "demonstrate", "deployment",
            # Societal impact
            "impact", "ethical", "social", "human", "user", "society", "fairness",
            "bias", "privacy", "safety", "transparency", "explainable",
            # Emerging trends & hot topics
            "multimodal", "reasoning", "agent", "robotics", "autonomous",
            "interpretable", "alignment", "governance", "regulation",
            # Accessibility indicators
            "accessible", "open-source", "reproduce", "benchmark", "dataset",
            # Problem-solving focus
            "solve", "address", "improve", "enable", "scale", "efficient"
        ]
        impact_count = sum(1 for kw in impact_keywords if kw in abstract_lower or kw in title_lower)
        score += min(impact_count * 0.25, 1.0)  # Adjusted multiplier for larger list

        # Domain-specific emerging trends (bonus 0-0.5 points)
        emerging_trends = [
            "large language model", "llm", "foundation model", "generative ai",
            "diffusion model", "transformer", "attention mechanism",
            "reinforcement learning from human feedback", "rlhf",
            "chain-of-thought", "in-context learning", "few-shot",
            "prompt engineering", "constitutional ai", "ai safety"
        ]
        trend_count = sum(1 for trend in emerging_trends if trend in abstract_lower or trend in title_lower)
        score += min(trend_count * 0.25, 0.5)

        # Clarity - readable abstracts without heavy math
        abstract_len = len(paper["abstract"])
        if 400 <= abstract_len <= 1800:  # Not too short or too long
            score += 0.5
        if not any(char in paper["abstract"] for char in ["∀", "∃", "∫", "∑", "≈"]):
            score += 0.5

        # Avoid overly technical jargon-heavy titles
        technical_jargon = ["optimization", "convergence", "theoretical", "asymptotic",
                           "formalization", "regularization", "parameterization"]
        jargon_count = sum(1 for jargon in technical_jargon if jargon in title_lower)
        if jargon_count == 0:
            score += 0.5

        # Storytelling potential (0-1 point)
        story_keywords = ["surprising", "unexpected", "discover", "reveal", "challenge",
                         "first time", "breakthrough", "enable", "improve", "outperform"]
        story_count = sum(1 for kw in story_keywords if kw in abstract_lower)
        score += min(story_count * 0.3, 1.0)

        # PDF accessibility (0-0.5 point)
        if paper.get("pdf_url"):
            score += 0.5

        return score

    def score_candidates(
        self,
        candidates: List[Dict[str, Any]],
        use_llm: bool = True
    ) -> List[Dict[str, Any]]:
        """
        Score all candidates

        Args:
            candidates: List of paper metadata
            use_llm: Whether to use LLM for scoring (slower but better)

        Returns:
            Candidates with scores added
        """
        rank_prompt_path = config.SRC_DIR / "llm/prompts/rank_prompt.txt"

        for candidate in candidates:
            # Always compute heuristic score
            heuristic_score = self.score_paper_heuristic(candidate)

            if use_llm and rank_prompt_path.exists():
                try:
                    llm_score = self.gemini_client.score_paper(candidate, rank_prompt_path)
                    # Combine scores: 30% heuristic, 70% LLM (LLM is better at judging engagement)
                    final_score = (heuristic_score * 0.6) + (llm_score * 1.4)
                except Exception as e:
                    print(f"LLM scoring failed for {candidate['arxiv_id']}: {e}")
                    final_score = heuristic_score * 2  # Scale up heuristic if LLM fails
            else:
                final_score = heuristic_score * 2  # Scale to 0-10 range

            candidate["score"] = round(final_score, 2)
            print(f"Scored {candidate['arxiv_id']}: {candidate['score']}")

        return candidates

    def select_winner(
        self,
        candidates: List[Dict[str, Any]],
        threshold: float,
        exclude_ids: list = None
    ) -> Optional[Dict[str, Any]]:
        """
        Apply single-winner selection logic

        Args:
            candidates: Scored candidates
            threshold: Minimum score threshold
            exclude_ids: List of paper IDs to exclude from selection

        Returns:
            Selected winner or None
        """
        if not candidates:
            return None

        # Filter out excluded IDs
        if exclude_ids:
            candidates = [c for c in candidates if c["arxiv_id"] not in exclude_ids]

        if not candidates:
            return None

        # Sort by score (highest first)
        sorted_candidates = sorted(candidates, key=lambda x: x["score"], reverse=True)
        winner = sorted_candidates[0]

        # Check threshold
        if winner["score"] < threshold:
            print(f"Top candidate score {winner['score']} below threshold {threshold}")
            return None

        return winner

    def run_selection(self, exclude_ids: list = None) -> tuple:
        """
        Main selection workflow

        Args:
            exclude_ids: List of paper IDs to exclude from selection

        Returns:
            Tuple of (winner, scored_candidates) or (None, [])
        """
        print("=== Starting Paper Selection ===")

        # Fetch candidates
        print(f"Fetching up to {config.BATCH_SIZE} papers from arXiv...")
        print(f"Search mode: {config.ARXIV_SEARCH_MODE}")
        if config.ARXIV_SEARCH_MODE == "keywords":
            print(f"Keywords: {', '.join(config.ARXIV_KEYWORDS[:5])}..." if len(config.ARXIV_KEYWORDS) > 5 else f"Keywords: {', '.join(config.ARXIV_KEYWORDS)}")
        else:
            print(f"Categories: {', '.join(config.ARXIV_CATEGORIES)}")

        candidates = self.arxiv_client.fetch_recent_papers(days_back=config.ARXIV_DAYS_BACK)
        print(f"Fetched {len(candidates)} papers")

        if not candidates:
            print("No candidates found")
            return None, []

        # Filter out already processed
        processed_ids = self.storage.load_processed_ids(config.PROCESSED_IDS_FILE)
        candidates = [c for c in candidates if c["arxiv_id"] not in processed_ids]

        # Filter out excluded IDs (from failed attempts in current run)
        if exclude_ids:
            candidates = [c for c in candidates if c["arxiv_id"] not in exclude_ids]
            print(f"After filtering {len(exclude_ids)} failed attempts: {len(candidates)} candidates remain")
        else:
            print(f"After filtering processed: {len(candidates)} candidates remain")

        if not candidates:
            print("All candidates already processed")
            return None, []

        # Score candidates
        print("Scoring candidates...")
        scored_candidates = self.score_candidates(candidates, use_llm=True)

        # Select winner
        winner = self.select_winner(scored_candidates, config.SCORE_THRESHOLD)

        # Update states
        if winner:
            winner["status"] = "SELECTED"
            print(f"\nWINNER: {winner['arxiv_id']} - {winner['title']}")
            print(f"Score: {winner['score']}")

            # Mark all others as rejected
            for candidate in scored_candidates:
                if candidate["arxiv_id"] != winner["arxiv_id"]:
                    candidate["status"] = "REJECTED"
                    candidate["reason"] = "Lower score than winner"
        else:
            print("\nNo candidate met the threshold")
            for candidate in scored_candidates:
                candidate["status"] = "REJECTED"
                candidate["reason"] = "Below threshold"

        # Save state
        self.storage.save_candidates(config.CANDIDATE_STATE_FILE, scored_candidates)
        print(f"Saved state to {config.CANDIDATE_STATE_FILE}")

        # Record analytics
        self.analytics.record_selection_run(scored_candidates, winner, config.SCORE_THRESHOLD)
        print("\n=== Analytics Updated ===")
        self.analytics.print_summary(recent_runs=5)

        return winner, scored_candidates

    def run_selection_from_cache(
        self,
        cached_candidates: List[Dict[str, Any]],
        exclude_ids: list = None
    ) -> tuple:
        """
        Select winner from cached scored candidates (skips re-scoring)

        Args:
            cached_candidates: Previously scored candidates
            exclude_ids: List of paper IDs to exclude from selection

        Returns:
            Tuple of (winner, scored_candidates)
        """
        print("=== Selecting from Cached Scores ===")

        # Select winner from cache, excluding failed IDs
        winner = self.select_winner(cached_candidates, config.SCORE_THRESHOLD, exclude_ids=exclude_ids)

        if winner:
            winner["status"] = "SELECTED"
            print(f"\nWINNER: {winner['arxiv_id']} - {winner['title']}")
            print(f"Score: {winner['score']}")

            # Update statuses
            for candidate in cached_candidates:
                if candidate["arxiv_id"] == winner["arxiv_id"]:
                    candidate["status"] = "SELECTED"
                elif candidate["arxiv_id"] not in (exclude_ids or []):
                    candidate["status"] = "REJECTED"
                    candidate["reason"] = "Lower score than winner"
                else:
                    candidate["status"] = "FAILED"
                    candidate["reason"] = "Failed in previous attempt"

            # Save updated state
            self.storage.save_candidates(config.CANDIDATE_STATE_FILE, cached_candidates)
            print(f"Saved state to {config.CANDIDATE_STATE_FILE}")
        else:
            print("\nNo candidate met the threshold after excluding failed attempts")

        return winner, cached_candidates


def main():
    """Run paper selection as standalone script"""
    selector = PaperSelector()
    winner, scored_candidates = selector.run_selection()

    if winner:
        print(f"\n=== Selection Complete ===")
        print(f"Selected: {winner['arxiv_id']}")
        print(f"Title: {winner['title']}")
        print(f"Score: {winner['score']}")
    else:
        print("\n=== No Paper Selected ===")


if __name__ == "__main__":
    main()
