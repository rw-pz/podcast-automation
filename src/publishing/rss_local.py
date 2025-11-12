"""
RSS feed generation for podcast episodes
"""
from pathlib import Path
from datetime import datetime
from typing import List, Dict, Any
from feedgen.feed import FeedGenerator

from src.config import config


class RSSFeedGenerator:
    """Generates RSS feed for podcast"""

    def __init__(self):
        self.feed = FeedGenerator()
        self._setup_feed()

    def _setup_feed(self):
        """Initialize feed with podcast metadata"""
        self.feed.load_extension('podcast')

        # Basic feed info
        self.feed.title(config.PODCAST_TITLE)
        self.feed.description(config.PODCAST_DESCRIPTION)
        self.feed.author({'name': config.PODCAST_AUTHOR})
        self.feed.language('en')

        # Podcast-specific info
        self.feed.podcast.itunes_category('Technology', 'Tech News')
        self.feed.podcast.itunes_explicit('no')
        self.feed.podcast.itunes_author(config.PODCAST_AUTHOR)
        self.feed.podcast.itunes_summary(config.PODCAST_DESCRIPTION)

    def add_episode(
        self,
        title: str,
        description: str,
        audio_url: str,
        audio_file_path: Path,
        pub_date: datetime = None,
        episode_number: int = None
    ):
        """
        Add an episode to the feed

        Args:
            title: Episode title
            description: Episode description
            audio_url: Public URL to audio file
            audio_file_path: Local path to audio file (for size calculation)
            pub_date: Publication date
            episode_number: Episode number
        """
        entry = self.feed.add_entry()

        entry.id(audio_url)
        entry.title(title)
        entry.description(description)

        # Publication date
        if pub_date is None:
            pub_date = datetime.now()
        entry.published(pub_date)

        # Audio enclosure
        if audio_file_path.exists():
            file_size = audio_file_path.stat().st_size
        else:
            file_size = 0

        entry.enclosure(audio_url, str(file_size), 'audio/mpeg')

        # Podcast-specific fields
        if episode_number:
            entry.podcast.itunes_episode(episode_number)

        entry.podcast.itunes_explicit('no')

    def generate(self, output_path: Path, format: str = 'rss'):
        """
        Generate and save RSS feed

        Args:
            output_path: Path to save feed
            format: 'rss' or 'atom'
        """
        output_path.parent.mkdir(parents=True, exist_ok=True)

        if format == 'rss':
            self.feed.rss_file(str(output_path), pretty=True)
        elif format == 'atom':
            self.feed.atom_file(str(output_path), pretty=True)
        else:
            raise ValueError(f"Unknown format: {format}")

        print(f"RSS feed generated: {output_path}")

    def load_episodes_from_state(self) -> List[Dict[str, Any]]:
        """
        Load episode data from processed state

        Returns:
            List of episode metadata
        """
        from src.io.storage_local import Storage

        storage = Storage()
        processed_ids = storage.load_processed_ids(config.PROCESSED_IDS_FILE)
        candidates = storage.load_candidates(config.CANDIDATE_STATE_FILE)

        episodes = []
        for candidate in candidates:
            if candidate['arxiv_id'] in processed_ids:
                episodes.append(candidate)

        return episodes


def main():
    """Generate RSS feed from processed episodes"""
    rss = RSSFeedGenerator()

    # Example: Load episodes and generate feed
    # In practice, you'd load actual episode data

    # Add example episode
    rss.add_episode(
        title="Episode 1: Example Paper",
        description="Discussion of an example AI research paper",
        audio_url="https://example.com/episode1.mp3",
        audio_file_path=Path("episode1.mp3"),  # Would be real path
        pub_date=datetime.now(),
        episode_number=1
    )

    # Generate feed
    output_path = config.DIST_DIR / "podcast_feed.rss"
    rss.generate(output_path)

    print(f"\n=== RSS Feed Generated ===")
    print(f"Location: {output_path}")


if __name__ == "__main__":
    main()
