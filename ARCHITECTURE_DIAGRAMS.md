# System Architecture Visualization

## End-to-End Data Flow

```
┏━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━┓
┃                         PHASE 1: FETCHING (✓ DONE)                    ┃
┗━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━┛

    Teams Website
        ↓
    Playwright Browser Automation
        ↓
    ┌─────────────────────┐
    │ Fetch All           │
    │ Assignments         │
    └─────────────────────┘
        ↓
    ┌─────────────────────┐
    │ Download Files      │
    │ & Instructions      │
    └─────────────────────┘
        ↓
    ┌─────────────────────┐
    │ Extract to JSON     │
    └─────────────────────┘
        ↓
    assignments.json + downloads/ folder
    

┏━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━┓
┃                    PHASE 2: AI BRAIN (NEW DESIGN)                     ┃
┗━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━┛

    assignments.json
            │
            ↓ LOOP: FOR EACH ASSIGNMENT
            │
    ╔═══════════════════════════════════════════════════════════════╗
    ║                                                               ║
    ║  ┌──────────────────────────────────────────────────────┐   ║
    ║  │  AGENT 1: UNDERSTANDING (Claude API)                │   ║
    ║  ├──────────────────────────────────────────────────────┤   ║
    ║  │ • Read assignment JSON                              │   ║
    ║  │ • Parse instructions                                │   ║
    ║  │ • Identify type (essay/code/research/creative)      │   ║
    ║  │ • Detect user-required actions                      │   ║
    ║  │ • Flag potential issues                             │   ║
    ║  │ • Generate clarification questions                  │   ║
    ║  └──────────────────────────────────────────────────────┘   ║
    ║         ↓ Analysis Result                                    ║
    ║         │                                                    ║
    ║         ├─ Assignment Type                                  ║
    ║         ├─ Complexity Level                                 ║
    ║         ├─ Needed Resources                                 ║
    ║         └─ Clarification Questions                          ║
    ║             │                                               ║
    ║             └─ IF QUESTIONS EXIST:                          ║
    ║                ┌─────────────────────────────────────────┐  ║
    ║                │ ⚠️  USER INTERACTION NEEDED             │  ║
    ║                ├─────────────────────────────────────────┤  ║
    ║                │ Q: "What specific style guide?"         │  ║
    ║                │ Q: "Should I include code examples?"    │  ║
    ║                │ Q: "Do you have the video ready?"       │  ║
    ║                │ > [User Responds]                       │  ║
    ║                └─────────────────────────────────────────┘  ║
    ║                       ↓ User Feedback                       ║
    ║
    ║  ┌──────────────────────────────────────────────────────┐   ║
    ║  │  STYLE MEMORY / EXEMPLAR LIBRARY                    │   ║
    ║  ├──────────────────────────────────────────────────────┤   ║
    ║  │ • Store user sample documents                        │   ║
    ║  │ • Extract formatting + structure cues                │   ║
    ║  │ • Provide style profile to Agent 2A/2B               │   ║
    ║  └──────────────────────────────────────────────────────┘   ║
    ║         ↓ Style Profile                                    ║
    ║
    ║  ┌──────────────────────────────────────────────────────┐   ║
    ║  │  AGENT 2A: CONTENT GENERATION (Claude API)          │   ║
    ║  ├──────────────────────────────────────────────────────┤   ║
    ║  │ • Incorporate analysis findings                      │   ║
    ║  │ • Include user responses                             │   ║
    ║  │ • Generate solution:                                 │   ║
    ║  │   - Write essays with citations                      │   ║
    ║  │   - Code with comments                               │   ║
    ║  │   - Research synthesis                               │   ║
    ║  │   - Design concepts                                  │   ║
    ║  │ • Self-review for accuracy                           │   ║
    ║  │ • Check against requirements                         │   ║
    ║  └──────────────────────────────────────────────────────┘   ║
    ║         ↓ Generated Content (Plain Text/Code)                ║
    ║         │                                                    ║
    ║  ┌──────────────────────────────────────────────────────┐   ║
    ║  │  AGENT 2B: FORMATTING (python-docx/reportlab)       │   ║
    ║  ├──────────────────────────────────────────────────────┤   ║
    ║  │ • Convert to professional document                   │   ║
    ║  │ • Apply templates                                    │   ║
    ║  │ • Add citations & references                         │   ║
    ║  │ • Format with styles                                 │   ║
    ║  │ • Create PDF/Word document                           │   ║
    ║  │ • Organize attachments                               │   ║
    ║  │ • Create submission package                          │   ║
    ║  └──────────────────────────────────────────────────────┘   ║
    ║         ↓ Formatted Document (.docx/.pdf)                   ║
    ║         │                                                    ║
    ║  ╔══════════════════════════════════════════════════════╗   ║
    ║  ║ 👤  HUMAN APPROVAL GATE                              ║   ║
    ║  ╠══════════════════════════════════════════════════════╣   ║
    ║  ║                                                      ║   ║
    ║  ║  Preview Document:                                 ║   ║
    ║  ║  ┌────────────────────────────────────────────────┐ ║   ║
    ║  ║  │ Title: AI Ethics Essay                        │ ║   ║
    ║  ║  │ Course: PHIL-101                              │ ║   ║
    ║  ║  │                                               │ ║   ║
    ║  ║  │ [Document preview here]                       │ ║   ║
    ║  ║  │ ...                                           │ ║   ║
    ║  ║  └────────────────────────────────────────────────┘ ║   ║
    ║  ║                                                      ║   ║
    ║  ║  What do you want to do?                           ║   ║
    ║  ║  [APPROVE]  [REQUEST CHANGES]  [REJECT]           ║   ║
    ║  ║                                                      ║   ║
    ║  ║  IF CHANGES REQUESTED:                             ║   ║
    ║  ║  ┌────────────────────────────────────────────────┐ ║   ║
    ║  ║  │ What should I change? (free-form input)       │ ║   ║
    ║  ║  │ > Make the essay more concise                 │ ║   ║
    ║  ║  └────────────────────────────────────────────────┘ ║   ║
    ║  ║  → Regenerate with feedback                        ║   ║
    ║  ║  → Show updated preview                            ║   ║
    ║  ║  → Ask approval again                              ║   ║
    ║  ║                                                      ║   ║
    ║  ╚══════════════════════════════════════════════════════╝   ║
    ║         ↓ APPROVED                                          ║
    ║         │                                                   ║
    ║  ┌──────────────────────────────────────────────────────┐  ║
    ║  │  AGENT 3: EXECUTOR (Playwright)                     │  ║
    ║  ├──────────────────────────────────────────────────────┤  ║
    ║  │ • Open Teams assignment submission page             │  ║
    ║  │ • Attach formatted document                         │  ║
    ║  │ • Attach supporting files (if any)                  │  ║
    ║  │ • Add submission comment                            │  ║
    ║  │ • Click "Turn In" button                            │  ║
    ║  │ • Wait for confirmation                             │  ║
    ║  │ • Capture receipt/confirmation                      │  ║
    ║  └──────────────────────────────────────────────────────┘  ║
    ║         ↓ ✅ SUBMITTED                                      ║
    ║         │                                                   ║
    ║  Update Database:                                          ║
    ║  • assignment.status = "SUBMITTED"                         ║
    ║  • workflow.submitted_at = timestamp                       ║
    ║  • workflow.receipt = confirmation_text                    ║
    ║                                                             ║
    ╚═══════════════════════════════════════════════════════════════╝
            ↓
        NEXT ASSIGNMENT


┏━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━┓
┃                           FINAL OUTPUT                                 ┃
┗━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━┛

    assignments.db
    ├─ assignments table
    │  └─ [title, course, status, ...]  (UPDATED: status = SUBMITTED)
    │
    submissions/ folder
    ├─ assignment_1_solution.docx
    ├─ assignment_2_solution.docx
    └─ assignment_3_solution.docx
    │
    workflows/ folder
    ├─ assignment_1_workflow.json
    │  └─ {analysis, content, formatted_path, approval_time, receipt}
    ├─ assignment_2_workflow.json
    └─ assignment_3_workflow.json
    │
    📊 SUMMARY REPORT
    ├─ Total Processed: 3
    ├─ Successfully Submitted: 3
    ├─ Failed: 0
    ├─ Total Time: 15 minutes
    └─ Approval Time: 5 minutes
```

