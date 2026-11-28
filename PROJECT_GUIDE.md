# ClauseLens Project Guide

This file explains what every part of the app does, what each UI control means, and where the corresponding code lives.

## 1. What the project does

ClauseLens is a clause-level contract risk triage desk. It takes a PDF, TXT file, or pasted policy text, splits it into individual clauses, detects potentially unfair wording, highlights the exact trigger phrase, assigns a risk score, marks uncertainty, drafts a safer rewrite, and exports a negotiation-ready checklist.

It is a screening tool, not legal advice. A flag means "a human should review this clause", not "this clause is illegal". Citations are topic-level prompts to verify against current local law.

### What was added for realistic use

- 15 risk families instead of 5, plus Hindi/Hinglish keyword rules.
- Context selector for jurisdiction, document type, user role, risk tolerance, and language.
- Confidence-based review flags and an explicit `Needs review` filter.
- Human review workflow: accept, reject, needs lawyer, ignore, with notes and feedback export.
- Local SQLite storage for projects, feedback, and audit logs.
- Page-level risk heatmap and top-priority fix queue.
- Ask-this-document Q&A that answers with cited clause evidence.
- Redline suggestions and a downloadable negotiation checklist.
- Annotated PDF export with highlights placed on source pages.
- Batch screening and old-vs-new version comparison.
- Live preview while pasting text and page-by-page extraction progress.
- Local JSON API and CLI for automation.
- Integrity hash and model/version metadata in every report.

Line numbers in the older sections below are approximate after the v1.0 upgrade; module names are the reliable reference.

## 2. How to start the app

From the project folder:

```bash
./run_app.sh
```

If the script is not executable:

```bash
chmod +x run_app.sh
./run_app.sh
```

If a port is already busy:

```bash
./run_app.sh --server.port 8502
```

If Streamlit is missing:

```bash
python3 -m pip install -r requirements.txt
```

For scanned/image PDFs, also install the Tesseract system binary. On macOS:

```bash
brew install tesseract
```

`pytesseract` is already listed in `requirements.txt`. If Tesseract is unavailable, the app still works on text-based PDFs and shows a warning for scanned files.

The URL printed in the terminal is the app address, usually `http://localhost:8501`.

### CLI and API

Audit one file from the terminal:

```bash
python3 cli.py audit "https:landrevenue.mizoram.gov.in:uploads:attachments:6ac0c1be666a732a14af99d2d8453fcb:pages-29-deed-sample.pdf" --broad
python3 cli.py audit contract.txt --json
python3 cli.py batch contracts/
python3 cli.py feedback
```

Run a local JSON API:

```bash
python3 -m src.api --port 8765
curl -s http://127.0.0.1:8765/health
curl -s -X POST http://127.0.0.1:8765/audit -H 'Content-Type: application/json' \
  -d '{"text":"We may terminate without prior notice.","engine":"rules","broad":true}'
```

Train a baseline from saved human reviews:

```bash
python3 -m src.training.train_from_feedback
```

## 3. Left sidebar: every control

The sidebar is created in `app.py`. In v1.0 it has four workspaces:

- **Clause auditor**: main single-document desk.
- **Model comparison**: saved metrics and confusion matrices.
- **Batch & compare**: batch screening and old-vs-new comparison.
- **Saved data & privacy**: projects, feedback, audit log, retention, and local database location.

The older control descriptions below still apply to the Clause auditor, plus these added controls:

- **Context and jurisdiction** expander: jurisdiction, document type, user role, risk tolerance, and language.
- **Review filter**: all flags, high confidence only, or needs review only.
- **Live preview while pasting**: instant compact screening before pressing Run.
- **Human review** panel: accept, reject, needs lawyer, or ignore with a note.

### Workspace

`app.py:225`

- **Clause auditor**: the main live demo. Upload/paste a document and audit it.
- **Model comparison**: shows saved macro-F1, weighted-F1, accuracy, and confusion matrices from training/evaluation.

### Input

`app.py:227`

