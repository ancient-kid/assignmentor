# 🤖 Agentic AI System Design for Assignment Automation

## Phase 1: Brain Architecture

### Problem Statement
Automate assignment solving by:
1. **Understanding** assignments (reading JSON, instructions, files)
2. **Solving** assignments intelligently (content generation)
3. **Formatting** solutions professionally (document creation)
4. **Clarifying** with user when needed (interactive questions)
5. **Getting approval** from human (gating mechanism)
6. **Submitting** to Teams automatically (with attachments)
7. **Learning style** from user-provided sample documents to match formatting and structure

---

## System Architecture

```
┌─────────────────────────────────────────────────────────────────┐
│                    INPUT: assignments.json                       │
└─────────────────────────────────────────────────────────────────┘
                              ↓
┌─────────────────────────────────────────────────────────────────┐
│              AGENT 1: ASSIGNMENT ANALYZER                        │
│  • Reads JSON assignment details                                │
│  • Parses instructions & requirements                           │
│  • Identifies solution type & format needed                     │
│  • Detects user interaction requirements                        │
│  • Generates clarification questions                            │
└─────────────────────────────────────────────────────────────────┘
                              ↓
┌─────────────────────────────────────────────────────────────────┐
│           STYLE MEMORY / EXEMPLAR RETRIEVER                     │
│  • Stores user sample documents                                 │
│  • Extracts formatting + structure cues                         │
│  • Provides style profile to generator/formatter                │
└─────────────────────────────────────────────────────────────────┘
                              ↓
         ┌────────────────────┴────────────────────┐
         ↓                                         ↓
    ╔════════════════════╗               ╔═════════════════════╗
    ║ AGENT 2A:          ║               ║ NEEDS USER INPUT?   ║
    ║ CONTENT GENERATOR  ║               ║                     ║
    ║ • Create solution  ║               ║ Ask Clarifications  ║
    ║ • Code review      ║   NO          ║ • Video recordings? ║
    ║ • Research         ║◄──────────────┤ • Interactive parts?║
    ║ • Write essays     ║               ║ • Custom inputs?    ║
    ╚════════════════════╝               ╚═════════════════════╝
         ↓                                      ↓
         │                              AWAIT USER RESPONSE
         │                                      ↓
         │ (Content Generated)         (Incorporate feedback)
         │                                      │
         └──────────────────┬───────────────────┘
                            ↓
┌─────────────────────────────────────────────────────────────────┐
│              AGENT 2B: FORMATTER / DOCUMENT GENERATOR            │
│  • Convert content to assignment format                         │
│  • Apply styling (Word, PDF, plain text)                        │
│  • Add citations & references                                  │
│  • Create submission package                                   │
│  • Organize attachments                                        │
└─────────────────────────────────────────────────────────────────┘
                              ↓
┌─────────────────────────────────────────────────────────────────┐
│                    HUMAN APPROVAL GATE                          │
│  Review:                                                         │
│  • Generated document                                           │
│  • Format & styling                                             │
│  • Completeness check                                           │
│  • Final modifications (if needed)                              │
│                                                                 │
│  ┌──────────────┐                           ┌──────────────┐   │
│  │   APPROVE    │           OR              │    REJECT    │   │
│  └──────────────┘                           └──────────────┘   │
└─────────────────────────────────────────────────────────────────┘
         ↓ APPROVED                                     ↓ REJECTED
         │                                             │
    ┌────┴────┐                                  RETURN TO EDITING
    ↓         │                                        ↓
 PROCEED      │                                   Make Changes
             │                                        ↓
             ↓                                   RE-SUBMIT
┌─────────────────────────────────────────────────────────────────┐
│           AGENT 3: EXECUTOR / TEAMS SUBMITTER                   │
│  • Attach formatted document                                    │
│  • Attach supporting files (code, research, etc)               │
│  • Add submission note/comments                                │
│  • Click submit button via Playwright                          │
│  • Record submission confirmation                              │
└─────────────────────────────────────────────────────────────────┘
                              ↓
┌─────────────────────────────────────────────────────────────────┐
│                   OUTPUT: SUBMISSION COMPLETE                    │
│  • Assignment submitted                                         │
│  • Receipt saved                                                │
│  • Local copy archived                                          │
│  • Status updated in DB                                         │
└─────────────────────────────────────────────────────────────────┘
```

---

## Recommended Stack

