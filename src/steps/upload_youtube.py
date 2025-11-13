"""
YouTube upload functionality with OAuth authentication
"""
import os
from pathlib import Path
from typing import Optional, Dict, Any
import pickle

from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload
from googleapiclient.errors import HttpError

from src.config import config
# Note: VideoVisualizer imported lazily to avoid slow scipy/matplotlib loading


# OAuth scopes for YouTube upload
SCOPES = [
    'https://www.googleapis.com/auth/youtube.upload',
    'https://www.googleapis.com/auth/youtube.readonly'  # For channel verification
]


class YouTubeUploader:
    """Handles YouTube video uploads with OAuth"""

    def __init__(self):
        self.credentials = None
        self.youtube = None
        self.token_file = config.STATE_DIR / "youtube_token.pickle"

    def authenticate(self) -> bool:
        """
        Authenticate with YouTube using OAuth

        Returns:
            True if successful
        """
        creds = None

        # Load cached credentials
        if self.token_file.exists():
            with open(self.token_file, 'rb') as token:
                creds = pickle.load(token)

        # If no valid credentials, do OAuth flow
        if not creds or not creds.valid:
            if creds and creds.expired and creds.refresh_token:
                print("Refreshing access token...")
                creds.refresh(Request())
            else:
                if not config.YOUTUBE_CLIENT_SECRETS:
                    print("Error: YOUTUBE_CLIENT_SECRETS not configured")
                    return False

                client_secrets_path = Path(config.YOUTUBE_CLIENT_SECRETS)
                if not client_secrets_path.exists():
                    print(f"Error: Client secrets file not found: {client_secrets_path}")
                    return False

                print("Starting OAuth flow...")
                flow = InstalledAppFlow.from_client_secrets_file(
                    str(client_secrets_path),
                    SCOPES
                )
                creds = flow.run_local_server(port=0, open_browser=False)

            # Save credentials for next time
            with open(self.token_file, 'wb') as token:
                pickle.dump(creds, token)

        self.credentials = creds
        self.youtube = build('youtube', 'v3', credentials=creds)

        print("YouTube authentication successful")

        # Verify which channel we're authenticated to
        try:
            channels_response = self.youtube.channels().list(
                part='snippet',
                mine=True
            ).execute()

            if channels_response.get('items'):
                channel = channels_response['items'][0]
                channel_title = channel['snippet']['title']
                channel_id = channel['id']
                channel_url = f"https://www.youtube.com/channel/{channel_id}"
                print(f"✓ Authenticated as: {channel_title}")
                print(f"✓ Channel URL: {channel_url}")
            else:
                print("Warning: No YouTube channel found for this account")
        except Exception as e:
            print(f"Note: Could not verify channel (you may not have a YouTube channel yet): {e}")

        return True

    def upload_video(
        self,
        video_path: Path,
        title: str,
        description: str,
        tags: list = None,
        category_id: str = None,
        privacy_status: str = "private"
    ) -> Optional[str]:
        """
        Upload video to YouTube

        Args:
            video_path: Path to video file
            title: Video title
            description: Video description
            tags: List of tags
            category_id: YouTube category ID
            privacy_status: "private", "unlisted", or "public"

        Returns:
            Video ID if successful, None otherwise
        """
        if not self.youtube:
            if not self.authenticate():
                return None

        if not video_path.exists():
            print(f"Error: Video file not found: {video_path}")
            return None

        # Check file size (YouTube limit is 256GB for verified accounts, 128GB for unverified)
        # We'll warn if file is over 2GB (which is unusually large for a podcast)
        file_size_mb = video_path.stat().st_size / (1024 * 1024)
        print(f"Video file size: {file_size_mb:.2f} MB")

        if file_size_mb > 2048:  # 2GB
            print(f"Warning: Video file is very large ({file_size_mb:.2f} MB). Upload may take a while.")

        if file_size_mb > 128 * 1024:  # 128GB
            print(f"Error: Video file exceeds YouTube's unverified account limit (128GB)")
            return None

        try:
            # Prepare metadata
            body = {
                'snippet': {
                    'title': title,
                    'description': description,
                    'tags': tags or config.YOUTUBE_DEFAULT_TAGS,
                    'categoryId': category_id or config.YOUTUBE_CATEGORY_ID
                },
                'status': {
                    'privacyStatus': privacy_status,
                    'selfDeclaredMadeForKids': False
                }
            }

            # Create media upload
            # Use 10MB chunks for better progress tracking and reliability with large files
            media = MediaFileUpload(
                str(video_path),
                mimetype='video/mp4',
                chunksize=10 * 1024 * 1024,  # 10MB chunks
                resumable=True
            )

            print(f"Uploading video: {title}")
            print(f"File: {video_path}")
            print(f"Privacy: {privacy_status}")

            # Execute upload
            request = self.youtube.videos().insert(
                part=','.join(body.keys()),
                body=body,
                media_body=media
            )

            response = None
            while response is None:
                status, response = request.next_chunk()
                if status:
                    progress = int(status.progress() * 100)
                    print(f"Upload progress: {progress}%")

            video_id = response['id']
            video_url = f"https://www.youtube.com/watch?v={video_id}"

            print(f"Upload successful!")
            print(f"Video ID: {video_id}")
            print(f"Video URL: {video_url}")

            return video_id

        except HttpError as e:
            print(f"HTTP error occurred: {e}")
            if e.resp.status in [403, 401]:
                print("Authentication error. Try deleting youtube_token.pickle and re-authenticating.")
            elif e.resp.status == 400:
                print("Bad request. Check video file format and metadata.")
            elif e.resp.status == 429:
                print("Rate limit exceeded. Try again later.")
            return None
        except Exception as e:
            print(f"Error uploading video: {e}")
            import traceback
            traceback.print_exc()
            return None

    def create_audio_video(
        self,
        audio_path: Path,
        output_path: Path,
        title: str = "",
        subtitle: str = "",
        use_visualization: bool = True,
        viz_style: str = "bars"
    ) -> bool:
        """
        Create a video from audio file with waveform visualization

        Note: Requires ffmpeg to be installed

        Args:
            audio_path: Path to audio file
            output_path: Path for output video
            title: Title text to display
            subtitle: Subtitle text to display
            use_visualization: If True, use waveform visualization; if False, use static background
            viz_style: Visualization style ("bars", "line", "circular")

        Returns:
            True if successful
        """
        import subprocess

        try:
            if use_visualization:
                # Import VideoVisualizer lazily to avoid slow scipy/matplotlib loading
                from src.audio.video_viz import VideoVisualizer

                # Create video with waveform visualization
                print(f"Creating video with {viz_style} visualization...")
                visualizer = VideoVisualizer(
                    width=config.VIDEO_WIDTH,
                    height=config.VIDEO_HEIGHT,
                    fps=config.VIDEO_FPS,
                    api_key=config.GOOGLE_API_KEY,
                    enable_background_generation=config.ENABLE_BACKGROUND_GENERATION
                )

                success = visualizer.create_waveform_video(
                    audio_path=audio_path,
                    output_path=output_path,
                    title=title,
                    subtitle=subtitle,
                    style=viz_style
                )

                if success:
                    print(f"Video created: {output_path}")
                return success

            else:
                # Fallback: Create video with black background
                print("Creating video with static background...")
                cmd = [
                    'ffmpeg', '-y',
                    '-f', 'lavfi',
                    '-i', 'color=c=black:s=1280x720',
                    '-i', str(audio_path),
                    '-c:v', 'libx264',
                    '-c:a', 'aac',
                    '-b:a', '192k',
                    '-shortest',
                    str(output_path)
                ]

                subprocess.run(cmd, check=True, capture_output=True)
                print(f"Video created: {output_path}")
                return True

        except subprocess.CalledProcessError as e:
            print(f"Error creating video: {e}")
            return False
        except FileNotFoundError:
            print("Error: ffmpeg not found. Please install ffmpeg.")
            return False
        except Exception as e:
            print(f"Error creating video: {e}")
            import traceback
            traceback.print_exc()
            return False


