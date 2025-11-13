"""
Main orchestration script for podcast automation pipeline
"""
import argparse
import sys
from pathlib import Path
from datetime import datetime

from src.config import config
from src.io.storage_local import Storage
from src.steps.select_arxiv import PaperSelector
from src.steps.upload_pdf import PDFUploader
from src.steps.summarize_script import ScriptGenerator
from src.audio.tts_google import GoogleTTS
from src.audio.mastering import AudioMaster
from src.audio.music_manager import MusicManager
from src.llm.gemini_client import GeminiClient
# Note: YouTubeUploader and VideoVisualizer imported lazily to avoid slow OAuth/matplotlib loading


class PipelineOrchestrator:
    """Orchestrates the full podcast creation pipeline"""

    def __init__(self, upload_youtube: bool = False):
        self.upload_youtube = upload_youtube
        self.storage = Storage()
        self.scored_candidates_cache = None  # Cache scored candidates for retry
        self.gemini_client = GeminiClient(
            api_key=config.GOOGLE_API_KEY,
            model_name=config.GEMINI_MODEL
        )
        self.current_pdf_file = None  # Track currently uploaded PDF for cleanup

    def log(self, message: str, level: str = "INFO"):
        """Log a message with timestamp"""
        timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        print(f"[{timestamp}] [{level}] {message}")

    def update_status(self, arxiv_id: str, status: str, reason: str = None):
        """Update candidate status in state file"""
        self.storage.update_candidate_status(
            config.CANDIDATE_STATE_FILE,
            arxiv_id,
            status,
            reason
        )
        self.log(f"Updated status for {arxiv_id}: {status}")

    def run_selection(self, exclude_ids: list = None, use_cache: bool = False) -> dict:
        """
        Step 1: Select a paper from arXiv

        Args:
            exclude_ids: List of paper IDs to exclude from selection
            use_cache: If True, reuse cached scored candidates instead of re-scoring

        Returns:
            Selected paper dict or None
        """
        self.log("=== STEP 1: Paper Selection ===")

        selector = PaperSelector()

        if use_cache and self.scored_candidates_cache:
            # Reuse cached scores from first attempt
            self.log("Reusing scores from previous attempt (skipping re-scoring)")
            winner, scored_candidates = selector.run_selection_from_cache(
                self.scored_candidates_cache,
                exclude_ids=exclude_ids
            )
        else:
            # First attempt: fetch and score papers
            winner, scored_candidates = selector.run_selection(exclude_ids=exclude_ids)
            # Cache the scored candidates for potential retry
            self.scored_candidates_cache = scored_candidates

        if not winner:
            self.log("No paper selected this run", "WARNING")
            return None

        self.log(f"Selected paper: {winner['arxiv_id']} - {winner['title']}")
        return winner

    def run_pdf_upload(self, paper: dict):
        """
        Step 2: Download PDF and upload to Gemini File API

        Args:
            paper: Paper metadata

        Returns:
            Uploaded file handle or None
        """
        self.log("=== STEP 2: PDF Upload to Gemini ===")

        self.update_status(paper['arxiv_id'], "PROCESSING")

        uploader = PDFUploader()
        pdf_file = uploader.process_paper(paper)

        if not pdf_file:
            self.log("PDF upload failed", "ERROR")
            self.update_status(paper['arxiv_id'], "FAILED", "PDF upload failed")
            return None

        self.log(f"PDF uploaded to Gemini File API: {pdf_file.uri}")

        # Store reference for cleanup later
        self.current_pdf_file = pdf_file

        return pdf_file

    def run_script_generation(self, paper: dict, pdf_file) -> dict:
        """
        Step 3: Generate two-speaker script using Document Understanding

        Args:
            paper: Paper metadata
            pdf_file: Uploaded PDF file handle

        Returns:
            Script data dict or None
        """
        self.log("=== STEP 3: Script Generation with Document Understanding ===")

        # Construct path to locally downloaded PDF for fallback text extraction
        pdf_path = config.DIST_DIR / f"{paper['arxiv_id']}.pdf"

        generator = ScriptGenerator()
        script_data = generator.process_paper(paper, pdf_file, pdf_path=pdf_path)

        if not script_data:
            self.log("Script generation failed", "ERROR")
            self.update_status(paper['arxiv_id'], "FAILED", "Script generation failed")
            return None

        self.log(f"Generated script with {len(script_data['segments'])} segments")
        self.log(f"Estimated cost: ${script_data['estimated_cost']}")

        return script_data

    def cleanup_uploaded_file(self):
        """Clean up uploaded PDF file from Gemini File API"""
        if self.current_pdf_file:
            try:
                self.log("Cleaning up uploaded PDF from Gemini File API...")
                self.gemini_client.delete_file(self.current_pdf_file)
                self.current_pdf_file = None
            except Exception as e:
                self.log(f"Warning: Could not clean up uploaded file: {e}", "WARNING")

    def run_audio_synthesis(self, paper: dict, script_data: dict) -> Path:
        """
        Step 4: Synthesize audio with TTS

        Args:
            paper: Paper metadata
            script_data: Script data with segments

        Returns:
            Path to final audio file or None
        """
        self.log("=== STEP 4: Audio Synthesis ===")

        # Initialize TTS and audio master
        tts = GoogleTTS()
        master = AudioMaster(silence_duration_ms=500)

        # Create segments directory
        segments_dir = config.DIST_DIR / f"{paper['arxiv_id']}_segments"
        segments_dir.mkdir(exist_ok=True)

        # Synthesize all segments
        audio_files = tts.synthesize_script(
            script_data['segments'],
            segments_dir,
            paper['arxiv_id']
        )

        if not audio_files:
            self.log("TTS synthesis failed", "ERROR")
            self.update_status(paper['arxiv_id'], "FAILED", "TTS synthesis failed")
            return None

        self.log(f"Synthesized {len(audio_files)} audio segments")

        # Get random intro/outro music
        music_manager = MusicManager(config.BASE_DIR / "music")
        intro_music = music_manager.get_random_intro()
        outro_music = music_manager.get_random_outro()

        # Master the final episode with music
        output_path = config.DIST_DIR / f"{paper['arxiv_id']}_episode.mp3"
        final_audio = master.master_episode(
            audio_files,
            output_path,
            intro_path=intro_music,
            outro_path=outro_music,
            apply_compression=True
        )

        self.log(f"Final audio saved to {final_audio}")

        # Get duration
        duration = master.get_duration(final_audio)
        self.log(f"Episode duration: {duration:.1f} seconds")

        return final_audio

    def run_video_generation(self, paper: dict, audio_path: Path) -> Path:
        """
        Step 4.5: Generate video with waveform visualization

        Args:
            paper: Paper metadata
            audio_path: Path to audio file

        Returns:
            Path to video file or None
        """
        self.log("=== STEP 4.5: Video Generation ===")

        video_path = config.DIST_DIR / f"{paper['arxiv_id']}_video.mp4"

        # Check if video already exists
        if video_path.exists():
            self.log(f"Video already exists: {video_path}")
            return video_path

        # Import VideoVisualizer lazily to avoid slow matplotlib font loading at startup
        try:
            self.log("Initializing video visualizer (this may take a moment on first run)...")
            from src.audio.video_viz import VideoVisualizer
        except Exception as e:
            self.log(f"Failed to import video visualizer: {e}", "ERROR")
            return None

        # Create video with visualization
        video_title = config.PODCAST_TITLE
        video_subtitle = paper['title'][:80]  # Truncate long titles

        visualizer = VideoVisualizer(
            width=config.VIDEO_WIDTH,
            height=config.VIDEO_HEIGHT,
            fps=config.VIDEO_FPS,
            api_key=config.GOOGLE_API_KEY,
            enable_background_generation=config.ENABLE_BACKGROUND_GENERATION
        )

        self.log(f"Creating video with {config.VIDEO_VIZ_STYLE} visualization...")

        success = visualizer.create_waveform_video(
            audio_path=audio_path,
            output_path=video_path,
            title=video_title,
            subtitle=video_subtitle,
            style=config.VIDEO_VIZ_STYLE
        )

        if not success:
            self.log("Video generation failed", "ERROR")
            return None

        self.log(f"Video created: {video_path}")
        return video_path

    def run_youtube_upload(self, paper: dict, video_path: Path) -> str:
        """
        Step 5: Upload to YouTube

        Args:
            paper: Paper metadata
            video_path: Path to video file

        Returns:
            YouTube video ID or None
        """
        self.log("=== STEP 5: YouTube Upload ===")

        if not self.upload_youtube:
            self.log("YouTube upload skipped (use --upload-youtube to enable)")
            return None

        if not video_path or not video_path.exists():
            self.log("Video file not found", "ERROR")
            return None

        # Lazy import - only load heavy OAuth libraries when actually needed
        from src.steps.upload_youtube import YouTubeUploader
        
        uploader = YouTubeUploader()

        # Upload to YouTube
        # YouTube title limit is 100 characters
        max_paper_title_len = 100 - len(config.PODCAST_TITLE) - 3  # Account for " - "
        paper_title_truncated = paper['title'][:max_paper_title_len] if len(paper['title']) > max_paper_title_len else paper['title']
        title = f"{config.PODCAST_TITLE} - {paper_title_truncated}"

        # Format abstract - show full text if reasonable length, otherwise truncate
        # YouTube description limit is 5000 chars, so we have plenty of room
        abstract_text = paper['abstract']
        max_abstract_len = 2000  # Keep abstract reasonable while allowing full content
        if len(abstract_text) > max_abstract_len:
            abstract_text = abstract_text[:max_abstract_len] + "..."

        # Format authors list - show first 5 authors, then "et al." if more
        authors_list = paper['authors'][:5]
        authors_text = ', '.join(authors_list)
        if len(paper['authors']) > 5:
            authors_text += ', et al.'

        description = f"""{config.PODCAST_TITLE} - Episode about: {paper['title']}

ArXiv ID: {paper['arxiv_id']}
Authors: {authors_text}

Abstract: {abstract_text}

Paper URL: https://arxiv.org/abs/{paper['arxiv_id']}
--
Thank you to arXiv for use of its open access interoperability."""

        video_id = uploader.upload_video(
            video_path,
            title=title,
            description=description,
            tags=config.YOUTUBE_DEFAULT_TAGS,
            privacy_status=config.YOUTUBE_PRIVACY_STATUS
        )

        if video_id:
            self.log(f"Uploaded to YouTube: https://www.youtube.com/watch?v={video_id}")
            return video_id
        else:
            self.log("YouTube upload failed", "ERROR")
            return None

    def run_custom_pdf_pipeline(self, pdf_path: Path):
        """
        Run pipeline with a custom PDF file (skips paper selection)
        
        Args:
            pdf_path: Path to PDF file to process
        """
        self.log("=== STARTING CUSTOM PDF PIPELINE ===")
        self.log(f"Processing PDF: {pdf_path}")
        
        # Ensure directories exist
        config.ensure_directories()
        
        # Create a mock paper metadata
        pdf_name = pdf_path.stem  # filename without extension
        paper = {
            'arxiv_id': f"custom_{pdf_name}",
            'title': pdf_name.replace('_', ' ').title(),
            'authors': ['Unknown'],
            'abstract': 'Custom PDF provided by user',
            'categories': ['custom'],
            'pdf_url': str(pdf_path)
        }
        
        try:
            # Copy PDF to dist directory
            import shutil
            dest_pdf = config.DIST_DIR / f"{paper['arxiv_id']}.pdf"
            shutil.copy(pdf_path, dest_pdf)
            self.log(f"Copied PDF to: {dest_pdf}")
            
            # Upload PDF to Gemini File API
            self.log("=== Uploading PDF to Gemini ===")
            pdf_file = self.gemini_client.upload_pdf(dest_pdf, display_name=pdf_path.name)
            if not pdf_file:
                self.log("PDF upload failed", "ERROR")
                sys.exit(1)
            
            self.current_pdf_file = pdf_file
            self.log(f"PDF uploaded: {pdf_file.uri}")
            
            # Generate script
            script_data = self.run_script_generation(paper, pdf_file)
            if not script_data:
                self.log("Script generation failed", "ERROR")
                self.cleanup_uploaded_file()
                sys.exit(1)
            
            # Synthesize audio
            audio_path = self.run_audio_synthesis(paper, script_data)
            if not audio_path:
                self.log("Audio synthesis failed", "ERROR")
                self.cleanup_uploaded_file()
                sys.exit(1)
            
            # Generate video
            video_path = self.run_video_generation(paper, audio_path)
            if not video_path:
                self.log("Warning: Video generation failed, but continuing...", "WARNING")
            
            # Upload to YouTube (optional)
            video_id = None
            if video_path:
                video_id = self.run_youtube_upload(paper, video_path)
            
            # Clean up
            self.cleanup_uploaded_file()
            
            self.log("=== CUSTOM PDF PIPELINE COMPLETE ===", "SUCCESS")
            self.log(f"Input: {pdf_path}")
            self.log(f"Audio: {audio_path}")
            if video_path:
                self.log(f"Video: {video_path}")
            if video_id:
                self.log(f"YouTube: https://www.youtube.com/watch?v={video_id}")
                
        except Exception as e:
            self.log(f"Pipeline failed with error: {e}", "ERROR")
            import traceback
            traceback.print_exc()
            self.cleanup_uploaded_file()
            sys.exit(1)

    def run_pipeline(self):
        """Run the complete pipeline with automatic retry on failure"""
        self.log("=== STARTING PODCAST AUTOMATION PIPELINE ===")

        # Ensure directories exist
        config.ensure_directories()

        max_attempts = 5  # Try up to 5 different papers
        failed_paper_ids = []
        paper = None

        for attempt in range(max_attempts):
            try:
                if attempt > 0:
                    self.log(f"=== RETRY ATTEMPT {attempt + 1}/{max_attempts} ===", "WARNING")

                # Step 1: Select paper (excluding previously failed ones)
                # On retry, use cached scores to avoid re-scoring all papers
                paper = self.run_selection(exclude_ids=failed_paper_ids, use_cache=(attempt > 0))
                if not paper:
                    self.log("Pipeline complete - no paper selected")
                    return

                # Step 2: Upload PDF to Gemini
                pdf_file = self.run_pdf_upload(paper)
                if not pdf_file:
                    failed_paper_ids.append(paper['arxiv_id'])
                    self.log(f"PDF upload failed, trying next paper...", "WARNING")
                    continue

                # Step 3: Generate script with Document Understanding
                script_data = self.run_script_generation(paper, pdf_file)
                if not script_data:
                    failed_paper_ids.append(paper['arxiv_id'])
                    self.log(f"Script generation failed, trying next paper...", "WARNING")
                    self.cleanup_uploaded_file()
                    continue

                # Step 4: Synthesize audio
                audio_path = self.run_audio_synthesis(paper, script_data)
                if not audio_path:
                    failed_paper_ids.append(paper['arxiv_id'])
                    self.log(f"Audio synthesis failed, trying next paper...", "WARNING")
                    self.cleanup_uploaded_file()
                    continue

                # Step 4.5: Generate video with visualization
                video_path = self.run_video_generation(paper, audio_path)
                if not video_path:
                    self.log("Warning: Video generation failed, but continuing...", "WARNING")

                # Step 5: Upload to YouTube (optional)
                video_id = None
                if video_path:
                    video_id = self.run_youtube_upload(paper, video_path)

                # Clean up uploaded PDF file
                self.cleanup_uploaded_file()

                # Mark as complete
                self.update_status(paper['arxiv_id'], "COMPLETE")
                self.storage.add_processed_id(config.PROCESSED_IDS_FILE, paper['arxiv_id'])

                self.log("=== PIPELINE COMPLETE ===", "SUCCESS")
                self.log(f"Paper: {paper['arxiv_id']}")
                self.log(f"Audio: {audio_path}")
                if video_path:
                    self.log(f"Video: {video_path}")
                if video_id:
                    self.log(f"YouTube: https://www.youtube.com/watch?v={video_id}")

                # Success! Exit the retry loop
                return

            except Exception as e:
                self.log(f"Pipeline failed with error: {e}", "ERROR")
                import traceback
                traceback.print_exc()

                # Clean up uploaded file on error
                self.cleanup_uploaded_file()

                if paper:
                    failed_paper_ids.append(paper['arxiv_id'])
                    if attempt < max_attempts - 1:
                        self.log(f"Trying next paper...", "WARNING")
                        continue

                sys.exit(1)

        self.log(f"Pipeline failed after {max_attempts} attempts", "ERROR")
        sys.exit(1)


