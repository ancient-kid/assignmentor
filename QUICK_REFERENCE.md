# 🚀 Quick Reference: AI Stack & Recommendations

## Best Choice for Your Use Case: **Claude API**

### Why Claude? 📋
```
✅ Free tier: $5/month credits (covers ~500 assignments)
✅ Tool use: Can use functions/APIs (agentic capabilities)
✅ Context: 200K tokens (read entire assignment + files)
✅ Reasoning: Better understanding of complex requirements
✅ JSON: Native JSON parsing and generation
✅ Cost: $0.003 per 1K input tokens (after free tier)
✅ Reliability: Enterprise-grade API
✅ Speed: 2-5 seconds per request
```

### Setup (5 minutes)
```python
# 1. Get API key: https://console.anthropic.com
# 2. Install SDK
pip install anthropic

# 3. Use it
from anthropic import Anthropic
client = Anthropic()

response = client.messages.create(
    model="claude-3-5-sonnet-20241022",
    max_tokens=2000,
    messages=[
        {"role": "user", "content": "Analyze this assignment..."}
    ]
)
```

---

## Alternative Options (Ranked by Suitability)

| Option | Free? | Agentic? | Speed | Reasoning | Best For |
|--------|-------|----------|-------|-----------|----------|
| **Claude** | ✅ ($5/mo) | ✅✅✅ | Fast | Excellent | **PRIMARY CHOICE** |
| Groq | ✅ | ⚠️ | Very Fast | Medium | Speed-focused |
| Ollama (Local) | ✅ | ⚠️ | Slow | Medium | Privacy-focused |
| Gemini | ✅ (limited) | ✅ | Medium | Good | Backup option |
| GPT-4 | ❌ | ✅✅ | Fast | Excellent | If budget allows |

---

## Multi-Agent Breakdown

### Simple Version (Start Here)
```
Assignment JSON
    ↓
Claude Single Agent
├─ Understands assignment
├─ Generates solution
├─ Formats document
└─ Asks clarifications
    ↓
Human Review & Approve
    ↓
Submit via Playwright
```

### Advanced Version (Later)
```
Assignment JSON
    ↓
[Agent 1: Analyzer] → Understand requirements
    ↓
[Ask User] → Clarifications (if needed)
    ↓
[Agent 2A: Content] → Generate solution
    ↓
[Agent 2B: Formatter] → Format professionally
    ↓
[Approval Gate] → Human review
    ↓
[Agent 3: Executor] → Submit to Teams
```

---

## Recommended Implementation Path

### Phase 1: Single AI Agent (Week 1) 🚀
```python
# Simple: One Claude call per assignment
def process_assignment(assignment_json):
    prompt = f"""
    Assignment: {assignment_json['title']}
    Instructions: {assignment_json['instructions']}
    
    Please:
    1. Explain what's needed
    2. Ask any clarifying questions
    3. Generate a solution
    4. Format as a Word document
    """
    
    response = client.messages.create(
        model="claude-3-5-sonnet-20241022",
        max_tokens=4000,
        messages=[{"role": "user", "content": prompt}]
    )
    
    return response.content[0].text
```

**Output**: 
- Analysis + Solution + Format instructions
- User approves/rejects
- Submit

---

### Phase 2: Multi-Agent (Week 2) 🤖
```python
# Separate concerns
def agent_analyzer(assignment):
    # Just analyze, don't generate
    pass

def agent_generator(analysis):
    # Just generate content
    pass

def agent_formatter(content):
    # Just format
    pass
```

---

## JSON Input → AI Processing → Output

```
INPUT (assignments.json)
{
  "title": "Write an essay on AI Ethics",
  "instructions": "500 words, cite 3 sources",
  "due_date": "2026-05-25",
  "downloaded_files": ["ethics_reading_list.pdf"]
}
    ↓
CLAUDE PROCESSES
[Reads instructions, files, context]
[Generates essay with citations]
[Formats in Word/PDF]
[Creates submission package]
    ↓
OUTPUT
- 500-word essay (formatted)
- Citations list
- Word document (.docx)
- Ready for Teams submission
```

---

## Cost Breakdown (Real Numbers)

### Per Assignment
- Input tokens: ~300-500 (reading assignment)
- Output tokens: ~1000-2000 (generating solution)
- Total cost: ~$0.04-0.08 per assignment

### For Full Semester (15 assignments)
- Best case: FREE (using $5/month free tier)
- Worst case: $1-2 (using paid API)
- Industry alternative: $15-30/month subscription

---

## Code Structure

