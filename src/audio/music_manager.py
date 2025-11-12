"""
Music management for podcast intro/outro
"""
from pathlib import Path
import random
from typing import Optional


class MusicManager:
    """Manages intro and outro music selection"""
    
    def __init__(self, music_dir: Path):
        """
        Initialize music manager
        
        Args:
            music_dir: Directory containing music files
        """
        self.music_dir = music_dir
        self.intro_dir = music_dir / "intro"
        self.outro_dir = music_dir / "outro"
        
        # Create directories if they don't exist
        self.intro_dir.mkdir(parents=True, exist_ok=True)
        self.outro_dir.mkdir(parents=True, exist_ok=True)
    
    def get_random_intro(self) -> Optional[Path]:
        """
        Get random intro music file
        
        Returns:
            Path to intro music or None if no files available
        """
        intro_files = list(self.intro_dir.glob("*.mp3"))
        if not intro_files:
            print("⚠️  No intro music files found in music/intro/")
            print("   Add MP3 files to music/intro/ for intro music")
            return None
        
        selected = random.choice(intro_files)
        print(f"🎵 Selected intro: {selected.name}")
        return selected
    
    def get_random_outro(self) -> Optional[Path]:
        """
        Get random outro music file
        
        Returns:
            Path to outro music or None if no files available
        """
        outro_files = list(self.outro_dir.glob("*.mp3"))
        if not outro_files:
            print("⚠️  No outro music files found in music/outro/")
            print("   Add MP3 files to music/outro/ for outro music")
            return None
        
        selected = random.choice(outro_files)
        print(f"🎵 Selected outro: {selected.name}")
        return selected
    
    def list_available_music(self) -> dict:
        """
        List all available music files
        
        Returns:
            Dictionary with 'intro' and 'outro' lists
        """
        intro_files = sorted([f.name for f in self.intro_dir.glob("*.mp3")])
        outro_files = sorted([f.name for f in self.outro_dir.glob("*.mp3")])
        
        return {
            "intro": intro_files,
            "outro": outro_files
        }


def main():
    """Test music manager"""
    from src.config import config
    
    music_dir = config.BASE_DIR / "music"
    manager = MusicManager(music_dir)
    
    print("=== Music Manager ===\n")
    
    # List available
    available = manager.list_available_music()
    print(f"Intro music files: {len(available['intro'])}")
    for f in available['intro']:
        print(f"  - {f}")
    
    print(f"\nOutro music files: {len(available['outro'])}")
    for f in available['outro']:
        print(f"  - {f}")
    
    # Test selection
    print("\n=== Random Selection ===")
    intro = manager.get_random_intro()
    outro = manager.get_random_outro()
    
    if intro:
        print(f"✅ Intro selected: {intro}")
    if outro:
        print(f"✅ Outro selected: {outro}")


if __name__ == "__main__":
    main()