def main():
    """Test YouTube upload functionality by uploading the latest video from dist/"""
    uploader = YouTubeUploader()

    if not uploader.authenticate():
        print("\n=== YouTube Authentication Failed ===")
        return

    print("\n=== YouTube Authentication Successful ===")
    print("Attempting to upload a video...")

    # Find the latest video file in the dist directory
    dist_dir = Path(config.DIST_DIR)
    video_files = list(dist_dir.glob("*.mp4"))
    if not video_files:
        print(f"Error: No .mp4 files found in {dist_dir}")
        return

    # Get the most recently modified video file
    latest_video = max(video_files, key=lambda p: p.stat().st_mtime)
    print(f"Found video to upload: {latest_video}")

    # Create a more descriptive title and description
    # Extract paper title from filename, e.g., "custom_Paper_Title_video"
    paper_title_raw = latest_video.stem

    # Remove prefixes/suffixes
    if paper_title_raw.startswith('custom_'):
        paper_title_raw = paper_title_raw[len('custom_'):]
    if paper_title_raw.endswith('_video'):
        paper_title_raw = paper_title_raw[:-len('_video')]
    elif paper_title_raw.endswith('_episode'):
        paper_title_raw = paper_title_raw[:-len('_episode')]

    # Sanitize and format
    paper_title = paper_title_raw.replace('_', ' ').replace('-', ' ')

    # Construct the final title (max 100 chars for YouTube)
    max_paper_title_len = 100 - len(config.PODCAST_TITLE) - 3  # Account for " - "
    paper_title_truncated = paper_title[:max_paper_title_len] if len(paper_title) > max_paper_title_len else paper_title
    title = f"{config.PODCAST_TITLE} - {paper_title_truncated}"

    description = f"""{config.PODCAST_TITLE} - Episode about: {paper_title}

This episode was automatically generated by the "AI Research to Podcast" project, a fully automated pipeline that transforms AI research papers from arXiv into engaging two-speaker podcast episodes.

The system automatically:
- Fetches and scores recent AI papers from arXiv
- Generates a conversational script using Google Gemini
- Synthesizes audio with two distinct voices using Google Cloud Text-to-Speech
- Creates and uploads the final video
--
Thank you to arXiv for use of its open access interoperability."""
    
    # Use "private" or "unlisted" for testing
    privacy_status = config.YOUTUBE_PRIVACY_STATUS or "private"

    # Upload the video
    uploader.upload_video(
        video_path=latest_video,
        title=title,
        description=description,
        tags=config.YOUTUBE_DEFAULT_TAGS,
        privacy_status=privacy_status
    )


if __name__ == "__main__":
    main()