---

## Component Interaction Diagram

```
                            CLAUDE API
                         (Anthropic)
                              │
                 ┌────────────┼────────────┐
                 ↓            ↓            ↓
            ┌─────────┐  ┌──────────┐  ┌──────────┐
            │ Agent 1 │  │ Agent 2A │  │ Feedback │
            │Analyzer │  │Generator │  │Refiner   │
            └─────────┘  └──────────┘  └──────────┘
                 ↓            ↓            ↓
                 └────────────┼────────────┘
                              ↓
                      ┌───────────────────┐
                      │  Claude Response  │
                      │  (structured)     │
                      └───────────────────┘
                              ↓
                    ┌──────────────────────┐
                    │ FORMATTER            │
                    │ (python-docx)        │
                    │ (reportlab)          │
                    └──────────────────────┘
                              ↓
                    ┌──────────────────────┐
                    │ Generated Document   │
                    │ (.docx/.pdf)         │
                    └──────────────────────┘
                              ↓
                    ┌──────────────────────┐
                    │ HUMAN REVIEWER       │
                    │ (GUI/CLI)            │
                    └──────────────────────┘
                        ↙        ↓        ↖
                   APPROVE  MODIFY  REJECT
                      ↓        ↓       ↓
                      ↓        └───┬───┘
                      ↓            ↓
                      ↓    (Regenerate with feedback)
                      ↓            ↓
                      └────────────┴─────────────┐
                                                 ↓
                                   ┌──────────────────────┐
                                   │ EXECUTOR             │
                                   │ (Playwright)         │
                                   │ (Teams Integration)  │
                                   └──────────────────────┘
                                                 ↓
                                   ┌──────────────────────┐
                                   │ Submission Complete  │
                                   │ ✅ SUBMITTED        │
                                   └──────────────────────┘
```