Shown only in **Clause auditor**.

- **Sample contract**: uses one of the pre-loaded contracts.
- **Paste text**: gives a text box where a policy or agreement can be pasted directly.
- **Upload PDF or TXT**: accepts `.pdf`, `.txt`, and `.md` files from the computer.

### Library

`app.py:228`

Shown when **Sample contract** is selected.

- **All-trap demo**: guaranteed demo with one clause for every risk family plus one safe clause.
- **Loan app policy**: lending app Terms of Service with termination, fees, data sharing, arbitration, and liability traps.
- **Rental lease**: lease with entry rights, deposit forfeiture, early termination fees, and liability clauses.
- **Internship bond**: service bond with liquidated damages, work-product assignment, and arbitration.
- **Social media ToS**: platform terms with content license, silent updates, data sharing, and class-action waiver.

The short list under the dropdown is only a reminder of the available samples (`app.py:239`).

### Document uploader

`app.py:232`

Used when **Upload PDF or TXT** is selected. Text-based PDFs are extracted directly. If a page contains almost no text, the app automatically tries OCR; if Tesseract is not installed, a warning explains how to enable it. Every PDF clause carries its source page number.

### Policy text box

`app.py:235`

Used when **Paste text** is selected. This is the most reliable input method for quick testing because it skips PDF extraction entirely.

### Screening engine

`app.py:241`

- **auto**: uses Legal-BERT if a trained model exists, then TF-IDF baseline if it exists, otherwise rules.
- **rules**: deterministic phrase matcher. Works immediately with no training.
- **baseline**: uses the trained TF-IDF + Logistic Regression artifact.
- **transformer**: uses the trained Legal-BERT artifact.

### Broad screening

`app.py:247`

Enabled by default. It adds review-level rules for legal-risk words such as `arbitration`, `indemnify`, `irrevocable`, `liability`, `termination`, and `amendment`.

Use it when a document contains legal language but no exact predatory phrase. It intentionally produces more false positives, so every broad flag should be treated as "review this", not "confirmed trap".

### Optional trained artifacts

`app.py:252`

- **TF-IDF baseline joblib**: path to `artifacts/baseline.joblib`.
- **Legal-BERT folder**: path to the saved transformer model, usually `artifacts/legal_bert`.

These only matter after running the training scripts.

### Show flags at or above

`app.py:255`

Filters the right-hand findings panel by clause risk score. It does not change the underlying audit; it only controls which flagged clauses are displayed.

### Run clause audit

`app.py:256`

Starts the audit. The app extracts text, splits clauses, classifies each clause, computes scores, and renders results.

## 4. Main screen: every section

### Masthead

`app.py:259` and `app.py:276`

The title area. In auditor mode it says "Read the trap before you sign." In model comparison mode it says "Baselines, metrics, and error surface."

### Disclaimer banner

`app.py:265` and `app.py:282`

States that this is an AI screening tool, not formal legal advice, and that confidence scores are shown.

### Metrics row

`app.py:307`

Four numbers:

- **Contract safety**: 0–100 score. Higher means fewer/lower-risk flags.
- **Clauses reviewed**: number of clauses the splitter found.
- **Flagged traps**: number of clauses with a non-safe category.
- **Engine**: active engine, for example `RULES` or `RULES+REVIEW`.

### No-clause and no-flag messages

`app.py:317` to `app.py:322`

- An OCR/extraction warning appears when OCR was used or when Tesseract is unavailable for a scanned PDF.
- No clauses means the PDF was likely scanned, image-only, password-protected, or empty.
- No flags means no risky pattern matched. The app suggests broad screening or the All-trap demo.

### Left column: color-coded document

`app.py:323` to `app.py:329`

Every detected clause is shown as a card with its section, clause ID, source page, category, and risk badge. The colored left border shows risk:

- Green: low/safe
- Amber: medium
- Red: high

Highlighted words inside the clause are rendered by `src/rendering.py:30`:

