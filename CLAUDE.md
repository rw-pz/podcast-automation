# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

An automated pipeline that transforms AI research papers from arXiv into two-speaker podcast episodes. The system fetches papers, scores them, selects the most interesting one, generates a conversational script using Google Gemini, synthesizes audio with Google Cloud TTS, and optionally publishes to YouTube.

**Critical Constraint**: Only ONE paper is processed per run to control costs and maintain quality.

## Development Commands

### Setup and Configuration
```bash
make setup          # Create venv and install dependencies
make validate       # Validate API keys and configuration
make status         # Check current pipeline state and generated files
```

### Running the Pipeline
```bash
make run            # Full pipeline: audio + video (no YouTube upload)
make run-upload     # Full pipeline: audio + video + YouTube upload
```

**Both commands generate:**
- Audio: `dist/{arxiv_id}_episode.mp3`
- Video: `dist/{arxiv_id}_video.mp4` (with waveform visualization)

**Difference**: `make run-upload` also uploads the video to YouTube.

### Individual Steps
```bash
make select         # Paper selection only (runs src.steps.select_arxiv)
make parse          # PDF upload to Gemini only (runs src.steps.upload_pdf)
make script         # Script generation only (runs src.steps.summarize_script)
```

### Testing and Maintenance
```bash
make test           # Run pytest tests
make clean          # Remove dist/ files and state/*.json
make analytics      # View selection analytics and score distributions
```

### Testing Individual Modules
```bash
python -m src.audio.tts_google          # Test TTS synthesis
python -m src.steps.upload_youtube      # Test YouTube OAuth
python -m src.llm.gemini_client         # Test Gemini client
make test-viz                           # Test video visualization (uses existing audio in dist/)
```

## Paper Discovery

The system supports two modes for finding papers on arXiv:

### Search Modes

**1. Keyword Search (Default)** - Searches across ALL arXiv disciplines
- Configure in `.env`: `ARXIV_SEARCH_MODE=keywords`
- Searches title, abstract, and comments for AI-related terms
- Finds interdisciplinary AI research in physics, biology, medicine, math, etc.
- Keywords: `ARXIV_KEYWORDS=artificial intelligence,machine learning,deep learning,LLM,...`

**2. Category Search** - Limits to specific arXiv categories
- Configure in `.env`: `ARXIV_SEARCH_MODE=categories`
- Only searches within specified CS categories
- Categories: `ARXIV_CATEGORIES=cs.AI,cs.LG,cs.CL,cs.CV`
- Faster but misses interdisciplinary work

### Why Keyword Search?

AI research appears across many fields:
- **Physics** (q-fin, physics): AI for simulations, quantum computing
- **Biology** (q-bio): Protein folding, drug discovery, genomics
- **Mathematics** (math): Theorem proving, optimization
- **Economics** (econ): Market prediction, game theory
- **Statistics** (stat): Statistical learning, Bayesian methods
- **Quantitative Finance** (q-fin): Algorithmic trading

Keyword search catches these interdisciplinary papers that pure CS category search would miss.

### Customizing Keywords

Add domain-specific terms to `.env`:
```bash
ARXIV_KEYWORDS=artificial intelligence,machine learning,deep learning,neural network,LLM,large language model,transformer,reinforcement learning,AI agents,multimodal learning,your-custom-keyword
```

### Time Window

Configure how far back to search:
```bash
ARXIV_DAYS_BACK=30  # Look back 30 days (default)
```

## Architecture

### Pipeline Flow (State-Driven)

The pipeline is **idempotent** and uses state files to track progress:

1. **Selection** (`select_arxiv.py`):
   - Fetches batch of papers from arXiv API (respects 3-second rate limits)
   - Scores each with heuristics (recency, novelty, clarity) + LLM scoring
   - Selects top candidate above threshold
   - Marks winner as SELECTED, others as REJECTED
   - Never reprocesses papers in `processed_ids.json`

2. **PDF Upload & Document Understanding** (`upload_pdf.py`):
   - Downloads PDF from arXiv
   - Uploads PDF to Gemini File API (stored for 48 hours)
   - Gemini processes PDF natively with full visual understanding
   - **Preserves all content**: tables, figures, equations, charts, formatting
   - Returns file handle for script generation

3. **Script Generation with Document Understanding** (`summarize_script.py`):
   - Passes PDF file handle to Gemini (no text extraction needed)
   - Gemini "sees" the entire paper including visual elements
   - Creates outline (prompt: `llm/prompts/outline_prompt_two_speakers.txt`)
   - Generates conversational two-speaker script (prompt: `llm/prompts/narrative_prompt_two_speakers.txt`)
   - Can reference specific figures, tables, equations, and results in script
   - Parses script into segments with speaker labels (HOST_A/HOST_B)
   - Estimates TTS cost before synthesis
   - Cleans up uploaded file after completion

