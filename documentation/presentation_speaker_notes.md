# DPR IntegrityX — Presentation Speaker Notes

**Project:** DPR IntegrityX  
**Tagline:** Make Every Discrepancy Traceable.  
**Event:** NHAI DPR AI Hackathon  
**Team Members:** Tanu Gupta | Alok Tiwari  
**Deck File:** `DPR_IntegrityX_Final_Presentation.pptx` (12 slides, 16:9 widescreen)

---

### Slide 1 — Cinematic Cover
> "Good morning/afternoon, judges. We are **Tanu Gupta and Alok Tiwari**, presenting **DPR IntegrityX** — an evidence-linked highway DPR validation and audit system built for the NHAI DPR AI Hackathon to **Make Every Discrepancy Traceable.**"

### Slide 2 — The Problem
> "Critical engineering information in highway DPRs is scattered across narrative PDF chapters and Excel structure schedules. Reviewers must manually reconcile repeated parameters — structure IDs, chainages, dimensions, spans, and mixed or missing units — leading to missing records, conflicting values, ambiguous references, and difficult source-level traceability."

### Slide 3 — Why Manual Review Is Difficult
> "Manual review breaks down across five inspection steps: multiple document formats, fragmented technical references, repetitive visual cross-checking, overlooked discrepancies, and poor traceability back to raw evidence. Reviewers need a structured, evidence-linked workflow."

### Slide 4 — Our Solution
> "DPR IntegrityX moves teams from scattered DPR documents to traceable findings. It ingests PDF reports and Excel schedules, performs structured extraction and explicit unit normalization, matches structures conservatively, runs deterministic validation rules, and outputs evidence-linked findings with PDF and CSV audit exports — supporting human engineering review rather than autonomous engineering approval."

### Slide 5 — End-to-End Workflow
> "Our seven-stage pipeline follows an engineering alignment schematic: Upload, Extraction, Normalization, Structure Matching, Rule Validation, Findings Review, and Audit Reports — cleanly separated across ingestion, deterministic processing, and audit outputs."

### Slide 6 — Technical Architecture
> "The repository architecture connects a React + Vite frontend (`Dashboard`, `Documents`, `Validation`, `Findings`, `Reports`) over REST `/api/*` endpoints to a Python + FastAPI backend. Modular services handle extraction, normalization, matching, validation, and reporting, with five SQLite tables persisting documents, runs, findings, and review statuses for PDF and CSV exports."

### Slide 7 — Matching & Validation Methodology
> "In under 30 seconds: two source records are normalized without assuming missing units, matched primarily by normalized structure ID and secondarily by chainage plus supported attributes, and checked against configurable tolerances. Ambiguous matches are flagged rather than forcibly paired, and findings are classified into confirmed conflicts, missing records, ambiguous matches, uncertain extractions, and missing attributes."

### Slide 8 — Actual Product Demonstration
> "Here are the five implemented application views: Dashboard, Documents & Preview, Validation Results, Findings with Evidence Modal, and Reports & Export Interface. Since screenshots are not yet stored in `documentation/screenshots/`, these labeled placeholders mark the exact positions for inserting genuine screenshots captured from the live app."

### Slide 9 — Prototype Evaluation
> "On synthetic test fixtures clearly labeled **`SYNTHETIC — NOT OFFICIAL NHAI DATA`**, the prototype extracted 6 PDF records and 7 Excel records, matched 4 structures, and generated 11 findings: 7 confirmed conflicts, 2 missing records, 1 ambiguous match, and 1 additional uncertain finding. All 18 backend tests and the frontend production build pass. These counts verify deterministic rule behavior rather than real-world accuracy or performance benchmarks."

### Slide 10 — Evidence Traceability & Audit Reporting
> "Tracing one discrepancy — `FND-0004` on `MNB-02` — shows exact provenance: `synthetic_dpr_report.pdf` Page 1 (`45.0 m`) vs `synthetic_bridge_schedule.xlsx` `Structures Schedule` Row 4, Cell `D4` (`60.0 m`). Every finding includes an explanation, suggested verification action, SQLite-persisted review status, and exports cleanly to the branded multi-page PDF audit report shown on the right and UTF-8 BOM CSV."

### Slide 11 — Impact, Limitations & Roadmap
> "We distinguish clearly between what DPR IntegrityX offers today, its honest limitations, and our roadmap: evaluation on authorized real DPR datasets, expanded document-format coverage, OCR integration for scanned PDFs, extended rule libraries, and engineer-in-the-loop pilot workflows."

### Slide 12 — Closing
> "Thank you for your time. DPR IntegrityX — built by **Tanu Gupta and Alok Tiwari** — turns scattered DPR information into structured comparisons, explainable findings, and exportable audit evidence to **Make Every Discrepancy Traceable.**"
