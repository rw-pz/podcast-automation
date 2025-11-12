"""
Analytics and metadata tracking for paper selection
"""
import json
from pathlib import Path
from datetime import datetime
from typing import Dict, List, Any, Optional
from collections import defaultdict


class SelectionAnalytics:
    """Track and analyze paper selection patterns over time"""

    def __init__(self, analytics_file: Path):
        """
        Initialize analytics tracker

        Args:
            analytics_file: Path to JSON file storing analytics data
        """
        self.analytics_file = analytics_file
        self.data = self._load_analytics()

    def _load_analytics(self) -> Dict[str, Any]:
        """Load existing analytics data"""
        if not self.analytics_file.exists():
            return {
                "runs": [],
                "score_history": [],
                "selection_history": []
            }

        try:
            with open(self.analytics_file, 'r', encoding='utf-8') as f:
                return json.load(f)
        except json.JSONDecodeError:
            print(f"Warning: Could not parse {self.analytics_file}")
            return {
                "runs": [],
                "score_history": [],
                "selection_history": []
            }

    def _save_analytics(self) -> None:
        """Save analytics data to file"""
        self.analytics_file.parent.mkdir(parents=True, exist_ok=True)
        with open(self.analytics_file, 'w', encoding='utf-8') as f:
            json.dump(self.data, f, indent=2, ensure_ascii=False)

    def record_selection_run(
        self,
        candidates: List[Dict[str, Any]],
        winner: Optional[Dict[str, Any]],
        threshold: float
    ) -> None:
        """
        Record a paper selection run

        Args:
            candidates: All scored candidates
            winner: Selected paper (or None)
            threshold: Score threshold used
        """
        run_data = {
            "timestamp": datetime.now().isoformat(),
            "num_candidates": len(candidates),
            "threshold": threshold,
            "winner_id": winner["arxiv_id"] if winner else None,
            "winner_score": winner["score"] if winner else None,
            "scores": [c["score"] for c in candidates],
            "avg_score": sum(c["score"] for c in candidates) / len(candidates) if candidates else 0,
            "max_score": max(c["score"] for c in candidates) if candidates else 0,
            "min_score": min(c["score"] for c in candidates) if candidates else 0
        }

        self.data["runs"].append(run_data)

        # Record individual paper scores
        for candidate in candidates:
            self.data["score_history"].append({
                "arxiv_id": candidate["arxiv_id"],
                "timestamp": datetime.now().isoformat(),
                "score": candidate["score"],
                "selected": candidate.get("status") == "SELECTED",
                "title": candidate.get("title", "")[:100],  # Truncate for storage
                "categories": candidate.get("categories", [])
            })

        # Record selection
        if winner:
            self.data["selection_history"].append({
                "timestamp": datetime.now().isoformat(),
                "arxiv_id": winner["arxiv_id"],
                "score": winner["score"],
                "title": winner.get("title", "")
            })

        self._save_analytics()

    def get_score_statistics(self, recent_runs: int = 10) -> Dict[str, Any]:
        """
        Get statistics about score distributions

        Args:
            recent_runs: Number of recent runs to analyze

        Returns:
            Dictionary with statistics
        """
        if not self.data["runs"]:
            return {"error": "No runs recorded yet"}

        recent = self.data["runs"][-recent_runs:]

        all_scores = []
        for run in recent:
            all_scores.extend(run["scores"])

        if not all_scores:
            return {"error": "No scores recorded"}

        return {
            "total_runs": len(recent),
            "total_papers_evaluated": len(all_scores),
            "avg_score": sum(all_scores) / len(all_scores),
            "median_score": sorted(all_scores)[len(all_scores) // 2],
            "max_score": max(all_scores),
            "min_score": min(all_scores),
            "selections_made": sum(1 for run in recent if run["winner_id"] is not None),
            "selection_rate": sum(1 for run in recent if run["winner_id"] is not None) / len(recent)
        }

    def detect_bias_patterns(self) -> Dict[str, Any]:
        """
        Analyze score history for potential biases

        Returns:
            Dictionary with bias analysis
        """
        if not self.data["score_history"]:
            return {"error": "No score history available"}

        # Group papers by categories
        category_scores = defaultdict(list)
        for entry in self.data["score_history"]:
            for category in entry.get("categories", []):
                category_scores[category].append(entry["score"])

        # Calculate average scores per category
        category_averages = {
            cat: sum(scores) / len(scores)
            for cat, scores in category_scores.items()
            if len(scores) >= 5  # Only include categories with sufficient data
        }

        # Check if any category is consistently scoring higher/lower
        if category_averages:
            avg_overall = sum(category_averages.values()) / len(category_averages)
            biased_categories = {
                cat: {
                    "avg_score": avg,
                    "deviation": avg - avg_overall,
                    "num_papers": len(category_scores[cat])
                }
                for cat, avg in category_averages.items()
                if abs(avg - avg_overall) > 1.0  # Significant deviation
            }

            return {
                "overall_avg": avg_overall,
                "biased_categories": biased_categories,
                "analysis": "Categories with >1.0 deviation from average may indicate bias"
            }

        return {"analysis": "Insufficient data for bias detection"}

    def print_summary(self, recent_runs: int = 10) -> None:
        """
        Print analytics summary

        Args:
            recent_runs: Number of recent runs to analyze
        """
        print("\n=== Selection Analytics Summary ===")

        stats = self.get_score_statistics(recent_runs)
        if "error" not in stats:
            print(f"\nScore Statistics (last {recent_runs} runs):")
            print(f"  Total papers evaluated: {stats['total_papers_evaluated']}")
            print(f"  Average score: {stats['avg_score']:.2f}")
            print(f"  Median score: {stats['median_score']:.2f}")
            print(f"  Score range: {stats['min_score']:.2f} - {stats['max_score']:.2f}")
            print(f"  Selection rate: {stats['selection_rate']:.1%}")

        bias = self.detect_bias_patterns()
        if "biased_categories" in bias and bias["biased_categories"]:
            print("\nPotential Category Biases:")
            for cat, info in bias["biased_categories"].items():
                print(f"  {cat}: avg {info['avg_score']:.2f} "
                      f"(deviation: {info['deviation']:+.2f}, n={info['num_papers']})")

        print()


def enrich_paper_metadata(paper: Dict[str, Any]) -> Dict[str, Any]:
    """
    Enrich paper with additional metadata signals

    Note: This is a placeholder for future implementation.
    In production, you could integrate:
    - Semantic Scholar API for citation counts
    - Hugging Face Papers for social mentions
    - Twitter API for social media buzz
    - arXiv API extensions for download counts

    Args:
        paper: Paper metadata

    Returns:
        Paper with enriched metadata
    """
    # Placeholder implementation
    # In the future, add API calls here to fetch:
    # - paper["citation_count"] from Semantic Scholar
    # - paper["social_score"] from Twitter/X mentions
    # - paper["github_stars"] if code repository linked

    # For now, just return the paper as-is
    # You can implement actual API calls when ready
    paper["metadata_enriched"] = False

    return paper
