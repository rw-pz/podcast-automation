import os
from pathlib import Path
from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv()

class Config:
    """Configuration class for podcast automation system"""

    # Base paths
    BASE_DIR = Path(__file__).parent.parent
    SRC_DIR = BASE_DIR / "src"
    STATE_DIR = BASE_DIR / os.getenv("STATE_DIR", "src/state")
    DIST_DIR = BASE_DIR / os.getenv("DIST_DIR", "dist")

    # Google API credentials
    GOOGLE_API_KEY = os.getenv("GOOGLE_API_KEY")
    GOOGLE_APPLICATION_CREDENTIALS = os.getenv("GOOGLE_APPLICATION_CREDENTIALS")
    GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-2.5-flash")

    # YouTube OAuth
    YOUTUBE_CLIENT_SECRETS = os.getenv("YOUTUBE_CLIENT_SECRETS")

    # Selection parameters
    BATCH_SIZE = int(os.getenv("BATCH_SIZE", "20"))
    SCORE_THRESHOLD = float(os.getenv("SCORE_THRESHOLD", "7.0"))

    # Two-speaker TTS configuration
    TTS_VOICE_A = os.getenv("TTS_VOICE_A", "en-US-Neural2-C")
    TTS_VOICE_B = os.getenv("TTS_VOICE_B", "en-US-Neural2-F")
    HOST_A_NAME = os.getenv("HOST_A_NAME", "Alex")
    HOST_B_NAME = os.getenv("HOST_B_NAME", "Jordan")

    # Script parameters
    MAX_SCRIPT_LENGTH = int(os.getenv("MAX_SCRIPT_LENGTH", "2000"))
    TARGET_DURATION_MINUTES = int(os.getenv("TARGET_DURATION_MINUTES", "5"))

    # ArXiv search configuration
    ARXIV_SEARCH_MODE = os.getenv("ARXIV_SEARCH_MODE", "keywords")  # "categories" or "keywords"
    ARXIV_CATEGORIES = os.getenv("ARXIV_CATEGORIES", "cs.AI,cs.LG,cs.CL,cs.CV").split(",")
    ARXIV_KEYWORDS = os.getenv(
        "ARXIV_KEYWORDS",
        "artificial intelligence,machine learning,deep learning,neural network,LLM,large language model,transformer,reinforcement learning,computer vision,natural language processing,AI"
    ).split(",")
    ARXIV_DAYS_BACK = int(os.getenv("ARXIV_DAYS_BACK", "30"))

    # State files
    CANDIDATE_STATE_FILE = BASE_DIR / os.getenv(
        "CANDIDATE_STATE_FILE", "src/state/candidate_state.json"
    )
    PROCESSED_IDS_FILE = BASE_DIR / os.getenv(
        "PROCESSED_IDS_FILE", "src/state/processed_ids.json"
    )

    # Cost monitoring
    MONTHLY_BUDGET_USD = float(os.getenv("MONTHLY_BUDGET_USD", "10.0"))
    TTS_COST_PER_1M_CHARS = float(os.getenv("TTS_COST_PER_1M_CHARS", "16.0"))

    # YouTube settings
    YOUTUBE_CATEGORY_ID = os.getenv("YOUTUBE_CATEGORY_ID", "28")
    YOUTUBE_PRIVACY_STATUS = os.getenv("YOUTUBE_PRIVACY_STATUS", "private")
    YOUTUBE_DEFAULT_TAGS = os.getenv(
        "YOUTUBE_DEFAULT_TAGS", "AI,research,podcast,machine learning"
    ).split(",")

    # Podcast metadata
    PODCAST_TITLE = os.getenv("PODCAST_TITLE", "AI Research Digest")
    PODCAST_DESCRIPTION = os.getenv(
        "PODCAST_DESCRIPTION",
        "Automated podcast bringing you the latest AI research papers"
    )
    PODCAST_AUTHOR = os.getenv("PODCAST_AUTHOR", "AI Research Bot")

    # Video visualization settings
    VIDEO_WIDTH = int(os.getenv("VIDEO_WIDTH", "1920"))
    VIDEO_HEIGHT = int(os.getenv("VIDEO_HEIGHT", "1080"))
    VIDEO_FPS = int(os.getenv("VIDEO_FPS", "30"))
    VIDEO_VIZ_STYLE = os.getenv("VIDEO_VIZ_STYLE", "bars")

    # Background image generation (optional - uses Google Imagen)
    ENABLE_BACKGROUND_GENERATION = os.getenv("ENABLE_BACKGROUND_GENERATION", "false").lower() == "true"

    @classmethod
    def ensure_directories(cls):
        """Create necessary directories if they don't exist"""
        cls.STATE_DIR.mkdir(parents=True, exist_ok=True)
        cls.DIST_DIR.mkdir(parents=True, exist_ok=True)

    @classmethod
    def validate(cls):
        """Validate that required configuration is present"""
        errors = []

        if not cls.GOOGLE_API_KEY:
            errors.append("GOOGLE_API_KEY not set")

        if not cls.GOOGLE_APPLICATION_CREDENTIALS:
            errors.append("GOOGLE_APPLICATION_CREDENTIALS not set")

        if errors:
            raise ValueError(f"Configuration errors: {', '.join(errors)}")

        return True


# Create a singleton instance
config = Config()