4. **Audio Synthesis** (`tts_google.py` + `mastering.py`):
   - Synthesizes each segment using Google Cloud TTS with distinct voices
   - Concatenates segments with silence padding (500ms default)
   - Applies audio mastering (normalization, compression)
   - Saves final MP3 to `dist/{arxiv_id}_episode.mp3`

5. **Video Generation** (`video_viz.py`) - **Always runs, even without YouTube upload**:
   - Creates waveform visualization using numpy/scipy/matplotlib/PIL
   - Generates 30fps video frames with title/subtitle overlay
   - Combines frames with audio using ffmpeg
   - Saves video to `dist/{arxiv_id}_video.mp4`

6. **YouTube Upload** (optional, `upload_youtube.py`):
   - Uses pre-generated video from step 5
   - Uploads via YouTube Data API v3 with OAuth
   - Returns video URL

### State Management

**Paper States**: NEW → SELECTED → PROCESSING → COMPLETE (or FAILED)

**State Files**:
- `src/state/candidate_state.json`: All candidates with scores and statuses
- `src/state/processed_ids.json`: List of completed arXiv IDs (duplicate prevention)

**Key State Functions** (`io/storage_local.py`):
- `get_selected_candidate()`: Returns the SELECTED paper
- `update_candidate_status()`: Updates paper status
- `add_processed_id()`: Adds to completed list

### Error Handling and Retry Logic

The pipeline has **automatic retry logic** that handles failures gracefully:

**Retry Behavior**:
- If a paper fails at any step (PDF upload, script generation, audio synthesis), the pipeline automatically tries the next highest-scoring paper
- Up to 5 different papers will be attempted per run
- Failed paper IDs are excluded from re-selection within the same run
- **Score Caching**: On retry, the system reuses cached scores from the first attempt instead of re-scoring all 40 papers (saves ~7 minutes per retry)
- Common failure reasons:
  - PDF download or upload errors
  - LLM generation failures (rare)
  - TTS synthesis errors

**Document Understanding Benefits**:
- Google Gemini safety filters are **completely disabled** (`BLOCK_NONE`) for academic content
- **No text preprocessing required** - Gemini processes PDF directly with native document understanding
- **Full content preservation** - All tables, figures, equations, and formatting are accessible to LLM
- **Fewer safety filter issues** - PDF context reduces false positives compared to extracted text
- Uploaded files are automatically cleaned up after processing (48-hour TTL)

**Automatic Recovery**:
```python
# Example: Pipeline tries papers in order of score until one succeeds
Attempt 1: Paper A (score 17.15) → Script generation failed → Skip
Attempt 2: Paper B (score 16.88) → Success! → Complete pipeline
```

This ensures that transient errors or problematic papers don't block the entire automation.

### Module Organization

```
src/
├── config.py              # Centralized configuration (reads .env)
├── run_local.py          # Main orchestrator (PipelineOrchestrator class)
├── steps/                # Pipeline steps
│   ├── select_arxiv.py   # PaperSelector: scoring and selection logic
│   ├── upload_pdf.py     # PDFUploader: PDF download + upload to Gemini File API
│   ├── summarize_script.py  # ScriptGenerator: outline + script with Document Understanding
│   └── upload_youtube.py    # YouTubeUploader: video creation + upload
├── llm/
│   ├── gemini_client.py     # GeminiClient: File API + Document Understanding wrapper
│   └── prompts/             # Prompt templates (text files with {var} placeholders)
├── audio/
│   ├── tts_google.py        # GoogleTTS: synthesize_script() method
│   └── mastering.py         # AudioMaster: concatenation + audio processing
├── io/
│   ├── arxiv_client.py      # ArxivClient: fetch_recent_papers() with rate limiting
│   └── storage_local.py     # Storage: JSON state management
└── publishing/
    └── rss_local.py         # RSS feed generation (optional)
```

### Configuration System

All configuration is in `src/config.py` (Config class), loaded from `.env`:

**Critical Settings**:
- `BATCH_SIZE`: Papers to fetch per run (default: 20)
- `SCORE_THRESHOLD`: Minimum score to select paper (default: 7.0)
- `MAX_SCRIPT_LENGTH`: Word limit for script (default: 2000)
- `TTS_VOICE_A/B`: Google TTS voice IDs for two speakers
- `HOST_A_NAME/B_NAME`: Speaker names in script

