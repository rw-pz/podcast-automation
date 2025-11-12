"""
Audio mastering and mixing for podcast episodes
"""
from pathlib import Path
from typing import List
from pydub import AudioSegment
from pydub.effects import normalize, compress_dynamic_range


class AudioMaster:
    """Handles audio mixing, mastering, and normalization"""

    def __init__(self, silence_duration_ms: int = 500):
        """
        Initialize audio master

        Args:
            silence_duration_ms: Duration of silence between segments
        """
        self.silence_duration_ms = silence_duration_ms
        self.silence = AudioSegment.silent(duration=silence_duration_ms)

    def load_audio(self, audio_path: Path) -> AudioSegment:
        """
        Load audio file

        Args:
            audio_path: Path to audio file

        Returns:
            AudioSegment
        """
        return AudioSegment.from_mp3(str(audio_path))

    def concatenate_segments(
        self,
        audio_files: List[Path],
        add_silence: bool = True
    ) -> AudioSegment:
        """
        Concatenate multiple audio segments

        Args:
            audio_files: List of paths to audio files
            add_silence: Whether to add silence between segments

        Returns:
            Combined AudioSegment
        """
        if not audio_files:
            raise ValueError("No audio files provided")

        print(f"Concatenating {len(audio_files)} audio segments...")

        combined = AudioSegment.empty()

        for i, audio_file in enumerate(audio_files):
            print(f"Loading segment {i+1}/{len(audio_files)}: {audio_file.name}")
            segment = self.load_audio(audio_file)

            combined += segment

            # Add silence between segments (but not after the last one)
            if add_silence and i < len(audio_files) - 1:
                combined += self.silence

        return combined

    def normalize_audio(self, audio: AudioSegment) -> AudioSegment:
        """
        Normalize audio levels

        Args:
            audio: Input audio

        Returns:
            Normalized audio
        """
        print("Normalizing audio...")
        return normalize(audio)

    def compress_audio(self, audio: AudioSegment) -> AudioSegment:
        """
        Apply dynamic range compression

        Args:
            audio: Input audio

        Returns:
            Compressed audio
        """
        print("Applying compression...")
        return compress_dynamic_range(audio)

    def add_intro_outro(
        self,
        audio: AudioSegment,
        intro_path: Path = None,
        outro_path: Path = None
    ) -> AudioSegment:
        """
        Add intro and outro music/audio

        Args:
            audio: Main audio content
            intro_path: Path to intro audio (optional)
            outro_path: Path to outro audio (optional)

        Returns:
            Audio with intro/outro
        """
        result = audio

        if intro_path and intro_path.exists():
            print(f"Adding intro from {intro_path}")
            intro = self.load_audio(intro_path)
            result = intro + self.silence + result

        if outro_path and outro_path.exists():
            print(f"Adding outro from {outro_path}")
            outro = self.load_audio(outro_path)
            result = result + self.silence + outro

        return result

    def export_audio(
        self,
        audio: AudioSegment,
        output_path: Path,
        format: str = "mp3",
        bitrate: str = "192k"
    ) -> None:
        """
        Export audio to file

        Args:
            audio: Audio to export
            output_path: Output file path
            format: Audio format
            bitrate: Audio bitrate
        """
        print(f"Exporting audio to {output_path}...")
        output_path.parent.mkdir(parents=True, exist_ok=True)

        audio.export(
            str(output_path),
            format=format,
            bitrate=bitrate,
            tags={
                "title": output_path.stem,
                "artist": "AI Research Digest"
            }
        )

        print(f"Exported {len(audio)/1000:.1f} seconds of audio")

    def master_episode(
        self,
        audio_files: List[Path],
        output_path: Path,
        intro_path: Path = None,
        outro_path: Path = None,
        apply_compression: bool = True
    ) -> Path:
        """
        Complete mastering workflow

        Args:
            audio_files: List of segment audio files
            output_path: Output file path
            intro_path: Optional intro audio
            outro_path: Optional outro audio
            apply_compression: Whether to apply dynamic compression

        Returns:
            Path to mastered audio
        """
        print("=== Starting Audio Mastering ===")

        # Concatenate segments
        audio = self.concatenate_segments(audio_files, add_silence=True)

        # Normalize
        audio = self.normalize_audio(audio)

        # Compress (optional)
        if apply_compression:
            audio = self.compress_audio(audio)

        # Add intro/outro
        audio = self.add_intro_outro(audio, intro_path, outro_path)

        # Export
        self.export_audio(audio, output_path)

        print("=== Audio Mastering Complete ===")
        return output_path

    def get_duration(self, audio_path: Path) -> float:
        """
        Get duration of audio file in seconds

        Args:
            audio_path: Path to audio file

        Returns:
            Duration in seconds
        """
        audio = self.load_audio(audio_path)
        return len(audio) / 1000.0


def main():
    """Test audio mastering"""
    from src.config import config

    # This would be used after TTS generation
    # For now, just demonstrate the API

    master = AudioMaster(silence_duration_ms=500)

    # Example usage (would need actual audio files)
    print("Audio master initialized")
    print(f"Silence duration: {master.silence_duration_ms}ms")
    print("\nTo use:")
    print("  audio_files = [Path('seg1.mp3'), Path('seg2.mp3')]")
    print("  master.master_episode(audio_files, output_path)")


if __name__ == "__main__":
    main()
