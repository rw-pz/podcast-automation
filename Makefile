.PHONY: help setup install clean run run-upload test validate

# Default target
help:
	@echo "AI Research → Podcast Automation"
	@echo ""
	@echo "Available targets:"
	@echo "  make setup          - Set up virtual environment and install dependencies"
	@echo "  make install        - Install dependencies only"
	@echo "  make clean          - Clean generated files and cache"
	@echo "  make run            - Run pipeline (audio only, no YouTube upload)"
	@echo "  make run-upload     - Run pipeline with YouTube upload"
	@echo "  make run-custom PDF=path/to/file.pdf  - Process specific PDF file"
	@echo "  make validate       - Validate configuration"
	@echo "  make test           - Run tests"
	@echo ""
	@echo "Individual steps:"
	@echo "  make select         - Run paper selection only"
	@echo "  make parse          - Run PDF parsing only"
	@echo "  make script         - Run script generation only"
	@echo ""
	@echo "Analytics:"
	@echo "  make analytics      - View selection analytics and score distributions"
	@echo ""
	@echo "Video:"
	@echo "  make test-viz       - Test video visualization with existing audio"

# Set up virtual environment and install dependencies
setup:
	python3 -m venv .venv
	.venv/bin/pip install --upgrade pip
	.venv/bin/pip install -r requirements.txt
	@echo ""
	@echo "Setup complete! Now:"
	@echo "1. Copy .env.sample to .env"
	@echo "2. Fill in your API keys and credentials"
	@echo "3. Run 'make validate' to check configuration"

# Install dependencies (assumes venv exists)
install:
	pip install -r requirements.txt

# Clean generated files
clean:
	rm -rf dist/*
	rm -rf src/state/*.json
	find . -type d -name "__pycache__" -exec rm -rf {} + 2>/dev/null || true
	find . -type f -name "*.pyc" -delete
	@echo "Cleaned generated files and cache"

# Run the pipeline (no YouTube upload)
run:
	python -m src.run_local

# Run the pipeline with YouTube upload
run-upload:
	python -m src.run_local --upload-youtube

# Run with custom PDF (provide path: make run-custom PDF=path/to/file.pdf)
run-custom:
	@if [ -z "$(PDF)" ]; then \
		echo "Error: Please provide PDF path: make run-custom PDF=path/to/file.pdf"; \
		exit 1; \
	fi
	python -m src.run_local --custom-pdf "$(PDF)"

# Validate configuration
validate:
	python -m src.run_local --validate-config

# Run individual steps
select:
	python -m src.steps.select_arxiv

parse:
	python -m src.steps.upload_pdf

script:
	python -m src.steps.summarize_script

# Run tests (placeholder)
test:
	@echo "Running tests..."
	python -m pytest tests/ -v || echo "No tests found yet"

# Show current state
status:
	@echo "=== Pipeline Status ==="
	@echo ""
	@echo "Candidate state:"
	@cat src/state/candidate_state.json | python -m json.tool 2>/dev/null || echo "No candidates"
	@echo ""
	@echo "Processed IDs:"
	@cat src/state/processed_ids.json | python -m json.tool 2>/dev/null || echo "No processed papers"
	@echo ""
	@echo "Generated files:"
	@ls -lh dist/ 2>/dev/null || echo "No files in dist/"

# View analytics
analytics:
	python -m src.view_analytics

# Test video visualization
test-viz:
	python -m src.audio.video_viz