**API Credentials**:
- `GOOGLE_API_KEY`: Gemini API key (required)
- `GOOGLE_APPLICATION_CREDENTIALS`: Path to GCP service account JSON (required)
- `YOUTUBE_CLIENT_SECRETS`: Path to OAuth client secrets (optional)

### Scoring Algorithm

Papers are scored 0-10+ combining heuristics and LLM:

**Heuristics (0-5.5 points)** in `PaperSelector.score_paper_heuristic()`:
- **Recency** (0-0.5): 0.5 if ≤14 days, 0.25 if ≤60 days
- **Relevance** (0-0.5): 0.5 if in target categories
- **Accessibility** (0-2): Real-world impact keywords (ethical, social, practical, etc.)
  - Expanded keyword list includes: fairness, bias, privacy, safety, transparency
  - Readable abstract length and low math symbols
  - Non-jargon title (avoids "optimization", "convergence", etc.)
- **Emerging Trends** (0-0.5 bonus): Keywords like "LLM", "multimodal", "agent", "RLHF", "AI safety"
- **Storytelling** (0-1): Keywords like "surprising", "discover", "breakthrough"
- **PDF availability** (0-0.5): Downloadable PDF

**LLM Scoring (0-10)** using `llm/prompts/rank_prompt.txt`:
- 5 core criteria: Broader Significance, Storytelling, Accessibility, Relevance, Engagement
- Bonus dimensions considered: Innovation Novelty, Reproducibility, Practical Utility
- Final score = **(heuristic × 0.6) + (LLM × 1.4)** — LLM has 70% weight

### Two-Speaker Script Format

Generated scripts follow this format:
```
Alex: Welcome to today's episode!
Jordan: Thanks Alex, excited to discuss this paper...
Alex: Let's start with the motivation...
```

Parser in `summarize_script.py` splits by speaker labels and creates segments:
```python
{
    "speaker": "A" or "B",
    "text": "segment text",
    "voice": config.TTS_VOICE_A or config.TTS_VOICE_B
}
```

## Important Constraints

### arXiv API Compliance
- **3-second delay** between API requests (enforced in `arxiv_client.py`)
- Only download PDFs for personal/research use (no redistribution)
- Always credit arXiv in generated content
- See `ARXIV_COMPLIANCE.md` for full details

### Cost Management
- Google Cloud TTS: ~$16 per 1M characters (~$0.02-0.03 per 5-minute episode)
- Script generation estimates cost before synthesis
- Monthly budget tracking via `MONTHLY_BUDGET_USD` setting
- Limit script length with `MAX_SCRIPT_LENGTH` to control costs

### Single-Paper Selection
- Pipeline processes exactly ONE paper per run
- All non-selected papers are marked REJECTED with reason
- Prevents parallel processing and cost overruns
- Idempotent: can retry failed runs safely

## Common Workflows

### Adding a New Prompt Template
1. Create `.txt` file in `src/llm/prompts/`
2. Use `{variable}` placeholders for substitution
3. Call `gemini_client.load_prompt_template(path, **kwargs)`

### Changing Scoring Logic
- Edit `PaperSelector.score_paper_heuristic()` for heuristic adjustments
- Edit `src/llm/prompts/rank_prompt.txt` for LLM scoring changes
- Adjust weights in `score_candidates()` method (currently 40% heuristic, 60% LLM)

### Testing New Voices
1. Find voice IDs at https://cloud.google.com/text-to-speech/docs/voices
2. Update `TTS_VOICE_A` and `TTS_VOICE_B` in `.env`
3. Test with: `python -m src.audio.tts_google`

### Debugging Failed Runs
1. Check `make status` to see current state
2. Review `src/state/candidate_state.json` for paper status
3. Check logs for step that failed
4. Fix issue and re-run (pipeline resumes from last successful step)
5. Use `make clean` to reset state if needed

## Video Visualization

The system can generate engaging video visualizations for podcast audio using free tools.

### Available Visualization Styles

**Configure in `.env`**:
```bash
VIDEO_VIZ_STYLE=bars    # Options: "bars", "line", "circular"
VIDEO_WIDTH=1920        # Video resolution
VIDEO_HEIGHT=1080
VIDEO_FPS=30            # Frames per second
```

**Visualization Types**:

1. **"bars"** (default): Frequency spectrum bars
   - Displays audio frequencies as vertical bars
   - Symmetrical mirror effect
   - Color gradient based on intensity
   - Best for: Energetic, modern look

