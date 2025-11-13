"""
Video visualization generator for podcast audio
Creates engaging visual animations using free tools (ffmpeg, matplotlib, PIL)
Optionally generates AI background images using Google Imagen
"""
import subprocess
import os
from pathlib import Path
from typing import Optional, Tuple
import numpy as np
from scipy.io import wavfile
from PIL import Image, ImageDraw, ImageFont, ImageEnhance

# Configure matplotlib before importing pyplot to avoid slow font scanning
import matplotlib
matplotlib.use('Agg')  # Non-interactive backend

# Set matplotlib to use a simple font setup to avoid scanning system fonts
os.environ['MPLCONFIGDIR'] = '/tmp/matplotlib_cache'
matplotlib.rcParams['font.family'] = 'DejaVu Sans'  # Use a common font
matplotlib.rcParams['font.sans-serif'] = ['DejaVu Sans', 'Arial', 'sans-serif']

import matplotlib.pyplot as plt
from pydub import AudioSegment


class VideoVisualizer:
    """Generate video visualizations for podcast audio"""

    def __init__(
        self,
        width: int = 1920,
        height: int = 1080,
        fps: int = 30,
        background_color: Tuple[int, int, int] = (20, 20, 30),
        api_key: Optional[str] = None,
        enable_background_generation: bool = False
    ):
        """
        Initialize video visualizer

        Args:
            width: Video width in pixels
            height: Video height in pixels
            fps: Frames per second
            background_color: RGB tuple for background (used if no image generated)
            api_key: Google API key for Imagen (optional, for background generation)
            enable_background_generation: Whether to generate AI backgrounds
        """
        self.width = width
        self.height = height
        self.fps = fps
        self.background_color = background_color
        self.api_key = api_key
        self.enable_background_generation = enable_background_generation and api_key is not None

    def _audio_to_wav(self, audio_path: Path, wav_path: Path) -> bool:
        """Convert audio to WAV format for processing"""
        try:
            audio = AudioSegment.from_file(str(audio_path))
            audio.export(str(wav_path), format="wav")
            return True
        except Exception as e:
            print(f"Error converting audio: {e}")
            return False

    def _load_audio_data(self, wav_path: Path) -> Tuple[np.ndarray, int]:
        """Load audio data and sample rate from WAV file"""
        sample_rate, data = wavfile.read(str(wav_path))

        # Convert to mono if stereo
        if len(data.shape) > 1:
            data = data.mean(axis=1)

        # Normalize
        data = data.astype(np.float32)
        if data.max() > 0:
            data = data / np.abs(data).max()

        return data, sample_rate

    def _generate_background_image(self, topic: str, output_path: Path) -> Optional[Path]:
        """
        Generate a background image using Google Gemini based on topic
        Uses the nano-banana approach with gemini-2.5-flash-image model

        Args:
            topic: Topic/title to base the image on
            output_path: Where to save the generated image

        Returns:
            Path to generated image, or None if generation failed
        """
        if not self.enable_background_generation or not self.api_key:
            return None

        try:
            from google import genai
            from google.genai import types
            import mimetypes

            print(f"Generating background image for topic: {topic}")

            # Create a prompt that's abstract and visually appealing
            # Give AI more creative freedom to generate diverse backgrounds
            prompt = (
                f"Create a unique, abstract artistic background inspired by the concept: {topic}. "
                f"Be creative and diverse in your interpretation - use colors, patterns, and visual metaphors "
                f"that relate to this topic. Style can vary: could be minimalist, bold, organic, geometric, "
                f"fluid, or cosmic - whatever best captures the essence of the subject. "
                f"Make it visually striking and suitable as a podcast video background. "
                f"No text, words, or readable symbols in the image."
            )

            # Initialize client with API key (nano-banana pattern)
            client = genai.Client(api_key=self.api_key)

            # Model configuration (using flash-image like nano-banana)
            model = "gemini-2.5-flash-image"
            contents = [
                types.Content(
                    role="user",
                    parts=[
                        types.Part.from_text(text=prompt),
                    ],
                ),
            ]

            # Configure for image generation
            generate_content_config = types.GenerateContentConfig(
                response_modalities=["IMAGE"],  # Only need image, not text
                image_config=types.ImageConfig(
                    image_size="1K",  # 1024x1024 resolution
                ),
            )

            print("Calling Gemini image generation API...")

            # Use streaming API (nano-banana pattern)
            image_saved = False
            for chunk in client.models.generate_content_stream(
                model=model,
                contents=contents,
                config=generate_content_config,
            ):
                if (
                    chunk.candidates is None
                    or chunk.candidates[0].content is None
                    or chunk.candidates[0].content.parts is None
                ):
                    continue

                # Extract image data
                if (chunk.candidates[0].content.parts[0].inline_data and
                    chunk.candidates[0].content.parts[0].inline_data.data):

                    inline_data = chunk.candidates[0].content.parts[0].inline_data
                    data_buffer = inline_data.data

                    # Determine file extension from MIME type
                    file_extension = mimetypes.guess_extension(inline_data.mime_type)
                    if file_extension:
                        # Update output path with correct extension
                        output_path = output_path.with_suffix(file_extension)

                    # Save binary image data
                    with open(output_path, "wb") as f:
                        f.write(data_buffer)

                    print(f"✓ Background image generated: {output_path}")
                    image_saved = True
                    break

            if image_saved:
                return output_path
            else:
                print("⚠ No image data in response")
                return None

        except ImportError as e:
            print(f"⚠ Required package not found: {e}")
            print("Install with: pip install google-genai")
            return None
        except Exception as e:
            print(f"⚠ Failed to generate background image: {e}")
            import traceback
            traceback.print_exc()
            return None

    def create_waveform_video(
        self,
        audio_path: Path,
        output_path: Path,
        title: str = "",
        subtitle: str = "",
        style: str = "bars"  # "bars", "line", "circular"
    ) -> bool:
        """
        Create video with waveform visualization

        Args:
            audio_path: Path to audio file
            output_path: Path for output video
            title: Title text to display
            subtitle: Subtitle text to display
            style: Visualization style

        Returns:
            True if successful
        """
        print(f"Generating {style} waveform video...")

        # Generate background image if enabled
        background_image_path = None
        if self.enable_background_generation and subtitle:
            # Use subtitle (paper title) as the topic for image generation
            bg_image_path = output_path.parent / f"{output_path.stem}_background.png"
            background_image_path = self._generate_background_image(subtitle, bg_image_path)

        # Convert audio to WAV
        temp_wav = audio_path.parent / f"{audio_path.stem}_temp.wav"
        if not self._audio_to_wav(audio_path, temp_wav):
            return False

        try:
            # Load audio data
            audio_data, sample_rate = self._load_audio_data(temp_wav)
            duration = len(audio_data) / sample_rate
            num_frames = int(duration * self.fps)

            # Create frames directory
            frames_dir = output_path.parent / f"{output_path.stem}_frames"
            frames_dir.mkdir(exist_ok=True)

            print(f"Generating {num_frames} frames...")

            # Generate frames
            if style == "bars":
                self._generate_bar_frames(
                    audio_data, sample_rate, num_frames,
                    frames_dir, title, subtitle, background_image_path
                )
            elif style == "line":
                self._generate_line_frames(
                    audio_data, sample_rate, num_frames,
                    frames_dir, title, subtitle, background_image_path
                )
            elif style == "circular":
                self._generate_circular_frames(
                    audio_data, sample_rate, num_frames,
                    frames_dir, title, subtitle, background_image_path
                )
            else:
                print(f"Unknown style: {style}")
                return False

            # Combine frames with audio using ffmpeg
            success = self._combine_frames_with_audio(
                frames_dir, audio_path, output_path
            )

            # Cleanup
            temp_wav.unlink()
            import shutil
            shutil.rmtree(frames_dir)

            return success

        except Exception as e:
            print(f"Error creating waveform video: {e}")
            import traceback
            traceback.print_exc()
            if temp_wav.exists():
                temp_wav.unlink()
            return False

    def _generate_bar_frames(
        self,
        audio_data: np.ndarray,
        sample_rate: int,
        num_frames: int,
        frames_dir: Path,
        title: str,
        subtitle: str,
        background_image_path: Optional[Path] = None
    ) -> None:
        """Generate bar-style waveform frames"""
        samples_per_frame = len(audio_data) // num_frames
        num_bars = 64

        # Load and prepare background image if provided
        background_img = None
        if background_image_path and background_image_path.exists():
            try:
                background_img = Image.open(background_image_path)
                # Resize to video dimensions
                background_img = background_img.resize((self.width, self.height), Image.Resampling.LANCZOS)
                # Darken the background so text and waveform stand out
                enhancer = ImageEnhance.Brightness(background_img)
                background_img = enhancer.enhance(0.4)  # 40% brightness
                print("✓ Background image loaded and prepared")
            except Exception as e:
                print(f"⚠ Failed to load background image: {e}")
                background_img = None

        for frame_idx in range(num_frames):
            # Create image with background
            if background_img:
                img = background_img.copy()
            else:
                img = Image.new('RGB', (self.width, self.height), self.background_color)
            draw = ImageDraw.Draw(img)

            # Get audio chunk for this frame
            start_sample = frame_idx * samples_per_frame
            end_sample = start_sample + samples_per_frame
            chunk = audio_data[start_sample:end_sample]

            if len(chunk) > 0:
                # Calculate bar heights using FFT
                fft = np.fft.fft(chunk)
                magnitudes = np.abs(fft[:len(fft)//2])

                # Group into bars
                bars_per_chunk = len(magnitudes) // num_bars
                bar_heights = []
                for i in range(num_bars):
                    chunk_start = i * bars_per_chunk
                    chunk_end = chunk_start + bars_per_chunk
                    bar_heights.append(np.mean(magnitudes[chunk_start:chunk_end]))

                # Normalize bar heights
                if max(bar_heights) > 0:
                    bar_heights = np.array(bar_heights) / max(bar_heights)

                # Draw bars
                bar_width = self.width // (num_bars + 4)
                bar_spacing = bar_width + 4
                max_bar_height = self.height // 2
                y_center = self.height // 2

                for i, height in enumerate(bar_heights):
                    x = (self.width - num_bars * bar_spacing) // 2 + i * bar_spacing
                    bar_h = int(height * max_bar_height)

                    # Gradient color based on height
                    color_intensity = int(height * 255)
                    color = (100 + color_intensity//2, 150 + color_intensity//2, 255)

                    # Draw symmetrical bars
                    draw.rectangle(
                        [x, y_center - bar_h, x + bar_width, y_center + bar_h],
                        fill=color
                    )

            # Add text
            self._add_text(draw, title, subtitle)

            # Save frame
            frame_path = frames_dir / f"frame_{frame_idx:06d}.png"
            img.save(frame_path)

            if (frame_idx + 1) % 100 == 0:
                print(f"  Generated {frame_idx + 1}/{num_frames} frames")

    def _generate_line_frames(
        self,
        audio_data: np.ndarray,
        sample_rate: int,
        num_frames: int,
        frames_dir: Path,
        title: str,
        subtitle: str,
        background_image_path: Optional[Path] = None
    ) -> None:
        """Generate line-style waveform frames"""
        samples_per_frame = len(audio_data) // num_frames
        window_samples = sample_rate // 20  # Show 50ms of audio

        # Load and prepare background image if provided
        background_img = None
        if background_image_path and background_image_path.exists():
            try:
                background_img = Image.open(background_image_path)
                background_img = background_img.resize((self.width, self.height), Image.Resampling.LANCZOS)
                enhancer = ImageEnhance.Brightness(background_img)
                background_img = enhancer.enhance(0.4)
                print("✓ Background image loaded for line visualization")
            except Exception as e:
                print(f"⚠ Failed to load background image: {e}")
                background_img = None

        for frame_idx in range(num_frames):
            if background_img:
                # Use PIL with background image
                img = background_img.copy()
                draw = ImageDraw.Draw(img)

                # Get audio window for this frame
                center_sample = frame_idx * samples_per_frame
                start_sample = max(0, center_sample - window_samples//2)
                end_sample = min(len(audio_data), center_sample + window_samples//2)
                chunk = audio_data[start_sample:end_sample]

                # Draw waveform as line on PIL image
                if len(chunk) > 0:
                    # Downsample for drawing
                    points_to_draw = 500
                    if len(chunk) > points_to_draw:
                        indices = np.linspace(0, len(chunk)-1, points_to_draw, dtype=int)
                        chunk = chunk[indices]

                    # Convert to screen coordinates
                    y_scale = self.height * 0.3  # Use 30% of height for waveform
                    y_center = self.height // 2
                    x_scale = self.width * 0.8 / len(chunk)
                    x_offset = self.width * 0.1

                    points = [(int(i * x_scale + x_offset), int(y_center - chunk[i] * y_scale)) for i in range(len(chunk))]

                    # Draw filled polygon
                    baseline_points = [(points[-1][0], y_center), (points[0][0], y_center)]
                    draw.polygon(points + baseline_points, fill=(100, 170, 255, 80))

                    # Draw line
                    draw.line(points, fill=(100, 170, 255), width=2)

                # Add text
                self._add_text(draw, title, subtitle)

                # Save frame
                frame_path = frames_dir / f"frame_{frame_idx:06d}.png"
                img.save(frame_path)
            else:
                # Use matplotlib (original method)
                fig, ax = plt.subplots(figsize=(self.width/100, self.height/100), dpi=100)
                fig.patch.set_facecolor(tuple(c/255 for c in self.background_color))
                ax.set_facecolor(tuple(c/255 for c in self.background_color))

                # Get audio window for this frame
                center_sample = frame_idx * samples_per_frame
                start_sample = max(0, center_sample - window_samples//2)
                end_sample = min(len(audio_data), center_sample + window_samples//2)
                chunk = audio_data[start_sample:end_sample]

                # Plot waveform
                x = np.linspace(0, len(chunk), len(chunk))
                ax.plot(x, chunk, color='#66AAFF', linewidth=2)
                ax.fill_between(x, chunk, 0, alpha=0.3, color='#66AAFF')

                # Styling
                ax.set_xlim(0, window_samples)
                ax.set_ylim(-1, 1)
                ax.axis('off')

                # Add title
                if title:
                    fig.text(0.5, 0.95, title, ha='center', va='top',
                            fontsize=40, color='white', weight='bold')
                if subtitle:
                    fig.text(0.5, 0.90, subtitle, ha='center', va='top',
                            fontsize=24, color='lightgray')

                # Save frame
                frame_path = frames_dir / f"frame_{frame_idx:06d}.png"
                plt.savefig(frame_path, facecolor=fig.get_facecolor(), bbox_inches='tight', pad_inches=0.1)
                plt.close(fig)

            if (frame_idx + 1) % 100 == 0:
                print(f"  Generated {frame_idx + 1}/{num_frames} frames")

    def _generate_circular_frames(
        self,
        audio_data: np.ndarray,
        sample_rate: int,
        num_frames: int,
        frames_dir: Path,
        title: str,
        subtitle: str,
        background_image_path: Optional[Path] = None
    ) -> None:
        """Generate circular waveform frames"""
        samples_per_frame = len(audio_data) // num_frames
        num_bars = 120

        # Load and prepare background image if provided
        background_img = None
        if background_image_path and background_image_path.exists():
            try:
                background_img = Image.open(background_image_path)
                background_img = background_img.resize((self.width, self.height), Image.Resampling.LANCZOS)
                enhancer = ImageEnhance.Brightness(background_img)
                background_img = enhancer.enhance(0.4)
                print("✓ Background image loaded for circular visualization")
            except Exception as e:
                print(f"⚠ Failed to load background image: {e}")
                background_img = None

        for frame_idx in range(num_frames):
            # Create image with background
            if background_img:
                img = background_img.copy()
            else:
                img = Image.new('RGB', (self.width, self.height), self.background_color)
            draw = ImageDraw.Draw(img)

            # Get audio chunk
            start_sample = frame_idx * samples_per_frame
            end_sample = start_sample + samples_per_frame
            chunk = audio_data[start_sample:end_sample]

            if len(chunk) > 0:
                # Calculate magnitudes using FFT
                fft = np.fft.fft(chunk)
                magnitudes = np.abs(fft[:len(fft)//2])

                # Group into bars
                bars_per_chunk = len(magnitudes) // num_bars
                bar_heights = []
                for i in range(num_bars):
                    chunk_start = i * bars_per_chunk
                    chunk_end = chunk_start + bars_per_chunk
                    bar_heights.append(np.mean(magnitudes[chunk_start:chunk_end]))

                # Normalize
                if max(bar_heights) > 0:
                    bar_heights = np.array(bar_heights) / max(bar_heights)

                # Draw circular bars
                center_x = self.width // 2
                center_y = self.height // 2
                base_radius = min(self.width, self.height) // 4
                max_bar_length = min(self.width, self.height) // 4

                for i, height in enumerate(bar_heights):
                    angle = (i / num_bars) * 2 * np.pi
                    bar_length = height * max_bar_length

                    # Start and end points
                    start_x = center_x + int(base_radius * np.cos(angle))
                    start_y = center_y + int(base_radius * np.sin(angle))
                    end_x = center_x + int((base_radius + bar_length) * np.cos(angle))
                    end_y = center_y + int((base_radius + bar_length) * np.sin(angle))

                    # Color gradient
                    color_intensity = int(height * 255)
                    color = (100 + color_intensity//2, 150 + color_intensity//2, 255)

                    draw.line([start_x, start_y, end_x, end_y], fill=color, width=3)

            # Add text
            self._add_text(draw, title, subtitle)

            # Save frame
            frame_path = frames_dir / f"frame_{frame_idx:06d}.png"
            img.save(frame_path)

            if (frame_idx + 1) % 100 == 0:
                print(f"  Generated {frame_idx + 1}/{num_frames} frames")

    def _add_text(self, draw: ImageDraw.Draw, title: str, subtitle: str) -> None:
        """Add text overlay to image"""
        pass

    def _combine_frames_with_audio(
        self,
        frames_dir: Path,
        audio_path: Path,
        output_path: Path
    ) -> bool:
        """Combine frames with audio using ffmpeg"""
        try:
            cmd = [
                'ffmpeg', '-y',
                '-framerate', str(self.fps),
                '-pattern_type', 'glob',
                '-i', str(frames_dir / 'frame_*.png'),
                '-i', str(audio_path),
                '-c:v', 'libx264',
                '-preset', 'medium',
                '-crf', '23',
                '-c:a', 'aac',
                '-b:a', '192k',
                '-pix_fmt', 'yuv420p',
                '-shortest',
                str(output_path)
            ]

            print("Combining frames with audio...")
            result = subprocess.run(cmd, capture_output=True, text=True)

            if result.returncode == 0:
                print(f"Video created: {output_path}")
                return True
            else:
                print(f"ffmpeg error: {result.stderr}")
                return False

        except FileNotFoundError:
            print("Error: ffmpeg not found. Please install ffmpeg.")
            return False
        except Exception as e:
            print(f"Error combining frames: {e}")
            return False


def main():
    """Test video visualization"""
    from src.config import config

    # Find a test audio file
    audio_files = list(config.DIST_DIR.glob("*_episode.mp3"))
    if not audio_files:
        print("No audio files found in dist/")
        return

    audio_path = audio_files[0]
    print(f"Testing with: {audio_path}")

    visualizer = VideoVisualizer()

    # Test each style
    for style in ["bars", "line", "circular"]:
        output_path = config.DIST_DIR / f"test_video_{style}.mp4"
        print(f"\nGenerating {style} style video...")

        success = visualizer.create_waveform_video(
            audio_path=audio_path,
            output_path=output_path,
            title="AI Research Digest",
            subtitle="Podcast Visualization Test",
            style=style
        )

        if success:
            print(f"✓ {style} video created: {output_path}")
        else:
            print(f"✗ Failed to create {style} video")


if __name__ == "__main__":
    main()