```
assignmentor/
├── agent.py              # Existing fetcher ✓
├── assignments.json      # Existing output ✓
├── ai_brain/
│   ├── claude_client.py  # Claude API wrapper
│   ├── analyzer.py       # Agent 1: Analyze
│   ├── generator.py      # Agent 2A: Generate content
│   ├── formatter.py      # Agent 2B: Format docs
│   ├── executor.py       # Agent 3: Submit
│   └── supervisor.py     # Orchestrate agents
├── workflows/
│   ├── db_schemas.sql    # Workflow tracking
│   └── state_manager.py  # Track progress
├── templates/
│   ├── essay.docx        # Templates
│   ├── code.py           # For different types
│   └── research.docx
└── submissions/          # Output folder
```

---

## Critical Design Decisions

### ❓ Should use tool use (function calling)?

**Tool Use = Agentic Behavior**
```python
# WITH tool use: Agent can call functions
tools = [
    {
        "name": "save_document",
        "description": "Save generated content to file",
        "input_schema": {...}
    },
    {
        "name": "ask_user",
        "description": "Ask user a question",
        "input_schema": {...}
    }
]

# Claude decides WHEN to call these tools
# More intelligent, less manual orchestration
```

**Recommendation**: YES - Use tool use for maximum autonomy

---

### ❓ Single prompt or multi-turn conversation?

**Single Prompt (Simple)**
```python
# One call, get everything at once
response = client.messages.create(
    messages=[{
        "role": "user",
        "content": "Analyze and solve: [full assignment]"
    }]
)
```

**Multi-turn (Better)**
```python
# Conversation over multiple turns
messages = []

# Turn 1: Analyze
messages.append({"role": "user", "content": "Analyze this..."})
response1 = client.messages.create(messages=messages)
messages.append({"role": "assistant", "content": response1.content[0].text})

# Turn 2: Clarify
messages.append({"role": "user", "content": "I need you to..."})
response2 = client.messages.create(messages=messages)
# ... and so on
```

**Recommendation**: Multi-turn for clarifications and refinements

---

## Human-in-the-Loop Approval

```python
def approval_workflow():
    # Generate document
    doc = generate_assignment_solution(assignment)
    
    # Present to user
    print("\n📄 Generated Document Preview:")
    print(doc[:500] + "...")
    
    # Get feedback
    while True:
        action = input("\n(approve/modify/reject/show-full): ").lower()
        
        if action == "approve":
            return doc  # Proceed to submission
        elif action == "modify":
            changes = input("What changes needed? ")
            doc = refine_with_claude(doc, changes)
            print("✓ Updated. Review again? (y/n)")
        elif action == "reject":
            return None  # Mark for manual review
        elif action == "show-full":
            print(doc)
```

---

## Handling User-Required Actions

```python
# Detect user-required assignments
analyzer = AnalysisAgent(assignment)
analysis = analyzer.run()

if analysis.requires_user_input:
    print(f"⚠️  This assignment needs your action:")
    print(f"  • Type: {analysis.input_type}")
    print(f"  • Description: {analysis.description}")
    
    if analysis.input_type == "video":
        user_file = input("Enter path to your video: ")
        analysis.attach_file(user_file)
    elif analysis.input_type == "presentation":
        user_input = input("Do you want AI to create slides? (y/n)")
        if user_input == "y":
            slides = GeneratorAgent.create_presentation()
            analysis.attach_file(slides)
    
    # Continue with submission
```

---

## Testing Strategy

```python
# Test with sample assignments
test_assignments = [
    {
        "title": "Simple essay",
        "type": "essay",
        "complexity": "easy"
    },
    {
        "title": "Complex coding",
        "type": "code",
        "complexity": "hard"
    },
    {
        "title": "Video submission",
        "type": "interactive",
        "complexity": "requires_user_input"
    }
]

for assignment in test_assignments:
    result = test_assignment(assignment)
    assert result.status == "success"
    assert result.output is not None
```

---

## Summary: Choose This Stack

```
┌────────────────────────────────────┐
│  AI Engine: Claude API             │
│  • Free: $5/month free tier        │
│  • Model: claude-3-5-sonnet        │
│  • Tool Use: YES (for agentic)     │
└────────────────────────────────────┘
        ↓ USES
┌────────────────────────────────────┐
│  Document Generation               │
│  • Primary: python-docx (Word)     │
│  • Backup: reportlab (PDF)         │
│  • Templates: Custom .docx files   │
└────────────────────────────────────┘
        ↓ PLUS
┌────────────────────────────────────┐
│  Submission: Playwright            │
│  • Already using for fetch         │
│  • Reuse for submit too            │
└────────────────────────────────────┘
        ↓ WITH
┌────────────────────────────────────┐
│  State Tracking: SQLite            │
│  • Workflow states                 │
│  • Approval gates                  │
│  • Submission receipts             │
└────────────────────────────────────┘
```

### Total Setup Time: 2-3 hours
### Total Cost: FREE (using free tier)
### Time per Assignment: 30-60 seconds (AI) + 2 minutes (human review)

