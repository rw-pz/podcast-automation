import google.generativeai as genai
import re
import time
import base64
from pathlib import Path
from typing import Optional, Union, Any
import PyPDF2


class GeminiClient:
    """Client for interacting with Google Gemini API with Document Understanding support"""

    def __init__(self, api_key: str, model_name: str = "gemini-1.5-pro"):
        """
        Initialize Gemini client

        Args:
            api_key: Google API key for Gemini
            model_name: Name of the Gemini model to use
        """
        genai.configure(api_key=api_key)
        
        # Log which model we're using
        print(f"🤖 Initializing Gemini with model: {model_name}")

        # Disable safety filters completely for academic research content
        # Research papers often contain terms that trigger false positives
        # MUST be passed to BOTH model initialization AND generate_content() calls
        self.safety_settings = [
            {
                "category": "HARM_CATEGORY_HARASSMENT",
                "threshold": "BLOCK_NONE"
            },
            {
                "category": "HARM_CATEGORY_HATE_SPEECH",
                "threshold": "BLOCK_NONE"
            },
            {
                "category": "HARM_CATEGORY_SEXUALLY_EXPLICIT",
                "threshold": "BLOCK_NONE"
            },
            {
                "category": "HARM_CATEGORY_DANGEROUS_CONTENT",
                "threshold": "BLOCK_NONE"
            }
        ]

        self.model = genai.GenerativeModel(
            model_name,
            safety_settings=self.safety_settings
        )
        self.model_name = model_name  # Store for debugging

    def generate(
        self,
        prompt: str,
        temperature: float = 0.7,
        max_tokens: Optional[int] = None
    ) -> str:
        """
        Generate text using Gemini

        Args:
            prompt: Input prompt
            temperature: Sampling temperature (0.0 to 1.0)
            max_tokens: Maximum tokens to generate

        Returns:
            Generated text
        """
        try:
            generation_config = {
                "temperature": temperature,
            }
            if max_tokens:
                generation_config["max_output_tokens"] = max_tokens

            response = self.model.generate_content(
                prompt,
                generation_config=generation_config,
                safety_settings=self.safety_settings
            )

            # Check if response was blocked by safety filters
            if not response.candidates:
                raise ValueError("Response blocked - no candidates returned. This may be due to safety filters.")

            candidate = response.candidates[0]

            # Check finish reason
            if candidate.finish_reason == 2:  # SAFETY
                safety_ratings = candidate.safety_ratings if hasattr(candidate, 'safety_ratings') else []
                if safety_ratings:
                    safety_info = "\n".join([f"  - {r.category.name}: {r.probability.name}" for r in safety_ratings])
                    raise ValueError(f"Response blocked by safety filters:\n{safety_info}\n\nTip: This paper may contain terms triggering content filters. Try a different paper or adjust content cleaning.")
                else:
                    raise ValueError("Response blocked by safety filters (no specific ratings provided). The paper content may be triggering filters.")

            if candidate.finish_reason == 3:  # RECITATION
                raise ValueError("Response blocked due to recitation concerns")

            if candidate.finish_reason not in [0, 1]:  # STOP or MAX_TOKENS
                raise ValueError(f"Unexpected finish reason: {candidate.finish_reason}")

            return response.text

        except ValueError as e:
            print(f"Error generating with Gemini: {e}")
            raise
        except Exception as e:
            print(f"Error generating with Gemini: {e}")
            raise

    def upload_pdf(self, pdf_path: Path, display_name: Optional[str] = None) -> Any:
        """
        Upload PDF to Gemini File API for document understanding

        Args:
            pdf_path: Path to PDF file
            display_name: Optional display name for the file

        Returns:
            File handle for use in generate_content()

        Raises:
            Exception: If upload fails
        """
        try:
            print(f"Uploading PDF to Gemini File API: {pdf_path}")

            # Upload file to Gemini
            uploaded_file = genai.upload_file(
                path=str(pdf_path),
                display_name=display_name or pdf_path.name
            )

            print(f"Upload complete. File URI: {uploaded_file.uri}")
            print(f"File will be available for 48 hours")

            # Wait for file to be processed (usually quick for PDFs)
            # File API processes files asynchronously, need to wait until state is ACTIVE
            max_wait_time = 60  # seconds
            start_time = time.time()

            while uploaded_file.state.name == "PROCESSING":
                if time.time() - start_time > max_wait_time:
                    raise TimeoutError(f"File processing timeout after {max_wait_time}s")

                print("Waiting for file to be processed...")
                time.sleep(2)
                uploaded_file = genai.get_file(uploaded_file.name)

            if uploaded_file.state.name == "FAILED":
                raise ValueError(f"File processing failed: {uploaded_file.state}")

            print(f"File ready for processing (state: {uploaded_file.state.name})")
            return uploaded_file

        except Exception as e:
            print(f"Error uploading PDF to Gemini: {e}")
            raise

    def delete_file(self, file: Any):
        """
        Delete uploaded file from Gemini File API

        Args:
            file: File handle to delete
        """
        try:
            genai.delete_file(file.name)
            print(f"Deleted file: {file.name}")
        except Exception as e:
            print(f"Warning: Could not delete file {file.name}: {e}")

    def extract_text_from_pdf(self, pdf_path: Path, preview: bool = False) -> str:
        """
        Extract text content from PDF file as fallback when File API is blocked
        
        Args:
            pdf_path: Path to PDF file
            preview: If True, print first 500 chars of extracted text for debugging
            
        Returns:
            Extracted text content
        """
        try:
            print(f"Extracting text from PDF: {pdf_path}")
            text_content = []
            
            with open(pdf_path, 'rb') as file:
                pdf_reader = PyPDF2.PdfReader(file)
                num_pages = len(pdf_reader.pages)
                print(f"PDF has {num_pages} pages")
                
                for page_num in range(num_pages):
                    page = pdf_reader.pages[page_num]
                    text = page.extract_text()
                    if text.strip():
                        text_content.append(f"--- Page {page_num + 1} ---\n{text}")
            
            full_text = "\n\n".join(text_content)
            print(f"Extracted {len(full_text)} characters from PDF")
            
            # Show preview for debugging if requested
            if preview and full_text:
                preview_text = full_text[:500].replace('\n', ' ')
                print(f"\n📄 PDF TEXT PREVIEW (first 500 chars):")
                print(f"{preview_text}...")
                print()
            
            # Truncate if too long (Gemini has token limits)
            max_chars = 800000  # ~200k tokens
            if len(full_text) > max_chars:
                print(f"Warning: Text too long ({len(full_text)} chars), truncating to {max_chars}")
                full_text = full_text[:max_chars] + "\n\n[... content truncated ...]"
            
            return full_text
            
        except Exception as e:
            print(f"Error extracting text from PDF: {e}")
            raise

    def load_prompt_template(self, template_path: Path, **kwargs) -> str:
        """
        Load and format a prompt template

        Args:
            template_path: Path to template file
            **kwargs: Variables to substitute in template

        Returns:
            Formatted prompt string
        """
        with open(template_path, 'r', encoding='utf-8') as f:
            template = f.read()

        return template.format(**kwargs)

    def score_paper(self, paper: dict, rank_prompt_template: Path) -> float:
        """
        Score a paper using LLM

        Args:
            paper: Paper metadata dictionary
            rank_prompt_template: Path to ranking prompt template

        Returns:
            Score (0-10)
        """
        prompt = self.load_prompt_template(
            rank_prompt_template,
            title=paper["title"],
            abstract=paper["abstract"],
            categories=", ".join(paper["categories"]),
            authors=", ".join(paper["authors"][:3])  # First 3 authors
        )

        try:
            response = self.generate(prompt, temperature=0.3)
            # Extract score from response (expecting format like "Score: 8.5")
            score_line = [line for line in response.split("\n") if "score" in line.lower()]
            if score_line:
                import re
                numbers = re.findall(r'\d+\.?\d*', score_line[0])
                if numbers:
                    return float(numbers[0])

            return 5.0  # Default middle score if parsing fails

        except Exception as e:
            print(f"Error scoring paper: {e}")
            return 5.0

    def generate_outline_inline_pdf(
        self,
        pdf_path: Path,
        outline_prompt_template: Path,
        host_a_name: str,
        host_b_name: str,
        use_simple_prompt: bool = False,
        use_ultra_minimal_prompt: bool = False
    ) -> str:
        """
        Generate outline using inline PDF (base64) - bypasses File API
        This method may avoid some safety filter triggers associated with File API

        Args:
            pdf_path: Path to local PDF file
            outline_prompt_template: Path to outline prompt
            host_a_name: Name of first host
            host_b_name: Name of second host
            use_simple_prompt: Use simplified prompt to avoid filter triggers

        Returns:
            Outline text
        """
        try:
            # Load and encode PDF as base64
            print(f"Loading PDF for inline processing: {pdf_path}")
            with open(pdf_path, 'rb') as f:
                pdf_bytes = f.read()

            pdf_size_mb = len(pdf_bytes) / (1024 * 1024)
            print(f"PDF size: {pdf_size_mb:.2f} MB")

            if pdf_size_mb > 20:
                raise ValueError(f"PDF too large for inline method ({pdf_size_mb:.2f} MB > 20 MB)")

            # Use ultra-minimal prompt if requested (highest priority)
            if use_ultra_minimal_prompt:
                prompt_path = outline_prompt_template.parent / "outline_prompt_ultra_minimal.txt"
                if prompt_path.exists():
                    print("Using ULTRA-MINIMAL prompt to bypass filters")
                    outline_prompt_template = prompt_path
            # Use simple prompt if requested
            elif use_simple_prompt:
                prompt_path = outline_prompt_template.parent / "outline_prompt_simple.txt"
                if prompt_path.exists():
                    print("Using simplified prompt to avoid filter triggers")
                    outline_prompt_template = prompt_path
            
            # Load prompt
            prompt_text = self.load_prompt_template(
                outline_prompt_template,
                host_a_name=host_a_name,
                host_b_name=host_b_name
            )
            
            print("Generating outline with inline PDF (base64)...")
            
            # Create inline data part
            # Note: Using the newer API format for inline PDF
            response = self.model.generate_content(
                [
                    {
                        "mime_type": "application/pdf",
                        "data": base64.b64encode(pdf_bytes).decode('utf-8')
                    },
                    prompt_text
                ],
                generation_config={"temperature": 0.7, "max_output_tokens": 2000},
                safety_settings=self.safety_settings
            )
            
            # Check response
            if hasattr(response, 'prompt_feedback') and response.prompt_feedback:
                feedback = response.prompt_feedback
                if hasattr(feedback, 'block_reason') and feedback.block_reason:
                    block_reason = feedback.block_reason
                    print(f"INLINE PDF - Prompt blocked: {block_reason}")
                    raise ValueError(f"Inline PDF prompt blocked: {block_reason}")
            
            if not response.candidates or len(response.candidates) == 0:
                raise ValueError("Inline PDF method - no candidates returned")
            
            candidate = response.candidates[0]
            if candidate.finish_reason == 2:  # SAFETY
                raise ValueError("Inline PDF method blocked by safety filters")
            
            print("✅ Inline PDF method succeeded!")
            return response.text
            
        except Exception as e:
            print(f"Error with inline PDF method: {e}")
            raise

    def generate_outline(
        self,
        pdf_file: Any,
        outline_prompt_template: Path,
        host_a_name: str,
        host_b_name: str
    ) -> str:
        """
        Generate two-speaker outline using Document Understanding

        Args:
            pdf_file: Uploaded PDF file handle from upload_pdf()
            outline_prompt_template: Path to outline prompt
            host_a_name: Name of first host
            host_b_name: Name of second host

        Returns:
            Outline text

        Raises:
            ValueError: If generation fails
        """
        try:
            # Load prompt template (without paper_content variable)
            prompt_text = self.load_prompt_template(
                outline_prompt_template,
                host_a_name=host_a_name,
                host_b_name=host_b_name
            )

            print("Generating outline with Document Understanding...")

            # Generate with PDF file as part of the prompt
            # Gemini will natively understand the PDF content including tables, figures, equations
            response = self.model.generate_content(
                [pdf_file, prompt_text],
                generation_config={"temperature": 0.7, "max_output_tokens": 2000},
                safety_settings=self.safety_settings,
                request_options={"timeout": 600}  # 10 minute timeout
            )

            # Debug: print full response structure
            print(f"DEBUG - Response type: {type(response)}")
            print(f"DEBUG - Has candidates: {hasattr(response, 'candidates')}")
            if hasattr(response, 'candidates'):
                print(f"DEBUG - Num candidates: {len(response.candidates) if response.candidates else 0}")
            print(f"DEBUG - Has prompt_feedback: {hasattr(response, 'prompt_feedback')}")
            
            # Check if prompt was blocked (before generation)
            if hasattr(response, 'prompt_feedback') and response.prompt_feedback:
                feedback = response.prompt_feedback
                print(f"DEBUG - Prompt feedback: {feedback}")
                if hasattr(feedback, 'block_reason') and feedback.block_reason:
                    block_reason = feedback.block_reason
                    print(f"DEBUG - Block reason: {block_reason}")
                    safety_ratings = feedback.safety_ratings if hasattr(feedback, 'safety_ratings') else []
                    if safety_ratings:
                        safety_info = "\n".join([f"  - {r.category.name if hasattr(r.category, 'name') else r.category}: {r.probability.name if hasattr(r.probability, 'name') else r.probability}" for r in safety_ratings])
                        print(f"DEBUG - Safety ratings:\n{safety_info}")
                        raise ValueError(f"Prompt blocked by safety filters (reason: {block_reason}):\n{safety_info}")
                    raise ValueError(f"Prompt blocked (reason: {block_reason})")

            # Check if response was blocked
            if not response.candidates or len(response.candidates) == 0:
                print("DEBUG - No candidates in response")
                # Try to extract more info
                if hasattr(response, '_result'):
                    print(f"DEBUG - Raw result: {response._result}")
                raise ValueError("Response blocked - no candidates returned. PDF content may be triggering safety filters.")

            candidate = response.candidates[0]
            print(f"DEBUG - Finish reason: {candidate.finish_reason}")
            if hasattr(candidate, 'safety_ratings'):
                print(f"DEBUG - Candidate safety ratings: {candidate.safety_ratings}")
            
            if candidate.finish_reason == 2:  # SAFETY
                safety_ratings = candidate.safety_ratings if hasattr(candidate, 'safety_ratings') else []
                if safety_ratings:
                    safety_info = "\n".join([f"  - {r.category.name if hasattr(r.category, 'name') else r.category}: {r.probability.name if hasattr(r.probability, 'name') else r.probability}" for r in safety_ratings])
                    print(f"Safety filter details:\n{safety_info}")
                    raise ValueError(f"Response blocked by safety filters:\n{safety_info}")
                raise ValueError("Response blocked by safety filters (no details available). This may be a PDF content issue.")

            return response.text

        except Exception as e:
            print(f"Error generating outline: {e}")
            raise

    def generate_outline_from_text(
        self,
        paper_text: str,
        outline_prompt_template: Path,
        host_a_name: str,
        host_b_name: str
    ) -> str:
        """
        Generate outline from extracted PDF text (fallback method)
        
        Args:
            paper_text: Extracted text content from PDF
            outline_prompt_template: Path to outline prompt
            host_a_name: Name of first host
            host_b_name: Name of second host
            
        Returns:
            Outline text
        """
        try:
            # Load prompt template
            prompt_text = self.load_prompt_template(
                outline_prompt_template,
                host_a_name=host_a_name,
                host_b_name=host_b_name
            )
            
            # Modify prompt to work with extracted text
            full_prompt = f"""The research paper content is provided below as extracted text.

PAPER CONTENT:
{paper_text}

{prompt_text}"""

            print("Generating outline from extracted text...")
            
            response = self.model.generate_content(
                full_prompt,
                generation_config={"temperature": 0.7, "max_output_tokens": 2000},
                safety_settings=self.safety_settings
            )
            
            # Check response
            if not response.candidates or len(response.candidates) == 0:
                raise ValueError("Response blocked - no candidates returned")
            
            candidate = response.candidates[0]
            if candidate.finish_reason == 2:  # SAFETY
                safety_ratings = candidate.safety_ratings if hasattr(candidate, 'safety_ratings') else []
                if safety_ratings:
                    safety_info = "\n".join([f"  - {r.category.name if hasattr(r.category, 'name') else r.category}: {r.probability.name if hasattr(r.probability, 'name') else r.probability}" for r in safety_ratings])
                    raise ValueError(f"Text-based outline also blocked by safety filters:\n{safety_info}")
                raise ValueError("Text-based outline blocked by safety filters")
            
            return response.text
            
        except Exception as e:
            print(f"Error generating outline from text: {e}")
            raise

    def generate_script_inline_pdf(
        self,
        pdf_path: Path,
        outline: str,
        narrative_prompt_template: Path,
        host_a_name: str,
        host_b_name: str,
        max_length: int = 2000,
        use_simple_prompt: bool = False,
        use_ultra_minimal_prompt: bool = False
    ) -> str:
        """
        Generate script using inline PDF (base64) - bypasses File API

        Args:
            pdf_path: Path to local PDF file
            outline: Paper outline
            narrative_prompt_template: Path to narrative prompt
            host_a_name: Name of first host
            host_b_name: Name of second host
            max_length: Maximum script length
            use_simple_prompt: Use simplified prompt to avoid filter triggers

        Returns:
            Script with speaker labels
        """
        try:
            # Load and encode PDF
            with open(pdf_path, 'rb') as f:
                pdf_bytes = f.read()

            # Use ultra-minimal prompt if requested (highest priority)
            if use_ultra_minimal_prompt:
                prompt_path = narrative_prompt_template.parent / "narrative_prompt_ultra_minimal.txt"
                if prompt_path.exists():
                    print("Using ULTRA-MINIMAL narrative prompt to bypass filters")
                    narrative_prompt_template = prompt_path
            # Use simple prompt if requested
            elif use_simple_prompt:
                prompt_path = narrative_prompt_template.parent / "narrative_prompt_simple.txt"
                if prompt_path.exists():
                    print("Using simplified narrative prompt")
                    narrative_prompt_template = prompt_path
            
            # Load prompt
            prompt_text = self.load_prompt_template(
                narrative_prompt_template,
                outline=outline,
                host_a_name=host_a_name,
                host_b_name=host_b_name,
                max_words=max_length
            )
            
            print("Generating script with inline PDF (base64)...")
            
            response = self.model.generate_content(
                [
                    {
                        "mime_type": "application/pdf",
                        "data": base64.b64encode(pdf_bytes).decode('utf-8')
                    },
                    prompt_text
                ],
                generation_config={"temperature": 0.8, "max_output_tokens": 4000},
                safety_settings=self.safety_settings
            )
            
            # Check response
            if not response.candidates or len(response.candidates) == 0:
                raise ValueError("Inline PDF script method - no candidates returned")
            
            candidate = response.candidates[0]
            if candidate.finish_reason == 2:  # SAFETY
                raise ValueError("Inline PDF script method blocked by safety filters")
            
            return response.text
            
        except Exception as e:
            print(f"Error with inline PDF script method: {e}")
            raise

    def generate_script(
        self,
        pdf_file: Any,
        outline: str,
        narrative_prompt_template: Path,
        host_a_name: str,
        host_b_name: str,
        max_length: int = 2000
    ) -> str:
        """
        Generate conversational two-speaker script using Document Understanding

        Args:
            pdf_file: Uploaded PDF file handle from upload_pdf()
            outline: Paper outline
            narrative_prompt_template: Path to narrative prompt
            host_a_name: Name of first host
            host_b_name: Name of second host
            max_length: Maximum script length

        Returns:
            Script with speaker labels

        Raises:
            ValueError: If generation fails
        """
        try:
            # Load prompt template with outline
            prompt_text = self.load_prompt_template(
                narrative_prompt_template,
                outline=outline,
                host_a_name=host_a_name,
                host_b_name=host_b_name,
                max_words=max_length
            )

            print("Generating script with Document Understanding...")

            # Generate with PDF file + outline
            # Gemini can reference the full PDF context while following the outline
            response = self.model.generate_content(
                [pdf_file, prompt_text],
                generation_config={"temperature": 0.8, "max_output_tokens": 4000},
                safety_settings=self.safety_settings
            )

            # Check if response was blocked
            if not response.candidates:
                raise ValueError("Response blocked - no candidates returned")

            candidate = response.candidates[0]
            if candidate.finish_reason == 2:  # SAFETY
                raise ValueError("Response blocked by safety filters")

            return response.text

        except Exception as e:
            print(f"Error generating script: {e}")
            raise

    def generate_script_from_text(
        self,
        paper_text: str,
        outline: str,
        narrative_prompt_template: Path,
        host_a_name: str,
        host_b_name: str,
        max_length: int = 2000
    ) -> str:
        """
        Generate script from extracted PDF text (fallback method)
        
        Args:
            paper_text: Extracted text content from PDF
            outline: Paper outline
            narrative_prompt_template: Path to narrative prompt
            host_a_name: Name of first host
            host_b_name: Name of second host
            max_length: Maximum script length
            
        Returns:
            Script with speaker labels
        """
        try:
            # Load prompt template
            prompt_text = self.load_prompt_template(
                narrative_prompt_template,
                outline=outline,
                host_a_name=host_a_name,
                host_b_name=host_b_name,
                max_words=max_length
            )
            
            # Modify prompt to work with extracted text
            full_prompt = f"""The research paper content is provided below as extracted text.

PAPER CONTENT:
{paper_text}

{prompt_text}"""

            print("Generating script from extracted text...")
            
            response = self.model.generate_content(
                full_prompt,
                generation_config={"temperature": 0.8, "max_output_tokens": 4000},
                safety_settings=self.safety_settings
            )
            
            # Check response
            if not response.candidates or len(response.candidates) == 0:
                raise ValueError("Response blocked - no candidates returned")
            
            candidate = response.candidates[0]
            if candidate.finish_reason == 2:  # SAFETY
                raise ValueError("Text-based script blocked by safety filters")
            
            return response.text
            
        except Exception as e:
            print(f"Error generating script from text: {e}")
            raise