- Red highlight: exact strong trigger phrase.
- Amber highlight: medium trigger phrase or broad review phrase.
- Green/light highlight: low-risk evidence.

The document viewer is rendered from audit results, not from a separate copy of the text.

### Right column: flagged traps and plain-English warnings

`app.py:330` to `app.py:335`

Each flagged clause card shows:

- risk level badge;
- clause ID, section, and source page;
- confidence percentage;
- detected risk category;
- exact trigger phrase in a quote box;
- two-sentence plain-English warning;
- risk meter;
- engine/model name;
- top probability bars;
- model/rule disagreement when both exist.

### Download buttons

`app.py:336` to `app.py:345`

- **Download JSON audit**: machine-readable full result, created by `src/report.py:29`. It includes clause pages and extraction notes.
- **Download HTML report**: printable report, created by `src/report.py:34`. It includes page labels, warnings, and extraction notes. Open it in a browser and use Print to PDF.

The caption explains that the HTML report can be printed as a PDF.

### Footer

`app.py:356`

Reminds the user that a low score is not approval and a high score is not a legal conclusion.

## 5. Model comparison screen

`app.py:170`

Shows saved evaluation artifacts if present:

- `artifacts/evaluation.json` from `src/training/evaluate.py:26`;
- `artifacts/baseline_metrics.json` from `src/training/train_baseline.py:14`;
- `artifacts/legal_bert_metrics.json` from `src/training/train_legal_bert.py:50`.

The table compares macro-F1, weighted-F1, and accuracy. Confusion matrices are shown underneath with actual labels as rows and predicted labels as columns.

If no metrics exist, the app shows an instruction message instead of an error.

## 6. Backend pipeline

The full pipeline is orchestrated by `Auditor` in `src/pipeline.py:7`.

### Stage 1: ingestion

`src/ingestion.py:19`

- `read_source()` and `read_source_detailed()` at `src/ingestion.py:21` and `src/ingestion.py:26` accept bytes, file-like objects, or pasted text.
- `extract_pdf_text()` at `src/ingestion.py:35` uses PyMuPDF and automatically tries OCR on pages with almost no extracted text.
- `_ocr_page()` at `src/ingestion.py:75` uses `pytesseract` when the Tesseract binary is installed.
- `clean_text()` at `src/ingestion.py:87` removes page numbers, repeated headers, de-hyphenates wrapped words, and preserves page markers internally.
- `split_clauses()` at `src/ingestion.py:138` finds numbered sections and sentence boundaries, and assigns the source page to every clause.

### Stage 2: classification

`src/labels.py:4` defines the labels:

- unilateral termination/suspension;
- unilateral terms change;
- forced arbitration/jurisdiction lock-in;
- broad data sharing/content ownership grab;
- liability cap/hidden penalty;
- safe/standard clause.

`PredatoryClauseClassifier` at `src/classifier.py:223` combines:

- strong exact phrase rules;
- optional broad review rules;
- optional TF-IDF + Logistic Regression;
- optional Legal-BERT.

If a trained model and a rule disagree, the classifier keeps the stronger evidence and records the disagreement for the UI.

### Stage 3: explainability

`src/explain.py:39`

`TransformerExplainer` uses final-layer attention from Legal-BERT to locate important tokens when a trained transformer is loaded. Rule-based highlights come from exact character offsets and are always available.

Highlight rendering is in `src/rendering.py:30`.

### Stage 4: risk scoring and translation

`src/risk.py:13`

Clause risk is based on category severity, confidence, and number of trigger phrases.

`src/risk.py:42`

Overall safety starts at 100 and subtracts points for flagged clauses, weighted by risk level and confidence.

`src/translator.py:40`

Generates a grounded two-sentence warning using the detected category and the exact trigger phrase. It does not invent outside facts.

### Stage 5: reporting

`src/report.py:29` and `src/report.py:34`

JSON and HTML reports include source name, timestamp, engine, safety score, counts, clause results, categories, scores, triggers, and explanations.

## 7. Training and evaluation

### Dataset loading

`src/training/data.py:39`

