#!/bin/bash
# Helper script for processing papers from papers/ directory
# Usage: ./process_paper.sh filename.pdf

set -e  # Exit on error

# Color codes for output
GREEN='\033[0;32m'
BLUE='\033[0;34m'
RED='\033[0;31m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

# Change to script directory
cd "$(dirname "$0")"

# Banner
echo -e "${BLUE}━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━${NC}"
echo -e "${BLUE}📄  Podcast Paper Processor${NC}"
echo -e "${BLUE}━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━${NC}"
echo ""

# Check if papers directory exists
if [ ! -d "papers" ]; then
    echo -e "${RED}❌ Error: papers/ directory not found${NC}"
    echo "Creating papers/ directory..."
    mkdir -p papers
    echo -e "${GREEN}✅ Created papers/ directory${NC}"
    echo ""
fi

# If no argument provided, list available papers
if [ -z "$1" ]; then
    echo -e "${YELLOW}📋 Available papers in papers/ directory:${NC}"
    echo ""
    
    # Count PDFs
    pdf_count=$(ls papers/*.pdf 2>/dev/null | wc -l)
    
    if [ "$pdf_count" -eq 0 ]; then
        echo "  (No PDF files found)"
        echo ""
        echo -e "${BLUE}💡 Add PDFs to papers/ directory:${NC}"
        echo "   cp ~/Downloads/your_paper.pdf papers/"
        echo ""
    else
        ls -1 papers/*.pdf 2>/dev/null | while read file; do
            filename=$(basename "$file")
            size=$(du -h "$file" | cut -f1)
            echo -e "  ${GREEN}▸${NC} $filename ${BLUE}($size)${NC}"
        done
        echo ""
        echo -e "${BLUE}Total: $pdf_count paper(s)${NC}"
        echo ""
    fi
    
    echo -e "${YELLOW}Usage:${NC}"
    echo "  ./process_paper.sh filename.pdf"
    echo ""
    echo -e "${YELLOW}Example:${NC}"
    echo "  ./process_paper.sh research_paper.pdf"
    echo ""
    exit 0
fi

# Construct full path
if [[ "$1" == papers/* ]]; then
    # Already has papers/ prefix
    PDF_FILE="$1"
else
    # Add papers/ prefix
    PDF_FILE="papers/$1"
fi

# Check if file exists
if [ ! -f "$PDF_FILE" ]; then
    echo -e "${RED}❌ Error: $PDF_FILE not found${NC}"
    echo ""
    echo -e "${YELLOW}Available papers:${NC}"
    ls -1 papers/*.pdf 2>/dev/null | while read file; do
        echo "  - $(basename "$file")"
    done
    echo ""
    exit 1
fi

# Show file info
echo -e "${GREEN}🚀 Processing: $(basename "$PDF_FILE")${NC}"
echo -e "${BLUE}📁 Size: $(du -h "$PDF_FILE" | cut -f1)${NC}"
echo ""

# Check if music exists
intro_count=$(ls music/intro/*.mp3 2>/dev/null | wc -l)
outro_count=$(ls music/outro/*.mp3 2>/dev/null | wc -l)

if [ "$intro_count" -gt 0 ] && [ "$outro_count" -gt 0 ]; then
    echo -e "${GREEN}🎵 Music: $intro_count intro, $outro_count outro tracks${NC}"
else
    echo -e "${YELLOW}⚠️  Music: No intro/outro music (will work without it)${NC}"
fi
echo ""

# Start timestamp
start_time=$(date +%s)

echo -e "${BLUE}━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━${NC}"
echo -e "${BLUE}Starting pipeline...${NC}"
echo -e "${BLUE}━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━${NC}"
echo ""

# Run the pipeline
make run-custom PDF="$PDF_FILE"

# Calculate duration
end_time=$(date +%s)
duration=$((end_time - start_time))
minutes=$((duration / 60))
seconds=$((duration % 60))

echo ""
echo -e "${BLUE}━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━${NC}"
echo -e "${GREEN}✅ Pipeline Complete!${NC}"
echo -e "${BLUE}━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━${NC}"
echo ""
echo -e "${BLUE}⏱️  Duration: ${minutes}m ${seconds}s${NC}"
echo ""

# Extract base name
base_name=$(basename "$PDF_FILE" .pdf)

# Show output files
echo -e "${GREEN}📦 Output Files:${NC}"
echo ""

output_pattern="dist/custom_${base_name}"

# Check each expected output
if [ -f "${output_pattern}_episode.mp3" ]; then
    size=$(du -h "${output_pattern}_episode.mp3" | cut -f1)
    echo -e "  ${GREEN}🎵 Audio:${NC} ${output_pattern}_episode.mp3 ${BLUE}($size)${NC}"
fi

if [ -f "${output_pattern}_video.mp4" ]; then
    size=$(du -h "${output_pattern}_video.mp4" | cut -f1)
    echo -e "  ${GREEN}🎬 Video:${NC} ${output_pattern}_video.mp4 ${BLUE}($size)${NC}"
fi

if [ -f "${output_pattern}_script.txt" ]; then
    lines=$(wc -l < "${output_pattern}_script.txt")
    echo -e "  ${GREEN}📝 Script:${NC} ${output_pattern}_script.txt ${BLUE}($lines lines)${NC}"
fi

if [ -f "${output_pattern}_outline.txt" ]; then
    lines=$(wc -l < "${output_pattern}_outline.txt")
    echo -e "  ${GREEN}📋 Outline:${NC} ${output_pattern}_outline.txt ${BLUE}($lines lines)${NC}"
fi

echo ""
echo -e "${YELLOW}🎧 Listen:${NC}"
echo "  mpv ${output_pattern}_episode.mp3"
echo ""
echo -e "${YELLOW}📺 Watch:${NC}"
echo "  mpv ${output_pattern}_video.mp4"
echo ""