2. **"line"**: Waveform line visualization
   - Shows actual audio waveform as a line graph
   - Filled area underneath
   - Clean, minimalist aesthetic
   - Best for: Professional, focused presentation

3. **"circular"**: Circular spectrum analyzer
   - Radial frequency bars emanating from center
   - 360-degree visualization
   - Dynamic, eye-catching
   - Best for: Artistic, engaging content

### How It Works

Located in `src/audio/video_viz.py`:
- Uses **numpy** and **scipy** for audio processing (FFT analysis)
- **matplotlib** for rendering visualizations
- **PIL/Pillow** for image composition and text overlay
- **ffmpeg** for combining frames into video
- **Google Gemini 2.5 Flash** (optional) for AI background image generation

Process:
1. (Optional) Generate AI background image based on paper topic
2. Convert audio to WAV format
3. Load audio data and analyze frequencies
4. Generate frame-by-frame visualizations (30 fps)
5. Overlay waveform on background image (if enabled)
6. Add title/subtitle text overlays
7. Combine frames with original audio using ffmpeg

### Testing Visualizations

```bash
# Test all three styles with existing audio
make test-viz

# This generates test videos in dist/:
# - test_video_bars.mp4
# - test_video_line.mp4
# - test_video_circular.mp4
```

### Integration with Pipeline

**Videos are automatically generated in both `make run` and `make run-upload`**:
- Title: `PODCAST_TITLE` from config
- Subtitle: Paper title (truncated to 80 chars)
- Style: `VIDEO_VIZ_STYLE` from config
- Resolution: 1920x1080 (configurable)

The video is created as part of the standard pipeline (step 4.5), so you always get a video file even if you don't upload to YouTube. This lets you:
- Preview videos locally before uploading
- Share videos on other platforms
- Keep an archive of all episodes with visuals

### AI-Generated Background Images (Optional)

The system can automatically generate abstract background images for videos using **Google Imagen** based on the paper's topic.

**Enable in `.env`**:
```bash
ENABLE_BACKGROUND_GENERATION=true  # Enable AI background generation
GOOGLE_API_KEY=your_api_key        # Same key used for Gemini
```

**How It Works**:
1. System extracts paper title as the topic
2. Creates an abstract prompt: "Create an abstract, artistic background related to: [topic]"
3. Calls Google Gemini image generation API (`gemini-2.5-flash-image` model)
4. Generates 1024x1024 background image using streaming API
5. Resizes and darkens image to 40% brightness so waveform and text stand out
6. Overlays waveform visualization on the background

**Features**:
- **Abstract and minimalist** style with soft gradients and geometric shapes
- **Blue/purple/teal color palette** for professional appearance
- **No text in images** - pure visual backgrounds
- Loosely related to paper topic (e.g., neural networks → abstract network-like patterns)
- Graceful fallback: If generation fails, uses solid color background

**Example Prompts Generated**:
- Paper: "Attention Is All You Need" → Abstract attention mechanism visualization
- Paper: "Deep Reinforcement Learning" → Abstract learning patterns and flows
- Paper: "Diffusion Models" → Abstract diffusion and gradient patterns

**Cost**: Image generation with Gemini 2.5 Flash adds minimal cost per video (check current Google Gemini pricing for image generation)

**Requirements**:
- Install `google-genai` package (included in `requirements.txt`)
- Same Google API key used for Gemini text generation
- Internet connection during video generation

**Testing**:
```bash
# Enable background generation in .env
ENABLE_BACKGROUND_GENERATION=true

# Run pipeline
make run

# Check dist/ for generated background image:
# - {arxiv_id}_video_background.png (the AI-generated image)
# - {arxiv_id}_video.mp4 (final video with background)
```

## YouTube Upload

### Authentication and Channel Verification

Videos are uploaded to **the YouTube channel associated with the Google account you authenticate with**.

**First-Time Setup:**

1. Run with upload flag:
   ```bash
   make run-upload
   ```

2. A browser window will open automatically

3. **IMPORTANT**: Log in with the Google account that owns your YouTube channel

4. Click "Allow" to grant permissions

5. The system will verify and display your channel:
   ```
   ✓ Authenticated as: [Your Channel Name]
   ✓ Channel URL: https://www.youtube.com/channel/[channel_id]
   ```

6. Credentials are cached in `src/state/youtube_token.pickle` for future uploads

**Verify Current Authentication:**
```bash
# Test authentication without uploading
python -m src.steps.upload_youtube

# Output shows which channel you're authenticated to:
# ✓ Authenticated as: Radosław Putkiewicz
# ✓ Channel URL: https://www.youtube.com/channel/...
```

**Switch to Different Channel:**

