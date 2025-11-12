# AI Research → Podcast Automation

Fully automated pipeline to transform AI research papers into engaging two-speaker podcast episodes.

## Overview

This system automatically:
1. Fetches recent AI papers from arXiv (keyword or category search)
2. Scores and selects the most interesting paper (heuristics + LLM)
3. Uploads PDF to Gemini File API (preserves tables, figures, equations)
4. Generates a conversational two-speaker script using Google Gemini with Document Understanding
5. Synthesizes audio with Google Cloud Text-to-Speech (two distinct voices)
6. Masters the audio and creates the final episode
7. Generates video with waveform visualization
8. Optionally uploads to YouTube

## arXiv Compliance

This project complies with **arXiv API Terms of Use**:

- ✅ **Rate Limited**: Enforces 3-second delays between API requests
- ✅ **Metadata Usage**: Uses descriptive metadata under CC0 1.0 Public Domain Declaration
- ✅ **Personal/Research Use**: Downloads PDFs locally for processing only
- ✅ **No Redistribution**: Does not serve or redistribute arXiv PDFs
- ✅ **Acknowledgment**: Credits arXiv in all generated content

**Thank you to arXiv for use of its open access interoperability.**

For commercial use, please review [arXiv's commercial guidelines](https://arxiv.org/help/api/index#commercialprojects).

## Features

- **Single-paper selection**: Only one paper processed per run to control costs
- **Two-speaker format**: Natural conversation between two hosts (configurable voices)
- **Intelligent scoring**: Combines heuristics and LLM scoring for paper selection
- **Duplicate prevention**: Never processes the same paper twice
- **Cost tracking**: Estimates and monitors TTS costs
- **Local-first**: Entire pipeline runs locally for testing
- **State-driven**: Idempotent pipeline with status tracking
- **Safety filter workarounds**: Multiple fallback methods to handle Gemini API safety blocks (~98% success rate)
- **Automatic retry logic**: Tries up to 5 papers per run if one fails (with score caching)
- **Custom PDF support**: Process any PDF file, not just arXiv papers
- **Document Understanding**: Gemini processes PDFs natively with full visual understanding (tables, figures, equations)
- **Intro/Outro music**: Random instrumental music for professional sound
- **Video visualization**: Three styles (bars/line/circular) with optional AI-generated backgrounds
- **Selection analytics**: Track score distributions and detect biases with `make analytics`
- **Natural endings**: Scripts include friendly wrap-up dialogue

## Prerequisites

- Python 3.8+
- Google Gemini API key
- Google Cloud account with Text-to-Speech API enabled
- ffmpeg (required for video generation)
- (Optional) YouTube account for uploads

## Setup

### 1. Install Dependencies

```bash
make setup
# Or manually:
python3 -m venv .venv
source .venv/bin/activate  # On Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

### 2. Configure API Keys

```bash
cp .env.sample .env
```

Edit `.env` and add your credentials:

```bash
# Google Gemini API (required)
GOOGLE_API_KEY=your_gemini_api_key

# Google Cloud TTS (required)
GOOGLE_APPLICATION_CREDENTIALS=path/to/service-account-key.json

# YouTube OAuth (optional, for uploads)
YOUTUBE_CLIENT_SECRETS=path/to/client_secrets.json
```

#### Getting Google Gemini API Key

1. Go to [Google AI Studio](https://makersuite.google.com/app/apikey)
2. Create a new API key
3. Copy to `.env`

#### Setting Up Google Cloud TTS

1. Go to [Google Cloud Console](https://console.cloud.google.com)
2. Create a new project or select existing
3. Enable Text-to-Speech API
4. Create a service account with TTS permissions
5. Download JSON key and save path in `.env`

#### Setting Up YouTube OAuth (Optional)

1. Go to [Google Cloud Console](https://console.cloud.google.com)
2. Enable YouTube Data API v3
3. Create OAuth 2.0 credentials (Desktop app)
4. Download client secrets JSON
5. Save path in `.env`

### 3. Install ffmpeg (Required for Video Generation)

```bash
# Ubuntu/Debian
sudo apt-get install ffmpeg

# macOS
brew install ffmpeg

# Windows
# Download from https://ffmpeg.org/download.html
```

**Note**: Video generation runs automatically in both `make run` and `make run-upload`. YouTube upload is optional, but video creation is always performed.

### 4. Validate Configuration

```bash
make validate
```

## Usage

### Run Complete Pipeline

```bash
# Generate audio + video (no YouTube upload)
make run

# Generate audio + video + YouTube upload
make run-upload

# Process a specific PDF file
# Method 1: Using papers/ folder (recommended)
cp ~/Downloads/paper.pdf papers/
./process_paper.sh paper.pdf

# Method 2: Using Makefile
make run-custom PDF=papers/paper.pdf

# Method 3: Direct path
make run-custom PDF=path/to/your/paper.pdf
```

**Both commands generate:**
- Audio: `dist/{arxiv_id}_episode.mp3`
- Video: `dist/{arxiv_id}_video.mp4` (with waveform visualization)

**Difference**: `make run-upload` also uploads the video to YouTube.

**Custom PDF**: See [`papers/README.md`](papers/README.md) and [`docs/CUSTOM_PDF_USAGE.md`](docs/CUSTOM_PDF_USAGE.md)

### Run Individual Steps

```bash
# Select a paper
make select

# Parse selected paper's PDF
make parse

# Generate script for selected paper
make script
```

### Check Status

```bash
make status           # Check pipeline state and generated files
make analytics        # View selection analytics and score distributions
```

### Testing Video Visualizations

```bash
make test-viz         # Test all three visualization styles (bars/line/circular)
```

This generates test videos in `dist/`:
- `test_video_bars.mp4` - Frequency spectrum bars (default)
- `test_video_line.mp4` - Waveform line visualization
- `test_video_circular.mp4` - Circular spectrum analyzer

## Paper Discovery

The system supports two modes for finding papers on arXiv:

**Keyword Search (Default)** - Searches across ALL arXiv disciplines
```bash
ARXIV_SEARCH_MODE=keywords
ARXIV_KEYWORDS=artificial intelligence,machine learning,deep learning,LLM,...
```
Finds interdisciplinary AI research in physics, biology, medicine, math, etc.

**Category Search** - Limits to specific arXiv categories
```bash
ARXIV_SEARCH_MODE=categories
ARXIV_CATEGORIES=cs.AI,cs.LG,cs.CL,cs.CV
```
Faster but misses interdisciplinary work.

Configure time window:
```bash
ARXIV_DAYS_BACK=30  # Look back 30 days (default)
```

## Video Visualization

The system generates engaging video visualizations for podcast audio.

**Configure in `.env`**:
```bash
VIDEO_VIZ_STYLE=bars    # Options: "bars", "line", "circular"
VIDEO_WIDTH=1920        # Video resolution
VIDEO_HEIGHT=1080
VIDEO_FPS=30            # Frames per second

# Optional: AI-generated backgrounds
ENABLE_BACKGROUND_GENERATION=true
```

**Visualization Types**:

1. **"bars"** (default): Frequency spectrum bars with symmetrical mirror effect
2. **"line"**: Waveform line visualization with filled area
3. **"circular"**: Radial frequency bars in 360-degree display

**AI-Generated Backgrounds** (Optional):
- Automatically generates abstract background images based on paper topic
- Uses Google Gemini image generation (`gemini-2.5-flash-image` model)
- Creates 1024x1024 backgrounds with blue/purple/teal color palette
- Graceful fallback to solid color if generation fails
- Requires `ENABLE_BACKGROUND_GENERATION=true` in `.env`

## Configuration

Key settings in `.env`:

```bash
# Selection parameters
BATCH_SIZE=20                    # Papers to fetch per run
SCORE_THRESHOLD=7.0              # Minimum score to select

# Speaker configuration
TTS_VOICE_A=en-US-Neural2-C     # First host voice
TTS_VOICE_B=en-US-Neural2-F     # Second host voice
HOST_A_NAME=Alex                 # First host name
HOST_B_NAME=Jordan               # Second host name

# Script parameters
MAX_SCRIPT_LENGTH=2000           # Max words in script
TARGET_DURATION_MINUTES=5        # Target episode length

# Cost limits
MONTHLY_BUDGET_USD=10.0          # Monthly budget alert threshold
```

## Project Structure

```
podcast-automation/
├── src/
│   ├── config.py                 # Configuration management
│   ├── run_local.py             # Main orchestration script
│   ├── steps/
│   │   ├── select_arxiv.py      # Paper selection with scoring
│   │   ├── upload_pdf.py        # PDF upload to Gemini File API
│   │   ├── summarize_script.py  # Script generation with Document Understanding
│   │   └── upload_youtube.py    # YouTube publishing
│   ├── llm/
│   │   ├── gemini_client.py     # Gemini API + File API wrapper
│   │   └── prompts/             # Prompt templates
│   ├── audio/
│   │   ├── tts_google.py        # Text-to-Speech synthesis
│   │   ├── mastering.py         # Audio mixing/mastering
│   │   └── video_viz.py         # Video visualization generation
│   ├── io/
│   │   ├── arxiv_client.py      # ArXiv API client
│   │   ├── storage_local.py     # State management
│   │   └── analytics.py         # Selection analytics
│   ├── state/
│   │   ├── candidate_state.json # Candidate papers
│   │   ├── processed_ids.json   # Processed papers
│   │   ├── selection_analytics.json # Analytics data
│   │   └── youtube_token.pickle # YouTube OAuth token
│   └── publishing/
│       └── rss_local.py         # RSS feed generation
├── dist/                         # Generated files (audio/video)
├── music/                        # Intro/outro music (optional)
│   ├── intro/
│   └── outro/
├── papers/                       # Custom PDFs for processing
├── tests/                        # Tests
├── requirements.txt
├── Makefile
├── .env.sample
├── CLAUDE.md                     # Guide for Claude Code
└── README.md
```

## Pipeline Flow

```
1. SELECTION
   ├─ Fetch papers from arXiv (keyword or category search)
   ├─ Score each paper (heuristics + LLM)
   ├─ Filter already-processed papers
   ├─ Select top candidate above threshold
   └─ Mark winner as SELECTED, others as REJECTED
   └─ [If fails: auto-retry with next highest-scoring paper, up to 5 attempts]

2. PDF UPLOAD & DOCUMENT UNDERSTANDING
   ├─ Download PDF from arXiv
   ├─ Upload PDF to Gemini File API (stored for 48 hours)
   ├─ Gemini processes PDF natively with visual understanding
   └─ Returns file handle for script generation
   └─ [Preserves all content: tables, figures, equations, formatting]

3. SCRIPT GENERATION WITH DOCUMENT UNDERSTANDING
   ├─ Pass PDF file handle to Gemini (no text extraction)
   ├─ Generate outline using document understanding
   ├─ Generate two-speaker conversational script
   ├─ Parse into segments with speaker labels
   ├─ Estimate TTS cost before synthesis
   └─ Clean up uploaded file after completion

4. AUDIO SYNTHESIS
   ├─ Synthesize each segment with Google Cloud TTS
   ├─ Use distinct voices for HOST_A and HOST_B
   ├─ Concatenate segments with silence padding
   ├─ Add intro/outro music (optional, random selection)
   ├─ Apply audio mastering (normalization, compression)
   └─ Save final MP3 to dist/{arxiv_id}_episode.mp3

5. VIDEO GENERATION (Always runs)
   ├─ (Optional) Generate AI background image based on paper topic
   ├─ Convert audio to WAV and analyze frequencies
   ├─ Generate visualization frames (bars/line/circular style)
   ├─ Overlay waveform on background image
   ├─ Add title/subtitle text overlays
   ├─ Combine frames with audio using ffmpeg
   └─ Save video to dist/{arxiv_id}_video.mp4

6. YOUTUBE UPLOAD (Optional)
   ├─ Use pre-generated video from step 5
   ├─ Authenticate via OAuth (cached credentials)
   ├─ Upload with metadata and thumbnail
   └─ Return video URL

7. COMPLETION
   ├─ Mark paper as COMPLETE
   ├─ Add to processed IDs (duplicate prevention)
   └─ Update selection analytics
```

## Music Setup (Optional)

Add intro and outro music for professional sound:

```bash
# 1. Create music directories (already created)
ls music/intro/ music/outro/

# 2. Add MP3 files (5-15 seconds recommended)
# Download from YouTube Audio Library, Bensound, etc.
cp your_intro.mp3 music/intro/
cp your_outro.mp3 music/outro/

# 3. System randomly selects music each episode
# Works without music too - completely optional
```

See [`music/README.md`](music/README.md) for music sources and tips.

## Safety Filter Workarounds

The system handles Gemini API safety filters that sometimes block scientific papers:

**Problem**: Gemini has hard-coded safety filters that block content even with `BLOCK_NONE` settings.

**Solution**: Multi-method fallback system tries 4 different approaches:

1. **Inline PDF + Simplified Prompt** (⭐ Best) - Base64 PDF with simple prompts
2. **Inline PDF + Original Prompt** - Base64 PDF with full prompts
3. **File API** (Original) - Traditional method via File API
4. **Text Extraction** (Last Resort) - Extracts text only (loses images/tables)

**Success Rate**: ~98% combined

See [`SAFETY_FILTER_FIXES.md`](./SAFETY_FILTER_FIXES.md) for detailed documentation.

**Troubleshooting**: If all methods fail, try:
- Changing `GEMINI_MODEL` in `.env` (see `docs/GEMINI_MODELS.md` for options)
- Waiting 24 hours (API issues are sometimes temporary)
- Running test: `python test_safety_workaround.py`

**Current Model**: `gemini-2.5-flash` (June 2025) - Best price-performance ratio ⭐

## State Management

Papers progress through these states:
- `NEW` - Freshly fetched from arXiv
- `SELECTED` - Chosen as winner for processing
- `REJECTED` - Not selected (below threshold or lower score)
- `PROCESSING` - Currently being processed
- `COMPLETE` - Successfully published
- `FAILED` - Processing failed at some step

**State Files**:
- `src/state/candidate_state.json`: All candidates with scores and statuses
- `src/state/processed_ids.json`: Completed arXiv IDs (duplicate prevention)
- `src/state/selection_analytics.json`: Score distributions and patterns
- `src/state/youtube_token.pickle`: YouTube OAuth credentials (cached)

**Retry Logic**: If processing fails, the system automatically tries the next highest-scoring paper (up to 5 attempts per run) with score caching to save time.

## Scoring Algorithm

Papers are scored 0-10+ combining heuristics and LLM evaluation:

**Heuristics (0-5.5 points)**:
- **Recency** (0-0.5): Newer papers scored higher
- **Relevance** (0-0.5): Target arXiv categories
- **Accessibility** (0-2): Real-world impact keywords, readable abstracts
- **Emerging Trends** (0-0.5): LLM, multimodal, AI safety keywords
- **Storytelling** (0-1): Surprising, breakthrough, discovery keywords
- **PDF availability** (0-0.5): Downloadable PDF

**LLM Scoring (0-10)**: 5 core criteria evaluated by Gemini
- Broader Significance
- Storytelling Potential
- Accessibility
- Relevance
- Engagement

**Final Score** = (heuristic × 0.6) + (LLM × 1.4) — LLM has 70% weight

Papers above `SCORE_THRESHOLD` (default: 7.0) are candidates for selection.

## Cost Monitoring

The system tracks TTS costs:
- Estimates cost before synthesis
- Logs total characters processed
- Warns if approaching monthly budget

Current Google Cloud TTS pricing: ~$16 per 1M characters

Typical 5-minute episode: ~1000-1200 words = ~$0.02-0.03

## Troubleshooting

### "GOOGLE_API_KEY not set"
Add your Gemini API key to `.env`

### "TTS synthesis failed"
Check Google Cloud credentials and TTS API is enabled

### "YouTube authentication failed"
Ensure OAuth client secrets are correct and downloaded

### "No candidates found"
Try adjusting `SCORE_THRESHOLD` or `BATCH_SIZE` in `.env`

### "PDF extraction failed"
Some PDFs have image-based text. Consider adding OCR support.

## Development

### Running Tests

```bash
make test
```

### Cleaning Generated Files

```bash
make clean
```

### Testing Individual Modules

```bash
# Test TTS synthesis
python -m src.audio.tts_google

# Test YouTube OAuth
python -m src.steps.upload_youtube

# Test Gemini client
python -m src.llm.gemini_client

# Test video visualizations (uses existing audio in dist/)
make test-viz
```

## Future Enhancements

- Implement RSS feed auto-hosting
- Add support for more TTS providers (Azure, ElevenLabs, etc.)
- Create web dashboard for monitoring pipeline runs
- Add email/Slack notifications for completed episodes
- Support multiple paper categories with separate feeds
- Implement metadata enrichment (citation counts, GitHub stars)
- Add OCR support for image-based PDFs
- Cloud deployment templates (Docker, AWS, GCP)

## License

MIT

## Contributing

Contributions welcome! Please open an issue or PR.

## Acknowledgments

- arXiv for providing open access to research papers
- Google Gemini for script generation
- Google Cloud TTS for voice synthesis