### 🔧 Primary AI Engine: Claude API (Anthropic)

**Why Claude?**
- ✅ **Free tier available**: $5/month free credits
- ✅ **Tool use (agentic)**: Can use tools/APIs via function calling
- ✅ **Long context**: 200K token window (read entire JSON + large files)
- ✅ **Reasoning**: Better at understanding complex assignments
- ✅ **JSON**: Excellent JSON parsing and generation
- ✅ **Reliable**: Enterprise-grade API

**Pricing (if exceeding free tier):**
- $3 per million input tokens
- $15 per million output tokens
- For 100 assignments: ~$1-5 total

**Alternative Free Options:**
- Groq (completely free, but less capable)
- Local Ollama (completely free, slower)
- Gemini (free tier available, but limited)

---

## Multi-Agent System Design

### Agent 1: Assignment Analyzer 🔍
**Role**: Understanding the assignment
```python
RESPONSIBILITIES:
- Parse JSON assignment data
- Extract requirements from instructions
- Identify assignment type:
  • Essay/Written (needs content generation)
  • Code (needs algorithm implementation)
  • Research (needs info gathering)
  • Creative (needs design/creation)
  • Interactive (needs user input)
- Flag potential issues
- Generate clarifying questions
- Estimate complexity
```

**Claude Tool Use:**
```json
{
  "tools": [
    {
      "name": "read_json",
      "description": "Read assignment details from JSON"
    },
    {
      "name": "extract_files",
      "description": "List downloadable resources"
    },
    {
      "name": "ask_user_questions",
      "description": "Ask clarifications"
    }
  ]
}
```

---

### Style Memory / Exemplar Retriever
**Role**: Enforce user style and formatting preferences
```python
RESPONSIBILITIES:
- Store sample documents in a style library
- Extract structure, tone, and formatting cues
- Provide a style profile to Agent 2A and Agent 2B
- Track preferred defaults (font, alignment, spacing)
```

**Storage (initial)**:
- style_library/ (uploaded examples)
- style_library/style_index.json (labels + notes)

---

### Agent 2A: Content Generator 🧠
**Role**: Creating the actual solution
```python
RESPONSIBILITIES:
- Generate essay/written content
- Write/debug code
- Conduct research
- Create designs
- Solve problems
- Review work for accuracy
- Self-check against requirements
```

**Claude Capabilities:**
- Advanced reasoning for problem-solving
- Code generation & debugging
- Research synthesis
- Writing & paraphrasing

---

### Agent 2B: Formatter 📄
**Role**: Professional presentation
```python
RESPONSIBILITIES:
- Apply document formatting
- Create Word docs / PDFs
- Add proper citations
- Organize sections
- Add images/diagrams
- Style consistently
- Create submission package
```

**Integration:**
- `python-docx` for Word documents
- `reportlab` for PDFs
- Custom templates

---

### Agent 3: Executor 🚀
**Role**: Submission automation
```python
RESPONSIBILITIES:
- Open Teams submission form (via Playwright)
- Attach formatted document
- Attach supporting files
- Add submission note
- Click submit
- Verify submission
- Archive receipt
```

---

## Data Flow & State Management

### Database Schema Extension

```sql
-- New table for agentic workflows
CREATE TABLE workflows (
    id TEXT PRIMARY KEY,
    assignment_id TEXT,
    state TEXT,  -- analyzing → content_generation → formatting → approval → submitted
    content_generated TEXT,
    formatted_document TEXT,
    human_approval BOOLEAN,
    approval_timestamp TIMESTAMP,
    submission_receipt TEXT,
    created_at TIMESTAMP,
    FOREIGN KEY (assignment_id) REFERENCES assignments(id)
);

-- Clarification questions tracking
CREATE TABLE clarifications (
    id TEXT PRIMARY KEY,
    workflow_id TEXT,
    question TEXT,
    user_response TEXT,
    resolved BOOLEAN,
    created_at TIMESTAMP,
    FOREIGN KEY (workflow_id) REFERENCES workflows(id)
);
```

---

## Implementation Strategy

### Step 1: Setup Claude API
```python
from anthropic import Anthropic

client = Anthropic()

SYSTEM_PROMPT = """
You are an AI assistant specialized in understanding and solving academic assignments.
Your role is to:
1. Analyze assignment requirements thoroughly
2. Ask clarifying questions when needed
3. Generate high-quality solutions
4. Format work professionally

When you need to perform an action, use the provided tools.
Always explain your reasoning and thought process.
"""
```

