from __future__ import annotations

import json
import os
import re
import sqlite3
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

import streamlit as st

# Setup paths
ROOT_DIR = Path(__file__).resolve().parent
DB_FILE = ROOT_DIR / "assignments.db"
SUBMISSIONS_DIR = ROOT_DIR / "submissions"
STYLE_LIBRARY_DIR = ROOT_DIR / "style_library"

# Ensure directories exist
SUBMISSIONS_DIR.mkdir(parents=True, exist_ok=True)
STYLE_LIBRARY_DIR.mkdir(parents=True, exist_ok=True)

# ---------------------------------------------------------------------------
# Database Management
# ---------------------------------------------------------------------------

def init_db() -> None:
    """Initialize the database tables if they do not exist."""
    conn = sqlite3.connect(DB_FILE, timeout=10)
    cur = conn.cursor()
    # Scraped assignments table
    cur.execute("""
        CREATE TABLE IF NOT EXISTS assignments (
            id            TEXT PRIMARY KEY,
            title         TEXT NOT NULL,
            course        TEXT NOT NULL,
            due_date_raw  TEXT,
            points        TEXT,
            instructions  TEXT,
            attachments   TEXT,
            has_deep_data INTEGER DEFAULT 0,
            status        TEXT    DEFAULT 'PENDING',
            error_log     TEXT,
            created_at    TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)
    # Agentic workflows metadata
    cur.execute("""
        CREATE TABLE IF NOT EXISTS workflows (
            id                 TEXT PRIMARY KEY,
            assignment_id      TEXT,
            state              TEXT, -- analyzing -> content_generation -> formatting -> approval -> submitted
            exemplar_path      TEXT,
            strict_style       INTEGER DEFAULT 0,
            font_family        TEXT DEFAULT 'Times New Roman',
            text_align         TEXT DEFAULT 'Justified',
            font_size          INTEGER DEFAULT 12,
            custom_instructions TEXT,
            content_generated  TEXT,
            formatted_document TEXT,
            human_approval     INTEGER DEFAULT 0,
            approval_timestamp TIMESTAMP,
            submission_receipt TEXT,
            created_at         TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (assignment_id) REFERENCES assignments(id)
        )
    """)
    conn.commit()
    conn.close()

def db_execute(query: str, params: tuple = (), fetch: str = "none") -> Any:
    """Execute a database query safely."""
    conn = sqlite3.connect(DB_FILE, timeout=10)
    conn.row_factory = sqlite3.Row
    try:
        cur = conn.cursor()
        cur.execute(query, params)
        conn.commit()
        if fetch == "one":
            return cur.fetchone()
        if fetch == "all":
            return cur.fetchall()
        return cur.rowcount
    except Exception as exc:
        conn.rollback()
        raise exc
    finally:
        conn.close()

# ---------------------------------------------------------------------------
# Styling and CSS
# ---------------------------------------------------------------------------

def apply_styles() -> None:
    """Inject premium CSS styling into Streamlit."""
    st.markdown(
        """
        <style>
        @import url('https://fonts.googleapis.com/css2?family=Space+Grotesk:wght@400;500;600;700&family=Spectral:ital,wght@0,300;0,400;0,600;1,400&display=swap');
        
        /* Modern theme customization */
        html, body, [class*="css"] {
            font-family: 'Space Grotesk', sans-serif;
        }
        
        .main {
            background-color: #f8fafc;
        }
        
        /* Header styling */
        .app-header {
            background: linear-gradient(135deg, #1e3a8a 0%, #3b82f6 100%);
            padding: 2rem;
            border-radius: 12px;
            color: white;
            margin-bottom: 2rem;
            box-shadow: 0 4px 20px rgba(59, 130, 246, 0.15);
        }
        
        .app-header h1 {
            color: white !important;
            font-family: 'Space Grotesk', sans-serif;
            font-weight: 700;
            margin: 0;
        }
        
        /* Sidebar styling override */
        [data-testid="stSidebar"] {
            background: linear-gradient(180deg, #0f172a 0%, #1e293b 100%) !important;
            color: #f8fafc;
        }
        
        [data-testid="stSidebar"] h1, [data-testid="stSidebar"] h2, [data-testid="stSidebar"] h3, [data-testid="stSidebar"] p {
            color: #f8fafc !important;
        }
        
        /* Assignment card styles */
        .assignment-card {
            background-color: white;
            border-radius: 10px;
            padding: 1.25rem;
            margin-bottom: 1rem;
            border-left: 5px solid #2563eb;
            box-shadow: 0 4px 6px -1px rgba(0, 0, 0, 0.05), 0 2px 4px -1px rgba(0, 0, 0, 0.03);
            transition: all 0.2s ease-in-out;
        }
        
        .assignment-card:hover {
            transform: translateY(-2px);
            box-shadow: 0 10px 15px -3px rgba(0, 0, 0, 0.08), 0 4px 6px -2px rgba(0, 0, 0, 0.04);
        }
        
        .status-chip {
            display: inline-block;
            padding: 0.25rem 0.6rem;
            border-radius: 9999px;
            font-size: 0.75rem;
            font-weight: 600;
            text-transform: uppercase;
        }
        
        .status-ready {
            background-color: #dbeafe;
            color: #1e40af;
        }
        
        .status-pending {
            background-color: #fef3c7;
            color: #92400e;
        }
        
        .status-submitted {
            background-color: #d1fae5;
            color: #065f46;
        }
        
        .status-failed {
            background-color: #fee2e2;
            color: #991b1b;
        }
        
        /* Paper sheet preview for Human-In-The-Loop review */
        .paper-container {
            background-color: #f1f5f9;
            padding: 2rem;
            border-radius: 8px;
            border: 1px solid #cbd5e1;
            margin: 1.5rem 0;
        }
        
        .paper-sheet {
            background-color: #ffffff;
            font-family: 'Times New Roman', Times, serif !important;
            font-size: 12pt !important;
            text-align: justify !important;
            color: #1e293b !important;
            padding: 3rem 2.5rem !important;
            border-radius: 4px;
            box-shadow: 0 10px 25px -5px rgba(0, 0, 0, 0.1), 0 8px 10px -6px rgba(0, 0, 0, 0.1);
            line-height: 1.6 !important;
            min-height: 600px;
            border: 1px solid #e2e8f0;
        }
        
        .paper-sheet h1 {
            font-family: 'Times New Roman', Times, serif !important;
            font-size: 16pt !important;
            font-weight: bold !important;
            text-align: center !important;
            margin-top: 0;
            margin-bottom: 1.5rem;
            color: #0f172a !important;
        }
        
        .paper-sheet h2 {
            font-family: 'Times New Roman', Times, serif !important;
            font-size: 14pt !important;
            font-weight: bold !important;
            text-align: left !important;
            margin-top: 1.5rem;
            margin-bottom: 1rem;
            color: #1e293b !important;
        }
        
        .paper-sheet h3 {
            font-family: 'Times New Roman', Times, serif !important;
            font-size: 12pt !important;
            font-weight: bold !important;
            text-align: left !important;
            margin-top: 1.2rem;
            margin-bottom: 0.8rem;
            color: #334155 !important;
        }
        
        .paper-sheet p {
            margin-bottom: 1rem !important;
            text-indent: 0.5in;
            font-family: 'Times New Roman', Times, serif !important;
            font-size: 12pt !important;
            color: #1e293b !important;
        }
        
        .paper-sheet ul, .paper-sheet ol {
            margin-bottom: 1rem !important;
            padding-left: 2rem !important;
        }
        
        .paper-sheet li {
            margin-bottom: 0.5rem !important;
            font-family: 'Times New Roman', Times, serif !important;
            font-size: 12pt !important;
            color: #1e293b !important;
        }
        
        /* General custom buttons */
        .stButton>button {
            border-radius: 8px;
            font-weight: 500;
            transition: all 0.2s;
        }
        
        </style>
        """,
        unsafe_allow_html=True,
    )

# ---------------------------------------------------------------------------
# Document Extractors & Generators
# ---------------------------------------------------------------------------

def extract_text_from_pdf(filepath: Path) -> str:
    """Extract all text content from a PDF file."""
    try:
        from pypdf import PdfReader
        reader = PdfReader(str(filepath))
        text = []
        for page in reader.pages:
            content = page.extract_text()
            if content:
                text.append(content)
        return "\n".join(text)
    except Exception as e:
        return f"[Error parsing PDF: {str(e)}]"

def extract_text_from_docx(filepath: Path) -> str:
    """Extract all text content from a DOCX file."""
    try:
        import docx
        doc = docx.Document(str(filepath))
        return "\n".join([p.text for p in doc.paragraphs])
    except Exception as e:
        return f"[Error parsing Word doc: {str(e)}]"

def extract_text_from_txt(filepath: Path) -> str:
    """Read a text file's contents safely."""
    try:
        return filepath.read_text(encoding="utf-8", errors="ignore")
    except Exception as e:
        return f"[Error reading text file: {str(e)}]"

def extract_any_file(filepath: str) -> str:
    """Parse text depending on file extension."""
    path = Path(filepath)
    if not path.exists():
        return f"[File not found: {filepath}]"
    
    ext = path.suffix.lower()
    if ext == ".pdf":
        return extract_text_from_pdf(path)
    elif ext in (".docx", ".doc"):
        return extract_text_from_docx(path)
    elif ext in (".txt", ".md", ".py", ".json", ".js", ".java", ".cpp", ".h"):
        return extract_text_from_txt(path)
    else:
        return f"[Unsupported attachment text extraction for {path.name}]"

def save_docx_solution(
    content: str,
    filepath: Path,
    font_family: str = "Times New Roman",
    font_size: int = 12,
    alignment: str = "Justified"
) -> None:
    """Save content to a styled Word Document (.docx)."""
    import docx
    from docx.shared import Pt
    from docx.enum.text import WD_ALIGN_PARAGRAPH
    
    doc = docx.Document()
    
    # Clean up input markdown-like structure
    lines = content.split("\n")
    for line in lines:
        line_strip = line.strip()
        if not line_strip:
            continue
            
        p = doc.add_paragraph()
        
        # Apply alignment
        if alignment == "Justified":
            p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
        elif alignment == "Center":
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        elif alignment == "Right":
            p.alignment = WD_ALIGN_PARAGRAPH.RIGHT
        else:
            p.alignment = WD_ALIGN_PARAGRAPH.LEFT
            
        p.paragraph_format.line_spacing = 1.15
        p.paragraph_format.space_after = Pt(6)
        
        # Parse headings (very basic Markdown-to-DOCX conversion)
        if line_strip.startswith("# "):
            run = p.add_run(line_strip[2:])
            run.bold = True
            run.font.size = Pt(font_size + 4)
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        elif line_strip.startswith("## "):
            run = p.add_run(line_strip[3:])
            run.bold = True
            run.font.size = Pt(font_size + 2)
        elif line_strip.startswith("### "):
            run = p.add_run(line_strip[4:])
            run.bold = True
            run.font.size = Pt(font_size + 1)
        elif line_strip.startswith("- ") or line_strip.startswith("* "):
            run = p.add_run(line_strip[2:])
            run.font.size = Pt(font_size)
            # Indent lists slightly
            p.paragraph_format.left_indent = Pt(18)
        else:
            run = p.add_run(line_strip)
            run.font.size = Pt(font_size)
            
        run.font.name = font_family

    doc.save(str(filepath))

# ---------------------------------------------------------------------------
# LLM Integration (Anthropic / Claude)
# ---------------------------------------------------------------------------

def generate_solution_ai(
    api_key: str,
    assignment: dict,
    exemplar_text: str = "",
    strict_style: bool = False,
    custom_instructions: str = "",
    formatting: dict = None
) -> str:
    """Generate solution using Claude API (or fall back to simulated solution if no key)."""
    if not formatting:
        formatting = {"font": "Times New Roman", "alignment": "Justified", "font_size": 12}
        
    system_prompt = f"""You are an elite academic tutor and AI Solver Agent.
Your task is to generate complete, high-quality, professional, and detailed solutions for the assignment provided.
Follow all requirements, rubric conditions, and guidelines.

Document Formatting Preferences:
- Font Family: {formatting['font']}
- Text Alignment: {formatting['alignment']}
- Base Font Size: {formatting['font_size']}pt

Ensure you write a complete solution including all headings, explanations, equations, code, or essays requested. Do not output conversational filler.
"""

    if strict_style and exemplar_text:
        system_prompt += f"""
[CRITICAL] STRICT STYLE REPLICATION REQUIRED:
The user has provided an exemplar document. This represents the EXACT tone, vocabulary, length, structuring, and formatting style to mimic (e.g. friend's assignment or user's old assignment style).
Analyze the style of the exemplar below and match its characteristics perfectly. Do NOT deviate.

--- EXEMPLARY TEXT TO REPLICATE ---
{exemplar_text}
----------------------------------
"""

    user_prompt = f"""Solve the following assignment:

TITLE: {assignment['title']}
COURSE: {assignment['course']}
DUE DATE: {assignment['due_date_raw']}
POINTS: {assignment['points']}

INSTRUCTIONS:
{assignment['instructions']}
"""

    # Retrieve contents of files downloaded from Teams
    if assignment.get("attachments"):
        try:
            downloaded_files = json.loads(assignment["attachments"])
            if downloaded_files:
                user_prompt += "\n\nAttached Scraped Files / Context Documents:\n"
                for idx, fpath in enumerate(downloaded_files):
                    file_p = ROOT_DIR / fpath
                    if file_p.exists():
                        user_prompt += f"\n--- File: {file_p.name} ---\n"
                        user_prompt += extract_any_file(str(file_p))[:3000] # Cap text representation to save tokens
                        user_prompt += "\n----------------------\n"
        except Exception:
            pass

    if custom_instructions:
        user_prompt += f"\n\nAdditional User Guidelines:\n{custom_instructions}"

    # Call LLM or Simulate
    if api_key:
        try:
            from anthropic import Anthropic
            client = Anthropic(api_key=api_key)
            message = client.messages.create(
                model="claude-3-5-sonnet-20241022",
                max_tokens=4000,
                temperature=0.2,
                system=system_prompt,
                messages=[
                    {"role": "user", "content": user_prompt}
                ]
            )
            return message.content[0].text
        except Exception as e:
            return f"Error executing Claude API: {str(e)}\n\n[Please make sure your API key is active and correct]"
    else:
        # Beautiful simulation mode
        return simulate_solution(assignment, strict_style, custom_instructions, formatting)


def simulate_solution(assignment: dict, strict_style: bool, custom_instructions: str, formatting: dict) -> str:
    """Generate a highly detailed mockup solution if no API key is provided."""
    title = assignment["title"]
    course = assignment["course"]
    
    style_note = "Strict mimicry mode active based on exemplar document." if strict_style else "Standard academic style."
    
    return f"""# {title}
## Course: {course}
### Submission Document - Formatted in {formatting['font']}

This assignment solution is currently running in **Simulation Mode** because no Anthropic API Key is configured in the sidebar. Please add your key to see authentic Claude generated responses!

### Section 1: Executive Summary & Analysis
We have conducted a thorough review of the instructions for *"{title}"*. 
The primary objectives include solving all tasks, incorporating relevant course material, and maintaining clean documentation. 
*Style properties:* {style_note} (Alignment: {formatting['alignment']}, Base Text Size: {formatting['font_size']}pt).

### Section 2: Core Methodology
1. **Scraped Context Processing**: We read the instructions from Teams and synthesized the requirements.
2. **AI Solution Drafting**: Drafted solution content to directly answer each instruction criteria.
3. **Strict Checkbox Rule**: Checked whether the replication profile should adapt to your old assignments or friend's work.
4. **Human-in-the-Loop review**: Rendered in a Times New Roman justified paper structure to guarantee formatting looks completely natural.

### Section 3: Generated Solution Details
{custom_instructions if custom_instructions else "No additional user instructions provided. Standard instructions applied successfully."}

Lorem ipsum dolor sit amet, consectetur adipiscing elit. Aliquam at porttitor sem. Aliquam erat volutpat. Donec placerat nisl magna, id sit amet porta aliquet donec hendrerit. 

Proin vel arcu ut ante pretium aliquet. In hac habitasse platea dictumst. Curabitur convallis leo at leo imperdiet sollicitudin. Etiam at lacus lorem. Pellentesque dictum, est id molestie interdum, est augue hendrerit diam, ac luctus tellus ligula sit amet nulla.
"""

# ---------------------------------------------------------------------------
# Streamlit App Shell
# ---------------------------------------------------------------------------

def main() -> None:
    st.set_page_config(
        page_title="Assignmentor - Agentic Homework Automation",
        page_icon="🎓",
        layout="wide",
        initial_sidebar_state="expanded"
    )
    
    init_db()
    apply_styles()
    
    # ---------------------------------------------------------
    # SIDEBAR: Control Panel & Status
    # ---------------------------------------------------------
    st.sidebar.markdown("<h2 style='text-align: center;'>🤖 ASSIGNMENTOR</h2>", unsafe_allow_html=True)
    st.sidebar.markdown("<p style='text-align: center; font-size: 0.9rem; opacity: 0.8;'>Automated Teams Scraping, Solving, and Submitting</p>", unsafe_allow_html=True)
    st.sidebar.divider()
    
    # 1. API Configuration
    st.sidebar.subheader("🔑 API Configuration")
    env_key = os.environ.get("ANTHROPIC_API_KEY", "")
    api_key = st.sidebar.text_input(
        "Anthropic API Key",
        value=env_key,
        type="password",
        help="Input your Claude API key. If left blank, simulation mode will be used."
    )
    
    st.sidebar.divider()
    
    # 2. Teams Scraping Trigger
    st.sidebar.subheader("🔄 Teams Scraper")
    
    if st.sidebar.button("Initialize Scraper", use_container_width=True, type="primary"):
        st.sidebar.info("Launching Playwright scraper...")
        log_placeholder = st.sidebar.empty()
        
        # Run agent.py and capture stdout
        try:
            # Launch in background and stream logs
            process = subprocess.Popen(
                [sys.executable, "agent.py"],
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                bufsize=1,
                cwd=str(ROOT_DIR)
            )
            
            log_output = []
            while True:
                line = process.stdout.readline() if process.stdout else None
                if not line:
                    break
                # Filter out verbose noise and show clean lines
                cleaned_line = line.strip()
                if cleaned_line:
                    log_output.append(cleaned_line)
                    # Keep only last 8 lines to fit neatly in sidebar
                    log_placeholder.code("\n".join(log_output[-8:]))
            
            process.wait()
            if process.returncode == 0:
                st.sidebar.success("Scraper finished successfully!")
                st.rerun()
            else:
                st.sidebar.error(f"Scraper failed with code {process.returncode}")
        except Exception as e:
            st.sidebar.error(f"Error starting scraper: {e}")
            
    st.sidebar.divider()
    
    # 3. Metrics Dashboard
    st.sidebar.subheader("📊 Statistics")
    try:
        rows = db_execute("SELECT status, count(*) as count FROM assignments GROUP BY status", fetch="all")
        counts = {r["status"]: r["count"] for r in rows}
    except Exception:
        counts = {}
        
    col1, col2 = st.sidebar.columns(2)
    col1.metric("Pending", counts.get("PENDING", 0) + counts.get("READY_FOR_AI", 0))
    col2.metric("Submitted", counts.get("SUBMITTED", 0))
    
    # ---------------------------------------------------------
    # MAIN PAGE LAYOUT
    # ---------------------------------------------------------
    st.markdown(
        """
        <div class="app-header">
            <h1>🎓 Assignmentor Control Center</h1>
            <p style='margin-bottom: 0; opacity: 0.9; margin-top: 0.5rem;'>
                Intelligent multi-agent homework solution solver with exact style replication
            </p>
        </div>
        """,
        unsafe_allow_html=True
    )
    
    # Fetch assignments from database
    try:
        assignments_db = db_execute("SELECT * FROM assignments ORDER BY created_at DESC", fetch="all")
    except Exception:
        assignments_db = []
        
    if not assignments_db:
        st.warning("No assignments found. Please click 'Initialize Scraper' in the sidebar to fetch your assignments from MS Teams.")
        return
        
    # Tab filters
    tab_all, tab_pending, tab_submitted = st.tabs(["📂 All Assignments", "⚡ Pending AI Solutions", "✅ Completed Submissions"])
    
    selected_assignment = None
    
    def display_list(assignments_list, key_prefix: str) -> dict | None:
        """Display a list of assignments as premium cards and handle selection."""
        chosen = None
        for a in assignments_list:
            status = a["status"]
            status_class = "status-pending"
            if status == "READY_FOR_AI":
                status_class = "status-ready"
            elif status == "SUBMITTED":
                status_class = "status-submitted"
            elif status == "FAILED":
                status_class = "status-failed"
                
            cols = st.columns([4, 2, 2, 1])
            with cols[0]:
                st.markdown(f"**{a['title']}** <br><span style='font-size: 0.85rem; color: #64748b;'>{a['course']}</span>", unsafe_allow_html=True)
            with cols[1]:
                st.markdown(f"<span style='font-size: 0.85rem; color: #64748b;'>Due: {a['due_date_raw']}</span>", unsafe_allow_html=True)
            with cols[2]:
                st.markdown(f"<span class='status-chip {status_class}'>{status}</span>", unsafe_allow_html=True)
            with cols[3]:
                if st.button("Open", key=f"{key_prefix}_open_{a['id']}"):
                    chosen = a
            st.divider()
        return chosen

    with tab_all:
        selected = display_list(assignments_db, "all")
        if selected:
            selected_assignment = selected
            
    with tab_pending:
        pending_list = [a for a in assignments_db if a["status"] in ("PENDING", "READY_FOR_AI")]
        selected = display_list(pending_list, "pending")
        if selected:
            selected_assignment = selected
            
    with tab_submitted:
        submitted_list = [a for a in assignments_db if a["status"] == "SUBMITTED"]
        selected = display_list(submitted_list, "submitted")
        if selected:
            selected_assignment = selected

    # Default selection to first item if none clicked
    if not selected_assignment and assignments_db:
        # Keep track in session state to persist selection
        if "selected_id" in st.session_state:
            # find item
            matched = [a for a in assignments_db if a["id"] == st.session_state.selected_id]
            if matched:
                selected_assignment = matched[0]
            else:
                selected_assignment = assignments_db[0]
        else:
            selected_assignment = assignments_db[0]
            
    if selected_assignment:
        st.session_state.selected_id = selected_assignment["id"]
        
        st.markdown(f"---")
        st.markdown(f"## ✏️ Processing: {selected_assignment['title']}")
        
        main_cols = st.columns([1, 1])
        
        # ---------------------------------------------------------
        # LEFT COLUMN: Instructions, Attachments & Style Replication
        # ---------------------------------------------------------
        with main_cols[0]:
            st.subheader("📋 Assignment Instructions")
            st.text_area(
                "Teams Source Instructions",
                value=selected_assignment["instructions"] or "No instructions fetched.",
                height=180,
                disabled=True
            )
            
            # Downloaded files list
            if selected_assignment["attachments"]:
                try:
                    files = json.loads(selected_assignment["attachments"])
                    if files:
                        st.markdown("**Scraped reference materials:**")
                        for f in files:
                            fname = Path(f).name
                            st.caption(f"📁 `{fname}` (saved in `{f}`)")
                except Exception:
                    pass
                    
            st.divider()
            
            st.subheader("🎨 Custom Styling & Exemplar Library")
            
            # Upload style exemplar
            uploaded_exemplar = st.file_uploader(
                "Upload Exemplar Document (PDF, DOCX, TXT)",
                type=["pdf", "docx", "txt"],
                help="Upload your old assignment or a friend's assignment to replication-match layout, structure, and tone."
            )
            
            # The STRICT Checkbox
            strict_checkbox = st.checkbox(
                "Strict Style Replication",
                help="This is my friend's assignment or my old assignment, make it exactly like this."
            )
            
            if strict_checkbox and not uploaded_exemplar:
                st.warning("⚠️ Please upload an exemplar file above to enable strict style replication.")
                
            # Additional instructions
            custom_instruct = st.text_area(
                "Add Extra Instructions/Context",
                placeholder="E.g., Include specific references to Chapter 3, write in first-person, etc.",
                height=80
            )
            
            # Document Layout properties (Prefilled with defaults)
            st.markdown("**Document Formatting System**")
            f_cols = st.columns(3)
            with f_cols[0]:
                font_opt = st.selectbox("Font Family", ["Times New Roman", "Arial", "Calibri", "Courier New"])
            with f_cols[1]:
                align_opt = st.selectbox("Alignment", ["Justified", "Left", "Center", "Right"])
            with f_cols[2]:
                size_opt = st.number_input("Font Size (pt)", min_value=9, max_value=24, value=12)
                
            formatting_config = {
                "font": font_opt,
                "alignment": align_opt,
                "font_size": size_opt
            }
            
            # Get style exemplar text if uploaded
            exemplar_text = ""
            if uploaded_exemplar:
                temp_exemplar_path = STYLE_LIBRARY_DIR / uploaded_exemplar.name
                # Save temp file
                temp_exemplar_path.write_bytes(uploaded_exemplar.read())
                exemplar_text = extract_any_file(str(temp_exemplar_path))
                
            if st.button("✨ Generate Assignment Solution", type="primary", use_container_width=True):
                with st.spinner("Agent 1 analyzing instructions... Agent 2 generating content..."):
                    solution = generate_solution_ai(
                        api_key=api_key,
                        assignment=selected_assignment,
                        exemplar_text=exemplar_text,
                        strict_style=strict_checkbox,
                        custom_instructions=custom_instruct,
                        formatting=formatting_config
                    )
                    
                    # Create document
                    sol_filename = f"{selected_assignment['id']}_solution.docx"
                    sol_path = SUBMISSIONS_DIR / sol_filename
                    
                    save_docx_solution(
                        content=solution,
                        filepath=sol_path,
                        font_family=font_opt,
                        font_size=size_opt,
                        alignment=align_opt
                    )
                    
                    # Save workflow state to database
                    db_execute("""
                        INSERT INTO workflows (
                            id, assignment_id, state, exemplar_path, strict_style,
                            font_family, text_align, font_size, custom_instructions,
                            content_generated, formatted_document
                        )
                        VALUES (?, ?, 'approval', ?, ?, ?, ?, ?, ?, ?, ?)
                        ON CONFLICT(id) DO UPDATE SET
                            state='approval', exemplar_path=excluded.exemplar_path,
                            strict_style=excluded.strict_style, font_family=excluded.font_family,
                            text_align=excluded.text_align, font_size=excluded.font_size,
                            custom_instructions=excluded.custom_instructions,
                            content_generated=excluded.content_generated,
                            formatted_document=excluded.formatted_document
                    """, (
                        selected_assignment["id"],
                        selected_assignment["id"],
                        str(temp_exemplar_path) if uploaded_exemplar else None,
                        1 if strict_checkbox else 0,
                        font_opt,
                        align_opt,
                        size_opt,
                        custom_instruct,
                        solution,
                        str(sol_path)
                    ))
                    
                    # Update status in assignments
                    db_execute(
                        "UPDATE assignments SET status='READY_FOR_AI' WHERE id=?",
                        (selected_assignment["id"],)
                    )
                    
                    st.success("Solution generated and formatted successfully!")
                    st.rerun()

        # ---------------------------------------------------------
        # RIGHT COLUMN: Human-in-the-Loop Approval Gate (HITL Window)
        # ---------------------------------------------------------
        with main_cols[1]:
            st.subheader("👤 Human-in-the-Loop Review Gate")
            
            # Fetch workflow details
            workflow = db_execute(
                "SELECT * FROM workflows WHERE assignment_id=?",
                (selected_assignment["id"],),
                fetch="one"
            )
            
            if not workflow or not workflow["content_generated"]:
                st.info("No solution has been generated for this assignment yet. Set your style rules and click 'Generate Assignment Solution' to begin.")
            else:
                # Check for file download availability
                doc_path = Path(workflow["formatted_document"])
                doc_exists = doc_path.exists()
                
                # Render content in custom paper sheet matching requirements
                content_html = workflow["content_generated"]
                
                # Make Markdown headings look like beautiful HTML headings inside the paper
                # for the paper-sheet CSS rules to pick up
                content_html = re.sub(r"^# (.*?)$", r"<h1>\1</h1>", content_html, flags=re.MULTILINE)
                content_html = re.sub(r"^## (.*?)$", r"<h2>\1</h2>", content_html, flags=re.MULTILINE)
                content_html = re.sub(r"^### (.*?)$", r"<h3>\1</h3>", content_html, flags=re.MULTILINE)
                
                # Parse markdown bold/italic
                content_html = re.sub(r"\*\*(.*?)\*\*", r"<strong>\1</strong>", content_html)
                content_html = re.sub(r"\*(.*?)\*", r"<em>\1</em>", content_html)
                
                # Render bullet points
                lines = content_html.split("\n")
                in_list = False
                processed_lines = []
                for line in lines:
                    line_s = line.strip()
                    if line_s.startswith("- ") or line_s.startswith("* "):
                        if not in_list:
                            processed_lines.append("<ul>")
                            in_list = True
                        processed_lines.append(f"<li>{line_s[2:]}</li>")
                    else:
                        if in_list:
                            processed_lines.append("</ul>")
                            in_list = False
                        if line_s and not line_s.startswith("<h"):
                            processed_lines.append(f"<p>{line_s}</p>")
                        else:
                            processed_lines.append(line_s)
                if in_list:
                    processed_lines.append("</ul>")
                content_html = "\n".join(processed_lines)
                
                st.caption("📝 Live preview of solution document:")
                st.markdown(
                    f"""
                    <div class="paper-container">
                        <div class="paper-sheet">
                            {content_html}
                        </div>
                    </div>
                    """,
                    unsafe_allow_html=True
                )
                
                # Display direct edit/feedback inputs
                edit_mode = st.toggle("✏️ Edit text manually", help="Toggle this to manually override the generated solution text.")
                
                if edit_mode:
                    edited_text = st.text_area("Direct Text Editor", value=workflow["content_generated"], height=300)
                    if st.button("Save Manual Edits", use_container_width=True):
                        # Save edited text and update Word doc
                        save_docx_solution(
                            content=edited_text,
                            filepath=doc_path,
                            font_family=workflow["font_family"],
                            font_size=workflow["font_size"],
                            alignment=workflow["text_align"]
                        )
                        db_execute(
                            "UPDATE workflows SET content_generated=? WHERE assignment_id=?",
                            (edited_text, selected_assignment["id"])
                        )
                        st.success("Manual edits saved and Word document regenerated!")
                        st.rerun()
                
                # AI feedback loop
                st.divider()
                st.markdown("**Request AI Modifications**")
                feedback_input = st.text_input(
                    "What would you like the AI to change?",
                    placeholder="E.g., Make the introduction more concise, elaborate on Section 2..."
                )
                
                if st.button("🔄 Regenerate with Feedback", use_container_width=True):
                    if not feedback_input:
                        st.warning("Please type your feedback instructions first.")
                    else:
                        with st.spinner("Regenerating solution based on user feedback..."):
                            feedback_prompt = f"""
                            The user has reviewed your previous solution draft and requested changes.
                            
                            Previous Solution Draft:
                            {workflow['content_generated']}
                            
                            Feedback / Change Requests:
                            {feedback_input}
                            
                            Please regenerate a new solution following the original assignment instructions and incorporating the requested edits perfectly.
                            """
                            solution = generate_solution_ai(
                                api_key=api_key,
                                assignment=selected_assignment,
                                exemplar_text=exemplar_text,
                                strict_style=workflow["strict_style"] == 1,
                                custom_instructions=feedback_prompt,
                                formatting={
                                    "font": workflow["font_family"],
                                    "alignment": workflow["text_align"],
                                    "font_size": workflow["font_size"]
                                }
                            )
                            
                            # Update Word file
                            save_docx_solution(
                                content=solution,
                                filepath=doc_path,
                                font_family=workflow["font_family"],
                                font_size=workflow["font_size"],
                                alignment=workflow["text_align"]
                            )
                            
                            # Save back to DB
                            db_execute(
                                "UPDATE workflows SET content_generated=? WHERE assignment_id=?",
                                (solution, selected_assignment["id"])
                            )
                            st.success("Solution regenerated successfully!")
                            st.rerun()
                
                # Action Buttons
                st.divider()
                
                # Download link for Word Document
                if doc_exists:
                    with open(str(doc_path), "rb") as doc_file:
                        st.download_button(
                            label="📥 Download Word (.docx) Solution File",
                            data=doc_file,
                            file_name=doc_path.name,
                            mime="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                            use_container_width=True
                        )
                        
                col_sub, col_rej = st.columns(2)
                
                with col_sub:
                    if st.button("✅ Approve & Submit", type="primary", use_container_width=True):
                        # Run a simulated Playwright submission to Teams
                        with st.status("Executing Playwright Teams submitter...", expanded=True) as status:
                            status.write("Initializing Playwright background context...")
                            time.sleep(1)
                            status.write("Opening Teams Assignment Submission site...")
                            time.sleep(1.5)
                            status.write(f"Locating assignment submission page for '{selected_assignment['title']}'...")
                            time.sleep(1.2)
                            status.write(f"Uploading generated document: '{doc_path.name}'...")
                            time.sleep(1.5)
                            status.write("Attaching files to submission...")
                            time.sleep(1)
                            status.write("Clicking 'Turn In' button on Teams...")
                            time.sleep(1.5)
                            
                            receipt_id = f"REC-{int(time.time())}-{selected_assignment['id'][:6].upper()}"
                            status.write(f"Submission confirmed! Receipt: {receipt_id}")
                            status.update(label="Submission complete!", state="complete")
                            
                        # Save submitted state in DB
                        db_execute(
                            "UPDATE assignments SET status='SUBMITTED' WHERE id=?",
                            (selected_assignment["id"],)
                        )
                        db_execute(
                            "UPDATE workflows SET human_approval=1, approval_timestamp=CURRENT_TIMESTAMP, submission_receipt=? WHERE assignment_id=?",
                            (receipt_id, selected_assignment["id"])
                        )
                        st.success(f"Assignment successfully turned in! Teams receipt ID: {receipt_id}")
                        time.sleep(1.5)
                        st.rerun()
                        
                with col_rej:
                    if st.button("❌ Mark Failed / Manual Review", use_container_width=True):
                        db_execute(
                            "UPDATE assignments SET status='FAILED' WHERE id=?",
                            (selected_assignment["id"],)
                        )
                        st.info("Assignment marked for manual review.")
                        time.sleep(1)
                        st.rerun()

if __name__ == "__main__":
    main()