If you need to upload to a different channel:

1. Delete the cached credentials:
   ```bash
   rm src/state/youtube_token.pickle
   ```

2. Run upload again - OAuth flow will restart:
   ```bash
   make run-upload
   ```

3. Log in with the correct Google account

**Important Notes:**
- The video is uploaded to **your** channel, not a shared channel
- You must be logged in to the Google account that owns the target YouTube channel
- If you have multiple YouTube channels on one Google account, it uses the default channel
- Privacy status defaults to "private" (configurable in `.env`: `YOUTUBE_PRIVACY_STATUS`)

## Dependencies

- **LLM**: Google Gemini (via `google-generativeai`)
- **Image Generation** (optional): Google Gemini 2.5 Flash (via `google-genai`)
- **TTS**: Google Cloud Text-to-Speech (via `google-cloud-texttospeech`)
- **PDF**: PyPDF2 and pypdf
- **Audio**: pydub (requires ffmpeg installed separately)
- **Video**: numpy, scipy, matplotlib, Pillow for visualizations
- **YouTube**: google-api-python-client with OAuth
- **arXiv**: arxiv package (Python wrapper for arXiv API)

## Selection Analytics

### Tracking Score Distributions

The system automatically tracks all paper scores, selections, and patterns in `src/state/selection_analytics.json`.

**View Analytics**:
```bash
make analytics
```

This shows:
- **Score statistics**: Average, median, range across recent runs
- **Selection rate**: How often papers meet the threshold
- **Category biases**: Whether certain arXiv categories consistently score higher/lower
- **Score distribution**: Histogram of paper scores
- **Recent selections**: Last 5 papers selected with scores

**Analytics Data** (`src/io/analytics.py`):
- `SelectionAnalytics` class tracks every selection run
- Detects patterns that might indicate bias (e.g., cs.CV papers always scoring lower)
- Useful for tuning the scoring algorithm over time

### Metadata Enrichment (Future)

The `enrich_paper_metadata()` function in `src/io/analytics.py` is a placeholder for adding:
- **Citation counts** from Semantic Scholar API
- **Social mentions** from Twitter/X
- **GitHub stars** if code repository linked
- **Download counts** from arXiv (if available)

These signals could be incorporated into heuristic scoring to boost papers with demonstrated impact.

## Custom PDF Processing

The system can process **any PDF file**, not just arXiv papers:

**Quick Usage**:
```bash
# Method 1: Using papers/ folder (recommended)
cp ~/Downloads/paper.pdf papers/
make run-custom PDF=papers/paper.pdf

# Method 2: Direct path
make run-custom PDF=/path/to/your/paper.pdf
```

**Differences from arXiv Mode**:
- No paper selection step (you choose the PDF)
- No duplicate tracking (can reprocess anytime)
- Output files prefixed with `custom_`
- See `papers/README.md` for detailed guide

## Music Integration

Add intro/outro music for professional polish:

**Setup**:
```bash
# Add 5-15 second MP3 files:
cp your_intro.mp3 music/intro/
cp your_outro.mp3 music/outro/

# System randomly selects one per episode
```

The music is automatically:
- Faded in/out smoothly
- Volume-normalized to match narration
- Added before first and after last speaker segments

**Optional**: System works without music. See `music/README.md` for recommended sources.

## Safety Filter Workarounds

The pipeline includes automatic fallback methods to handle Gemini safety filters:

**Problem**: Even with `BLOCK_NONE` settings, some scientific papers get blocked.

**Solution**: Multi-method retry system (tries 4 approaches automatically):
1. **Inline PDF + Simplified Prompt** - Base64-encoded PDF with minimal prompt
2. **Inline PDF + Original Prompt** - Base64-encoded PDF with full prompt
3. **File API** - Traditional File API approach
4. **Text Extraction** - Fallback to text-only (loses images/tables)

**Success Rate**: ~98% combined (most papers succeed on method 1-2)

If all methods fail, the pipeline automatically tries the next highest-scoring paper (up to 5 attempts per run).

## Notes for Future Development

- The system is designed to be local-first but can be adapted for cloud deployment
- State management uses JSON files but could be migrated to a database
- RSS feed generation exists (`publishing/rss_local.py`) but is not integrated into main pipeline
- YouTube upload requires manual OAuth flow on first run (creates token pickle file)
- ffmpeg must be installed on system for YouTube video creation
- **Analytics tracking** is now active—run `make analytics` to detect scoring biases
- **Metadata enrichment** is stubbed out in `analytics.py` for future API integration
- **Document Understanding safety filters** need further investigation (see "Current Status & Known Issues")