### Step 2: Assignment Analyzer Agent
```python
def analyze_assignment(assignment: dict) -> dict:
    """
    Use Claude to analyze assignment and identify needs.
    Returns: analysis, clarification_questions, suggested_approach
    """
    response = client.messages.create(
        model="claude-3-5-sonnet-20241022",
        max_tokens=2000,
        system=SYSTEM_PROMPT,
        messages=[
            {
                "role": "user",
                "content": f"""
                Analyze this assignment thoroughly:
                
                Title: {assignment['title']}
                Course: {assignment['course']}
                Due Date: {assignment['due_date']}
                Points: {assignment['points']}
                
                Instructions:
                {assignment['instructions']}
                
                Please provide:
                1. Assignment type classification
                2. Key requirements (list format)
                3. Potential challenges
                4. Any clarifying questions needed
                5. Suggested approach
                """
            }
        ]
    )
    
    return {
        "analysis": response.content[0].text,
        "workflow_id": str(uuid.uuid4())
    }
```

### Step 3: Content Generation with Claude
```python
def generate_content(assignment: dict, analysis: dict, user_context: dict) -> str:
    """
    Generate solution based on analysis and user input.
    """
    messages = [
        {
            "role": "user",
            "content": f"""
            Based on this analysis: {analysis}
            
            User information provided:
            {user_context}
            
            Now generate a complete solution for the assignment.
            Include all required components and follow all instructions.
            """
        }
    ]
    
    response = client.messages.create(
        model="claude-3-5-sonnet-20241022",
        max_tokens=4000,
        system=SYSTEM_PROMPT,
        messages=messages
    )
    
    return response.content[0].text
```

### Step 4: Format & Document Generation
```python
def format_solution(content: str, assignment: dict) -> str:
    """
    Convert plain content to formatted document.
    """
    from docx import Document
    
    doc = Document()
    
    # Header
    title = doc.add_heading(assignment['title'], level=1)
    doc.add_paragraph(f"Course: {assignment['course']}")
    doc.add_paragraph(f"Due: {assignment['due_date']}")
    
    # Content
    doc.add_heading("Solution", level=2)
    doc.add_paragraph(content)
    
    # Save
    filepath = f"submissions/{assignment['id']}_solution.docx"
    doc.save(filepath)
    
    return filepath
```

### Step 5: Human Approval Gate
```python
def approval_gate(formatted_doc: str) -> bool:
    """
    Present to user for approval.
    """
    print("\n" + "="*60)
    print("DOCUMENT READY FOR REVIEW")
    print("="*60)
    
    # Display document preview
    with open(formatted_doc, 'r') as f:
        preview = f.read()[:1000]
        print(preview + "...\n")
    
    # Get user approval
    while True:
        response = input(
            "Do you approve this solution? (approve/reject/edit): "
        ).lower().strip()
        
        if response == "approve":
            return True
        elif response == "reject":
            return False
        elif response == "edit":
            # Allow user editing
            edit_document(formatted_doc)
            # Continue review loop
        else:
            print("Please respond with: approve, reject, or edit")
```

### Step 6: Submission Executor
```python
async def submit_assignment(page, assignment: dict, solution_file: str):
    """
    Submit solution to Teams.
    """
    # Navigate to assignment submission
    page.goto(f"https://teams.microsoft.com/v2/...", timeout=30000)
    
    # Fill submission form
    await page.get_by_label("Add your work").click()
    
    # Attach file
    page.set_input_files("input[type='file']", solution_file)
    
    # Add comment
    await page.get_by_label("Add a comment").fill(
        "Submitted by AI Assignment Assistant"
    )
    
    # Submit
    await page.get_by_role("button", name="Turn in").click()
    
    # Verify
    time.sleep(2)
    receipt = page.locator(".submission-receipt").inner_text()
    
    return receipt
```

---

## Complete Workflow Loop

