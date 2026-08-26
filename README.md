# SolutionPilot

**Evidence-Grounded AI for B2B Solution Engineering**

SolutionPilot is an evidence-grounded AI workspace for B2B pre-sales and solution engineering. It transforms customer conversations into structured requirements, validates those requirements against company documentation, and generates traceable solution proposals with human review built into the workflow.

Rather than treating LLM output as ground truth, SolutionPilot separates what the customer asked for, what company evidence can actually support, and what the final solution is allowed to claim.

FastAPI · React · TypeScript · SQLite · DeepSeek API · ReportLab

## The Problem

B2B solution conversations are unstructured. Requirements change across meetings. Teams still need to propose an architecture quickly — and it is easy to treat “related” company material as proof, or to describe an unverified capability as if it were already supported. SolutionPilot keeps customer discovery, company-evidence validation, and the written solution as separate layers, with a human in the loop before anything is treated as confirmed or approved.

## What SolutionPilot Does

End-to-end workflow:

Customer Meeting → AI Requirement Extraction → Human Review → Requirement Readiness → Company Evidence Matching → Grounded Solution Draft → Human Approval → Solution PDF → AI Assistant

1. Paste a meeting transcript and extract structured requirement candidates.
2. Review candidates (confirm, edit, reject, mark uncertain, reconcile with existing rows).
3. Track whether P0 discovery categories are complete (requirement readiness).
4. Upload company PDFs and match **capability-verifiable** requirements against extracted document text.
5. Generate a grounded solution draft from confirmed requirements and persisted match evidence.
6. Review and approve components; export a solution brief PDF.
7. Ask a customer-scoped assistant about status, coverage, and next internal vs customer steps.

## Key Product Principles

- **Evidence-grounded generation.** Capability claims in the draft should follow stored company-document evidence, not general model knowledge. The system does **not** claim deterministic hallucination prevention; the LLM can still misread adjacent wording.
- **Human-in-the-loop.** Extraction produces review candidates. Requirements are not auto-committed. Solution components can be accepted, edited, or deleted before approval.
- **Customer requirement ≠ company capability.** A confirmed customer need is not the same as “we can do this.” Discovery readiness and solution/capability readiness are separate.
- **Explicit capability states** for matched technical, deployment, and data/privacy requirements:
  - **Supported** — company text directly evidences the customer constraint(s)
  - **Partially supported** — some constraints are evidenced, others are not
  - **Unverified** — not enough direct evidence (absence of evidence is **not** a gap)
  - **Gap** — documents explicitly contradict the requirement
- **Traceability.** Confirmed requirements can be traced through objective framing and/or capability components, including links to company excerpts where the match recorded them.

## Core Features

- Meeting intelligence (transcript in, structured candidates out)
- Structured requirement extraction (P0 categories)
- Human review and reconciliation (new / update / duplicate / resolve)
- Requirement readiness vs solution readiness
- Company PDF ingestion, text extraction, and lexical chunk retrieval
- Capability / evidence matching with an LLM judge plus server-side status coercion
- Grounded solution generation
- Requirement response traces (context via objective; capability via components)
- Human solution review and approval (approval does not upgrade match status)
- PDF solution brief (including partial / validation-required items)
- Context-aware AI assistant (scoped to the current customer)
- Chinese and English UI

## Product Workflow

```mermaid
flowchart LR
  A[Meeting transcript] --> B[AI extraction]
  B --> C[Human review]
  C --> D[Requirement readiness]
  D --> E[Company PDF evidence]
  E --> F[Capability matching]
  F --> G[Grounded draft]
  G --> H[Human approval]
  H --> I[Solution PDF]
  D --> J[AI assistant]
  F --> J
  H --> J
```

## Architecture

Actual stack (local prototype):

| Layer | Technology |
|---|---|
| Frontend | React, TypeScript, Vite |
| Backend | FastAPI, Python |
| Persistence | SQLite (`solutionpilot.db` in the process working directory) |
| Company documents | PDF upload, `pypdf` text extraction, chunk storage, token-overlap retrieval (not a vector database) |
| LLM | DeepSeek API (`deepseek-chat` via the OpenAI-compatible client) |
| PDF export | ReportLab, generated on request (not stored as files) |

