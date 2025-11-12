"""
Google Cloud Text-to-Speech integration
"""
from pathlib import Path
from typing import List, Dict
import os

from google.cloud import texttospeech

from src.config import config


class GoogleTTS:
    """Google Cloud Text-to-Speech client"""

    def __init__(self):
        """Initialize Google Cloud TTS client"""
        # Set credentials from config
        if config.GOOGLE_APPLICATION_CREDENTIALS:
            os.environ["GOOGLE_APPLICATION_CREDENTIALS"] = config.GOOGLE_APPLICATION_CREDENTIALS

        self.client = texttospeech.TextToSpeechClient()

        # Configure voices with personality
        # Using different speaking rates for variety and engagement
        # Note: Neural2 voices (en-US-Neural2-*) do NOT support pitch parameters
        
        # Determine language code from voice name (e.g., "pl-PL-Wavenet-A" -> "pl-PL")
        voice_a_lang = "-".join(config.TTS_VOICE_A.split("-")[:2])  # Extract first two parts
        voice_b_lang = "-".join(config.TTS_VOICE_B.split("-")[:2])
        
        self.voice_configs = {
            config.HOST_A_NAME: {
                "name": config.TTS_VOICE_A,
                "language_code": voice_a_lang,
                "speaking_rate": 1.08,  # Slightly faster for energy
            },
            config.HOST_B_NAME: {
                "name": config.TTS_VOICE_B,
                "language_code": voice_b_lang,
                "speaking_rate": 1.05,  # Slightly faster but different
            }
        }

    def synthesize_segment(
        self,
        text: str,
        speaker: str,
        output_path: Path
    ) -> bool:
        """
        Synthesize audio for a single segment

        Args:
            text: Text to synthesize
            speaker: Speaker name
            output_path: Where to save audio

        Returns:
            True if successful
        """
        try:
            # Get voice config for speaker
            voice_config = self.voice_configs.get(speaker)
            if not voice_config:
                print(f"Warning: Unknown speaker {speaker}, using default voice")
                voice_config = self.voice_configs[config.HOST_A_NAME]

            # Set up synthesis input
            synthesis_input = texttospeech.SynthesisInput(text=text)

            # Set up voice parameters
            voice = texttospeech.VoiceSelectionParams(
                language_code=voice_config["language_code"],
                name=voice_config["name"]
            )

            # Set up audio config with personalized settings
            # Note: pitch parameter removed - Neural2 voices don't support it
            audio_config = texttospeech.AudioConfig(
                audio_encoding=texttospeech.AudioEncoding.MP3,
                speaking_rate=voice_config.get("speaking_rate", 1.0)
            )

            # Perform synthesis
            response = self.client.synthesize_speech(
                input=synthesis_input,
                voice=voice,
                audio_config=audio_config
            )

            # Save audio
            output_path.parent.mkdir(parents=True, exist_ok=True)
            with open(output_path, 'wb') as out:
                out.write(response.audio_content)

            return True

        except Exception as e:
            print(f"Error synthesizing segment: {e}")
            return False

    def synthesize_script(
        self,
        segments: List[Dict[str, str]],
        output_dir: Path,
        base_name: str
    ) -> List[Path]:
        """
        Synthesize all segments in a script

        Args:
            segments: List of {"speaker": name, "text": content}
            output_dir: Directory to save audio files
            base_name: Base name for output files

        Returns:
            List of paths to generated audio files
        """
        audio_files = []

        print(f"Synthesizing {len(segments)} segments...")

        for i, segment in enumerate(segments):
            output_path = output_dir / f"{base_name}_seg_{i:03d}.mp3"

            print(f"Synthesizing segment {i+1}/{len(segments)}: {segment['speaker']}")

            success = self.synthesize_segment(
                text=segment["text"],
                speaker=segment["speaker"],
                output_path=output_path
            )

            if success:
                audio_files.append(output_path)
            else:
                print(f"Failed to synthesize segment {i}")

        print(f"Successfully synthesized {len(audio_files)}/{len(segments)} segments")

        return audio_files

    def list_available_voices(self, language_code: str = "en-US") -> List[str]:
        """
        List available voices for a language

        Args:
            language_code: Language code (e.g., "en-US")

        Returns:
            List of voice names
        """
        try:
            voices = self.client.list_voices(language_code=language_code)
            voice_names = [voice.name for voice in voices.voices]
            return voice_names
        except Exception as e:
            print(f"Error listing voices: {e}")
            return []


def main():
    """Test TTS functionality"""
    tts = GoogleTTS()

    # Test with a simple segment
    test_segments = [
        {"speaker": config.HOST_A_NAME, "text": "Hello everyone, welcome to AI Research Digest!"},
        {"speaker": config.HOST_B_NAME, "text": "Thanks for joining us! Today we're discussing an exciting new paper."},
        {"speaker": config.HOST_A_NAME, "text": "That's right! Let's dive in."}
    ]

    output_dir = config.DIST_DIR / "test_audio"
    audio_files = tts.synthesize_script(test_segments, output_dir, "test")

    if audio_files:
        print(f"\n=== TTS Test Complete ===")
        print(f"Generated {len(audio_files)} audio files:")
        for f in audio_files:
            print(f"  - {f}")
    else:
        print("\n=== TTS Test Failed ===")


if __name__ == "__main__":
    main()
