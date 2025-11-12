# Custom Papers Directory

This directory is for storing PDF files you want to convert into podcast episodes.

## Quick Start

```bash
# 1. Add your PDF to this folder:
cp ~/Downloads/your_paper.pdf papers/

# 2. Generate podcast:
make run-custom PDF=papers/your_paper.pdf

# 3. Find output in dist/:
ls dist/custom_your_paper_*
```

## Directory Structure

```
papers/               # INPUT: Your PDF files go here
├── paper1.pdf
├── paper2.pdf
└── research_study.pdf

dist/                 # OUTPUT: Generated content appears here
├── custom_paper1_episode.mp3
├── custom_paper1_script.txt
├── custom_paper2_episode.mp3
└── ...
```

## File Requirements

### Supported
- ✅ PDF format
- ✅ Any size (under 20MB recommended for best performance)
- ✅ Research papers, technical documents, reports
- ✅ English content (other languages may work but quality varies)

### Naming Tips
**Good names:**
- `ml_research_2024.pdf`
- `transformer_architecture.pdf`
- `ai_safety_paper.pdf`

**Avoid:**
- `download.pdf` (not descriptive)
- `Untitled (1).pdf` (unclear)
- `Document 123.pdf` (unmeaningful)

Output files will be named: `custom_filename_*`, so use descriptive names!

## Usage Examples

### Basic Usage
```bash
# Process a single paper:
make run-custom PDF=papers/my_research.pdf
```

### List Available Papers
```bash
# See all PDFs in this folder:
ls papers/*.pdf
```

### With YouTube Upload
```bash
# Generate and upload to YouTube:
python -m src.run_local --custom-pdf papers/paper.pdf --upload-youtube
```

### Batch Processing
```bash
# Process multiple papers (one at a time):
for pdf in papers/*.pdf; do
    make run-custom PDF="$pdf"
done
```

## Output Files

For input `papers/research_paper.pdf`, you'll get:

```
dist/
├── custom_research_paper.pdf              # Copy of original
├── custom_research_paper_outline.txt      # Generated structure
├── custom_research_paper_script.txt       # Full dialogue
├── custom_research_paper_segments/        # Individual TTS files
├── custom_research_paper_episode.mp3      # 🎵 Final audio with music
└── custom_research_paper_video.mp4        # Video with waveform
```

## Processing Time

Expect approximately:
- **Script Generation**: 2-4 minutes
- **Audio Synthesis**: 5-8 minutes
- **Video Generation**: 2-3 minutes
- **Total**: ~10-15 minutes per paper

## Organization Tips

1. **Archive Processed Papers**: Move to `papers/processed/` when done
2. **Multiple Topics**: Create subfolders (e.g., `papers/ml/`, `papers/ai/`)
3. **Batch Processing**: Process papers overnight or during breaks
4. **Naming Convention**: Use `YYYY-MM-DD_topic.pdf` for chronological sorting

## Troubleshooting

### "PDF file not found"
```bash
# Check if file exists:
ls papers/your_file.pdf

# Use exact filename (case-sensitive):
make run-custom PDF=papers/Research_Paper.pdf
```

### Safety Filters Blocking
```bash
# System will automatically try 4 methods:
# 1. Inline PDF + Simple Prompt (usually works!)
# 2. Inline PDF + Full Prompt
# 3. File API
# 4. Text Extraction

# Watch for:
🔵 METHOD 1: Trying inline PDF with simplified prompt...
✅ METHOD 1 succeeded!
```

### No Music Warning
```bash
⚠️  No intro music files found

# Add music to:
music/intro/*.mp3
music/outro/*.mp3

# See: music/README.md
```

## Advanced Usage

### Custom Script
Create `process_paper.sh` for convenience:

```bash
#!/bin/bash
./process_paper.sh my_paper.pdf  # Just the filename!
```

### Watch for New PDFs
Use file watcher to auto-process:

```bash
# Install inotify-tools
sudo apt install inotify-tools

# Watch for new PDFs:
while inotifywait -e create papers/*.pdf; do
    make run-custom PDF="$pdf"
done
```

## See Also

- **Main README**: `../README.md`
- **Custom PDF Guide**: `../docs/CUSTOM_PDF_USAGE.md`
- **Safety Filters**: `../SAFETY_FILTER_FIXES.md`
- **Music Setup**: `../music/README.md`

## Notes

- Original PDFs stay in this folder (not deleted)
- System copies PDF to `dist/` during processing
- Papers are NOT tracked in processed IDs (can reprocess anytime)
- Git will ignore `*.pdf` files in this folder (see `.gitignore`)