This project does **not** include a vector database, embeddings pipeline, production RAG platform, multi-tenancy, or application authentication.

```mermaid
flowchart TB
  subgraph browser [Browser]
    UI[React SPA]
  end
  subgraph local [Local machine]
    UI -->|relative API paths / Vite proxy| API[FastAPI]
    API --> DB[(SQLite)]
    API --> FILES[data/uploads PDFs]
    API --> DS[DeepSeek API]
    API --> PDF[ReportLab stream]
  end
```

Dev frontend (`npm run dev`) listens on **127.0.0.1:5175** and proxies `/customers`, `/dashboard`, `/requirements`, and `/documents` to **127.0.0.1:8000**.

## Grounding Model

Three layers stay distinct:

1. **Confirmed customer requirement** — what the customer asked for, after human review.
2. **Company capability validation** — whether uploaded documents directly evidence that requirement (supported / partial / unverified / gap).
3. **Solution response** — whether the generated/approved brief actually addresses the requirement (traces: objective vs component) and how strongly it is grounded (`grounded`, `partially_grounded`, `validation_required`, `capability_gap`).

**Unverified** means “not shown in the supplied company text,” not “the product cannot do this.” Treating unverified items as certified support is a process error; treating them as automatic gaps is also wrong.

Context categories (business problem, goal, current environment) inform framing; they are not capability-matched the same way as technical, deployment, and data/privacy requirements.

## Product Walkthrough

### Workspace Dashboard

The workspace lists customer discovery projects and high-level discovery vs solution-design status.

![Workspace dashboard](docs/screenshots/dashboard.png)

### AI Requirement Extraction & Human Review

Extracted meeting content is organized into P0 categories. Humans confirm, edit, or reject candidates before they count as customer requirements.

![Requirement extraction and human review](docs/screenshots/meeting-intelligence.png)

### Evidence-Based Capability Matching

Confirmed technical, deployment, and data/privacy requirements are checked against uploaded company PDFs. Business context is not treated as company capability evidence.

![Capability matching](docs/screenshots/capability-matching.png)

### Grounded Solution & Human Approval

Solution components show grounding status, covered requirements, and unresolved notes. Reviewers accept or edit items before approval; approval does not upgrade a partial or unverified match to full support.

![Grounded solution and human approval](docs/screenshots/grounded-solution.png)

## Quick Start

Requires Python 3 (developed against 3.13) and Node.js for the frontend.

```bash
python3 -m venv .venv
source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env
```

Edit `.env` and set `DEEPSEEK_API_KEY` (never commit `.env`).

Backend (from the repository root; SQLite file is created relative to the working directory):

```bash
uvicorn main:app --reload --host 127.0.0.1 --port 8000
```

Frontend:

```bash
cd frontend
npm install
npm run dev
```

Open `http://127.0.0.1:5175`. Keep the API on port **8000** so the Vite proxy works.

## Demo Data

Scenarios used during development are **synthetic / fictional**. Do **not** publish your local `solutionpilot.db`. Do **not** commit files under `data/uploads/` except the empty `.gitkeep`. Only upload company PDFs you are willing to send to the LLM provider (see below).

## Privacy / External LLM Notice

When you run extraction, capability matching, solution generation, or the assistant, the backend may send relevant **meeting transcript text**, **requirement fields**, **company-document excerpts**, and **solution/assistant context** to the configured **DeepSeek API**. Keys stay on the server (`.env`); they are not bundled into the frontend.

## Known Limitations

- Portfolio / prototype, not a production product
- No login, roles, or multi-tenant isolation (company documents are workspace-global)
- SQLite and local disk; not a hosted SaaS architecture
- The LLM judge can occasionally treat semantically adjacent predicates as directly evidenced
- Capability match status is **not** official product certification
- Automated tests are limited (`test_solution_brief.py` and related checks)
- Unrestricted public internet exposure is unsafe without an access gate in front of the app

## Project Status

**V1 functional prototype.** Suitable for local demo and portfolio review. Not production-ready.
