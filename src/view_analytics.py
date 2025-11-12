#!/usr/bin/env python3
"""
View selection analytics and statistics
"""
import sys
from pathlib import Path

from src.config import config
from src.io.analytics import SelectionAnalytics


def main():
    """Display analytics summary"""
    analytics_file = config.STATE_DIR / "selection_analytics.json"

    if not analytics_file.exists():
        print("No analytics data found yet.")
        print(f"Run the selection process first: make select")
        sys.exit(0)

    analytics = SelectionAnalytics(analytics_file)

    # Print comprehensive summary
    print("=" * 60)
    print("PAPER SELECTION ANALYTICS")
    print("=" * 60)

    # Overall statistics
    stats = analytics.get_score_statistics(recent_runs=20)
    if "error" not in stats:
        print(f"\n📊 SCORE STATISTICS (Last {stats['total_runs']} runs)")
        print(f"   Total papers evaluated: {stats['total_papers_evaluated']}")
        print(f"   Average score: {stats['avg_score']:.2f}")
        print(f"   Median score: {stats['median_score']:.2f}")
        print(f"   Score range: {stats['min_score']:.2f} - {stats['max_score']:.2f}")
        print(f"   Papers selected: {stats['selections_made']}")
        print(f"   Selection rate: {stats['selection_rate']:.1%}")

    # Recent selections
    if analytics.data["selection_history"]:
        print(f"\n📝 RECENT SELECTIONS")
        for selection in analytics.data["selection_history"][-5:]:
            print(f"   [{selection['timestamp'][:10]}] Score {selection['score']:.1f}")
            print(f"      {selection['arxiv_id']}: {selection['title'][:60]}...")

    # Bias detection
    bias = analytics.detect_bias_patterns()
    if "biased_categories" in bias and bias["biased_categories"]:
        print(f"\n⚠️  POTENTIAL CATEGORY BIASES")
        print(f"   Overall average score: {bias['overall_avg']:.2f}")
        print(f"   Categories with significant deviation:")
        for cat, info in sorted(
            bias["biased_categories"].items(),
            key=lambda x: abs(x[1]["deviation"]),
            reverse=True
        ):
            direction = "HIGHER" if info["deviation"] > 0 else "LOWER"
            print(f"      {cat}: {info['avg_score']:.2f} ({direction}, "
                  f"deviation: {info['deviation']:+.2f}, n={info['num_papers']})")
        print(f"   Note: {bias['analysis']}")
    else:
        print(f"\n✅ NO SIGNIFICANT CATEGORY BIASES DETECTED")

    # Score distribution visualization
    print(f"\n📈 SCORE DISTRIBUTION")
    all_scores = []
    for run in analytics.data["runs"][-10:]:
        all_scores.extend(run["scores"])

    if all_scores:
        # Create histogram
        bins = [0, 2, 4, 6, 7, 8, 10, 15]
        bin_labels = ["0-2", "2-4", "4-6", "6-7", "7-8", "8-10", "10+"]
        histogram = {label: 0 for label in bin_labels}

        for score in all_scores:
            for i, upper_bound in enumerate(bins[1:]):
                if score <= upper_bound:
                    histogram[bin_labels[i]] += 1
                    break

        # Print bars
        max_count = max(histogram.values()) if histogram.values() else 1
        for label, count in histogram.items():
            bar_length = int((count / max_count) * 40) if count > 0 else 0
            bar = "█" * bar_length
            print(f"   {label:>5}: {bar} {count}")

    print(f"\n{'=' * 60}\n")
    print(f"Analytics file: {analytics_file}")
    print(f"Run 'make select' to update analytics with new data")


if __name__ == "__main__":
    main()