def main():
    """Main entry point"""
    parser = argparse.ArgumentParser(
        description="AI Research → Podcast Automation Pipeline"
    )
    parser.add_argument(
        '--upload-youtube',
        action='store_true',
        help='Upload episode to YouTube (requires OAuth setup)'
    )
    parser.add_argument(
        '--validate-config',
        action='store_true',
        help='Validate configuration and exit'
    )
    parser.add_argument(
        '--custom-pdf',
        type=str,
        metavar='PATH',
        help='Process a specific PDF file instead of fetching from arXiv (provide path to PDF)'
    )

    args = parser.parse_args()

    # Validate configuration
    if args.validate_config:
        try:
            config.validate()
            print("Configuration valid!")
            sys.exit(0)
        except ValueError as e:
            print(f"Configuration error: {e}")
            sys.exit(1)

    # Run pipeline
    orchestrator = PipelineOrchestrator(upload_youtube=args.upload_youtube)
    
    if args.custom_pdf:
        # Custom PDF mode
        custom_pdf_path = Path(args.custom_pdf)
        if not custom_pdf_path.exists():
            print(f"Error: PDF file not found: {custom_pdf_path}")
            sys.exit(1)
        
        print(f"Custom PDF mode: {custom_pdf_path}")
        orchestrator.run_custom_pdf_pipeline(custom_pdf_path)
    else:
        # Normal mode (fetch from arXiv)
        orchestrator.run_pipeline()


if __name__ == "__main__":
    main()