---

## Technology Stack Layers

```
┌──────────────────────────────────────────────────────────────┐
│                    PRESENTATION LAYER                         │
│  ┌────────────────────────────────────────────────────────┐   │
│  │  CLI/GUI for:                                          │   │
│  │  • View assignment                                     │   │
│  │  • Approve/modify document                             │   │
│  │  • Answer clarification questions                      │   │
│  │  • Track submission status                             │   │
│  └────────────────────────────────────────────────────────┘   │
└──────────────────────────────────────────────────────────────┘
                              ↓
┌──────────────────────────────────────────────────────────────┐
│                    APPLICATION LAYER                          │
│  ┌─────────────────┬──────────────────┬──────────────────┐   │
│  │ AI Orchestrator │ Document Mgr     │ Submission Mgr   │   │
│  │ (Supervisor)    │ (python-docx)    │ (Playwright)     │   │
│  │                 │ (reportlab)      │                  │   │
│  └─────────────────┴──────────────────┴──────────────────┘   │
└──────────────────────────────────────────────────────────────┘
                              ↓
┌──────────────────────────────────────────────────────────────┐
│                    INTELLIGENCE LAYER                         │
│  ┌──────────────────────────────────────────────────────┐   │
│  │           CLAUDE API (Anthropic)                      │   │
│  │  • Tool use / Function calling                        │   │
│  │  • Long context window                                │   │
│  │  • Multi-turn conversations                           │   │
│  │  • Structured JSON output                             │   │
│  └──────────────────────────────────────────────────────┘   │
└──────────────────────────────────────────────────────────────┘
                              ↓
┌──────────────────────────────────────────────────────────────┐
│                    DATA LAYER                                 │
│  ┌──────────────────┬────────────────┬────────────────────┐  │
│  │ SQLite Database  │ File System    │ External APIs      │  │
│  │ (State tracking) │ (Downloads)    │ (Claude, Teams)    │  │
│  │ • workflows      │ (Submissions)  │                    │  │
│  │ • assignments    │ (Temp files)   │                    │  │
│  │ • clarifications │                │                    │  │
│  └──────────────────┴────────────────┴────────────────────┘  │
└──────────────────────────────────────────────────────────────┘
```

---

## State Machine

```
                    ┌─────────────────────┐
                    │    START NEW        │
                    │   ASSIGNMENT        │
                    └──────────┬──────────┘
                               ↓
                    ┌─────────────────────┐
                    │   ANALYZING         │ ← Reading assignment
                    │   (Agent 1)         │  
                    └──────────┬──────────┘
                               ↓
                    ┌─────────────────────┐
                    │  NEEDS USER INPUT?  │
                    └──┬──────────────┬───┘
                      YES            NO
                       ↓              ↓
                  ┌─────────┐   ┌──────────────┐
                  │  ASKING │   │ GENERATING   │
                  │ QUESTIONS   │ CONTENT      │
                  │         │   │ (Agent 2A)   │
                  └────┬────┘   └──────┬───────┘
                       ↓               ↓
                  ┌─────────────┐ ┌──────────────┐
                  │ WAITING FOR │ │ FORMATTING   │
                  │ USER ANSWER │ │ (Agent 2B)   │
                  └────┬────────┘ └──────┬───────┘
                       ↓                 ↓
                       └────────┬────────┘
                                ↓
                    ┌─────────────────────┐
                    │   AWAITING APPROVAL │ ← Human review
                    │   (Human in Loop)   │
                    └────┬────────────┬───┘
                    APPROVE/  MODIFY/
                    READY     REFINE
                      ↓         ↓
            ┌─────────┴─────────┘
            │
            ├─→ APPROVED: Continue to submission
            │
            ├─→ MODIFY: Go back to generating with feedback
            │
            └─→ REJECT: Mark as manual_review_needed


               (After APPROVED)
                        ↓
            ┌─────────────────────┐
            │   SUBMITTING        │ ← Agent 3 via Playwright
            │   (Agent 3)         │
            └──────────┬──────────┘
                       ↓
            ┌─────────────────────┐
            │   SUBMITTED ✅      │ ← Final state
            └─────────────────────┘
```