Loads UnfairToS and CUAD, maps their original labels into this project's categories, and creates train/validation splits.

`src/training/data.py:74`

Loads a custom CSV benchmark with `text` and `label` columns.

### Baseline

`src/training/train_baseline.py:14`

Trains TF-IDF + Logistic Regression and writes:

- `artifacts/baseline.joblib`
- `artifacts/baseline_metrics.json`

### Legal-BERT

`src/training/train_legal_bert.py:50`

Fine-tunes `nlpaueb/legal-bert-base-uncased` and writes:

- `artifacts/legal_bert/`
- `artifacts/legal_bert_metrics.json`

### Evaluation

`src/training/evaluate.py:26`

Compares rules, baseline, and Legal-BERT. Writes:

- `artifacts/evaluation.json`
- `artifacts/confusion_matrix_*.csv`

Metrics are computed in `src/training/metrics.py:4`.

## 8. Useful commands

Run the app:

```bash
./run_app.sh
```

Run tests:

```bash
python3 -m unittest discover -s tests -v
```

Train baseline:

```bash
python3 -m src.training.train_baseline
```

Train Legal-BERT:

```bash
python3 -m src.training.train_legal_bert
```

Evaluate on the Indian-context template:

```bash
python3 -m src.training.evaluate --benchmark data/indian_benchmark_template.csv
```

## 9. Common issues

### "No risks were found"

Possible reasons:

- The document is ordinary and contains no risky phrasing.
- Broad screening is off.
- The PDF is a guide or template rather than an actual agreement.
- The document uses paraphrases not covered by the current rules.

Use the All-trap demo for a guaranteed demonstration.

### "No clauses were detected"

Possible reasons:

- PDF is scanned/image-only.
- PDF is password-protected.
- File is empty.
- Uploaded file is not actually a text PDF.

Install Tesseract so the built-in OCR fallback can read scanned pages, or paste the text manually.

### Sidebar text is hard to read

The sidebar theme is defined in `.streamlit/config.toml` and forced in CSS at `app.py:24`. Restart the app and hard-refresh the browser.

### Port already in use

```bash
./run_app.sh --server.port 8502
```

## 10. New v1.0 modules

| File | Purpose |
|---|---|
| `src/context.py` | Context profile and risk multipliers for jurisdiction, document type, user role, tolerance, and language. |
| `src/citations.py` | Topic-level legal citation prompts. They must be verified before reliance. |
| `src/remediation.py` | Suggested safer clause language and negotiation checklist generation. |
| `src/storage.py` | SQLite projects, human reviews, audit logs, retention, and local-only settings. |
| `src/qa.py` | Retrieval-style document Q&A with clause and page evidence. |
| `src/analytics.py` | Page heatmap, review summary, and priority queue. |
| `src/compare.py` | Old-vs-new version flag comparison. |
| `src/annotated_pdf.py` | Writes risk-colored highlights onto the original PDF pages. |
| `src/registry.py` | App, ruleset, taxonomy, and artifact version metadata. |
| `src/api.py` | Local JSON API using only the Python standard library. |
| `src/training/train_from_feedback.py` | Trains a TF-IDF baseline from saved reviewer decisions. |
| `cli.py` | Single-file, batch, and feedback-export commands. |

## 11. Demo script

1. Open the app with `./run_app.sh`.
2. Keep **All-trap demo** selected and click **Run clause audit**.
3. Point to safety score, flagged count, and `Needs review` count.
4. Show one red clause and explain the highlighted phrase.
5. Show the plain-English warning, suggested rewrite, and citation prompt.
6. Save one human review in the review panel.
7. Ask: "Where can they terminate without notice?" and show cited evidence.
8. Download the JSON audit, HTML report, checklist, and annotated PDF.
9. Open **Batch & compare** and compare two versions of a document.
10. Open **Saved data & privacy** and show feedback export and audit log.
11. Open **Model comparison** and explain macro-F1 and confusion matrix.
12. End with the disclaimer: screening support, not legal advice.