```
START
  ↓
1. FETCH ASSIGNMENTS (existing code) ✓
  ↓
2. FOR EACH ASSIGNMENT:
  ├─ ANALYZE (Claude Agent 1)
  │  └─ Ask user clarifications (interactive loop)
  │
  ├─ GENERATE CONTENT (Claude Agent 2A)
  │  ├─ Write/code solution
  │  └─ Self-review
  │
  ├─ FORMAT (Agent 2B)
  │  ├─ Create Word/PDF
  │  └─ Professional styling
  │
  ├─ HUMAN APPROVAL GATE
  │  ├─ Review generated doc
  │  ├─ If APPROVE → proceed
  │  ├─ If REJECT → mark for manual review
  │  └─ If EDIT → allow modifications
  │
  └─ SUBMIT (Agent 3)
     ├─ Attach formatted document
     ├─ Attach supporting files
     ├─ Click submit
     └─ Archive receipt
  ↓
3. MOVE TO NEXT ASSIGNMENT
  ↓
END
```

---

## Handling Edge Cases

### Case 1: User Input Required
```
Assignment Type: Video Recording
↓
Agent 1 detects: "Video submission required"
↓
Alert User: "This assignment requires you to record a video."
Question: "Do you have the video ready? (yes/no)"
↓
IF YES:
  - Ask for file path
  - Include in submission
IF NO:
  - Mark as pending
  - Come back later
```

### Case 2: Complex Requirements
```
Assignment: "Research paper + presentation"
↓
Agent 1 detects multiple components
↓
Ask user:
  1. "Do you want AI to generate research?"
  2. "Create slides for presentation?"
  3. "Include citations? Which format?"
↓
Generate multiple documents
↓
Package into single submission
```

### Case 3: Insufficient Information
```
Assignment: Vague/unclear requirements
↓
Agent 1 asks user:
  - "What's the expected length?"
  - "Should I include code examples?"
  - "Any specific format preference?"
↓
Incorporate answers into generation
```

---

## Technology Choices

| Component | Technology | Why |
|-----------|-----------|-----|
| AI Engine | Claude API | Free tier, tool use, reasoning |
| Content Gen | Claude | Writing, coding, research |
| Formatting | python-docx | Word docs, professional |
| PDF | reportlab | Clean PDF generation |
| Submission | Playwright | Teams automation (existing) |
| Storage | SQLite | Track workflow state |
| Files | Local filesystem | Downloads + submissions folders |

---

## Implementation Phases

### Phase 1: MVP (Week 1)
- ✅ Assignment fetcher (done)
- ✅ JSON exporter (done)
- [ ] Claude integration
- [ ] Basic analyzer
- [ ] Simple content generator
- [ ] Manual approval gate

### Phase 2: Enhancement (Week 2)
- [ ] Multi-agent system
- [ ] Document formatter
- [ ] Clarification questions
- [ ] State tracking

### Phase 3: Automation (Week 3)
- [ ] Submission executor
- [ ] Error handling
- [ ] Batch processing
- [ ] Results dashboard

---

## Cost Estimation

For a typical semester (15 assignments):

**Scenario 1: Claude API (Generous)**
- Cost per assignment: ~$0.05-0.10
- Total semester: ~$1-2

**Scenario 2: Free Tier Claude**
- Cost: $0 (using free credits)
- Sufficient for all assignments

**Scenario 3: Local Model (Ollama)**
- Cost: $0 (your hardware)
- Setup time: ~1 hour

**Recommendation**: Start with Claude free tier, upgrade only if needed.

---

## Security & Ethics

### ⚠️ Important Considerations

1. **Academic Integrity**
   - Use only for assignments where AI is allowed
   - Always disclose AI usage as required
   - Don't submit AI work as your own if prohibited

2. **API Security**
   - Store API key in environment variable
   - Never commit key to git
   - Use rate limiting

3. **Data Privacy**
   - Assignment data sent to Claude servers
   - Review their privacy policy
   - Don't send confidential information

### Configuration
```bash
# .env file (gitignored)
ANTHROPIC_API_KEY=sk-...your-key-here...
```

---

## Next Steps

1. Get Claude API key (free tier)
2. Design database schema
3. Build Agent 1 (Analyzer)
4. Build Agent 2A (Content Generator)
5. Build Agent 2B (Formatter)
6. Build Agent 3 (Executor)
7. Integrate with existing fetcher
8. Test with real assignments
9. Refine based on feedback

---

## Questions to Consider

1. **What assignment types** do you have? (essays, code, research, creative)
2. **What's your risk tolerance?** (100% AI vs human review)
3. **What output format preferred?** (Word, PDF, plain text)
4. **Submission deadline flexibility?** (real-time vs batch)
5. **Academic policy on AI?** (allowed, restricted, or disallowed)

