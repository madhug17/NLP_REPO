import html
import json
from pathlib import Path

import streamlit as st

from src.analytics import page_heatmap, priority_queue, review_summary
from src.annotated_pdf import output_name, to_annotated_pdf
from src.compare import compare_audits
from src.context import AuditContext, CONTEXT_OPTIONS
from src.ingestion import read_source_detailed
from src.pipeline import Auditor
from src.qa import answer_question
from src.rendering import highlighted_html
from src.report import to_checklist, to_html, to_json
from src.samples import SAMPLES
from src.storage import (
    add_review,
    clear_all,
    db_path,
    export_feedback_jsonl,
    get_setting,
    init_db,
    list_logs,
    list_projects,
    list_reviews,
    log_event,
    purge_expired,
    save_project,
    set_setting,
)

st.set_page_config(
    page_title="ClauseLens - Contract Risk Desk",
    page_icon="CL",
    layout="wide",
    initial_sidebar_state="expanded",
)

APP_CSS = """
<style>
:root{--ink:#101820;--paper:#f4efe3;--panel:#fffdf7;--red:#b23b2e;--amber:#d38b2e;--green:#3f7355;--line:#cdbfa5;--muted:#6d6455}
.stApp{background:var(--paper);background-image:repeating-linear-gradient(0deg,rgba(16,24,32,.025) 0,rgba(16,24,32,.025) 1px,transparent 1px,transparent 28px),repeating-linear-gradient(90deg,rgba(16,24,32,.025) 0,rgba(16,24,32,.025) 1px,transparent 1px,transparent 28px)}
section[data-testid="stSidebar"],div[data-testid="stSidebar"],aside[data-testid="stSidebar"]{background:#101820!important;color:#f4efe3!important;border-right:4px solid var(--amber)!important}
section[data-testid="stSidebar"] *,div[data-testid="stSidebar"] *,aside[data-testid="stSidebar"] *{color:#f4efe3!important}
section[data-testid="stSidebar"] h1,section[data-testid="stSidebar"] h2,section[data-testid="stSidebar"] h3{font-family:Georgia,serif!important}
section[data-testid="stSidebar"] label,section[data-testid="stSidebar"] p,section[data-testid="stSidebar"] span,section[data-testid="stSidebar"] small{color:#f4efe3!important}
section[data-testid="stSidebar"] .stRadio label,section[data-testid="stSidebar"] .stSelectbox label{font-family:'Courier New',monospace!important;font-size:11px!important;letter-spacing:1.4px!important;text-transform:uppercase!important}
section[data-testid="stSidebar"] input,section[data-testid="stSidebar"] textarea{background:#1c2832!important;color:#fffaf0!important;border:1px solid var(--amber)!important;caret-color:var(--amber)!important}
section[data-testid="stSidebar"] [data-baseweb="select"]>div,section[data-testid="stSidebar"] [data-baseweb="input"],section[data-testid="stSidebar"] [data-baseweb="textarea"]{background:#1c2832!important;border:1px solid var(--amber)!important}
section[data-testid="stSidebar"] [data-baseweb="radio"] label,section[data-testid="stSidebar"] [role="radiogroup"] label{color:#f4efe3!important}
section[data-testid="stSidebar"] .stExpander{border:1px solid rgba(244,239,227,.3)!important;border-radius:0!important}
section[data-testid="stSidebar"] .stExpander summary,section[data-testid="stSidebar"] .stExpander [data-testid="stExpanderToggleIcon"]{background:#1c2832!important;color:#f4efe3!important}
section[data-testid="stSidebar"] .stCaption,section[data-testid="stSidebar"] code,section[data-testid="stSidebar"] .stCode{color:#d9c9a5!important;background:#1c2832!important}
section[data-testid="stSidebar"] hr{border-color:var(--amber)!important}
.block-container{padding:26px 34px 48px;max-width:1540px}
.brand{font:700 25px Georgia,serif;letter-spacing:.5px;border-bottom:1px solid rgba(244,239,227,.3);padding-bottom:14px;margin-bottom:18px}
.brand small{display:block;font:11px 'Courier New',monospace;letter-spacing:2.5px;color:#d9c9a5;margin-top:4px}
.masthead{border:2px solid var(--ink);background:var(--ink);color:var(--paper);padding:26px 30px;position:relative;overflow:hidden;margin-bottom:18px}
.masthead:after{content:"";position:absolute;right:-34px;top:-40px;width:180px;height:180px;border:22px solid var(--amber);transform:rotate(32deg);opacity:.32}
.eyebrow{font:11px 'Courier New',monospace;letter-spacing:3px;text-transform:uppercase;color:#d7b66d;margin-bottom:10px}
.masthead h1{font:700 42px/1.05 Georgia,serif;margin:0;max-width:900px;letter-spacing:-.5px}
.masthead p{font:15px/1.6 Georgia,serif;max-width:760px;color:#d9d0bd;margin:12px 0 0}
.disclaimer{border-left:5px solid var(--red);background:#fff5e8;padding:10px 15px;font:11px 'Courier New',monospace;letter-spacing:1.2px;text-transform:uppercase;margin:0 0 18px}
.metrics{display:grid;grid-template-columns:repeat(5,1fr);gap:12px;margin:0 0 20px}
.metric{border:2px solid var(--ink);background:var(--panel);padding:16px 18px;box-shadow:5px 5px 0 rgba(16,24,32,.12)}
.metric span{display:block;font:10px 'Courier New',monospace;letter-spacing:1.8px;text-transform:uppercase;color:var(--muted)}
.metric b{display:block;font:700 32px/1.1 Georgia,serif;margin-top:6px}
.metric.good b{color:var(--green)}.metric.warn b{color:var(--red)}
.panel-head{font:11px 'Courier New',monospace;letter-spacing:2.2px;text-transform:uppercase;border-bottom:2px solid var(--ink);padding-bottom:9px;margin:6px 0 14px;display:flex;justify-content:space-between;gap:10px}
.document{max-height:980px;overflow:auto;padding-right:8px}
.clause{border:1px solid var(--line);border-left:6px solid var(--green);background:var(--panel);padding:13px 15px;margin:0 0 10px}
.clause.high{border-left-color:var(--red)}.clause.medium{border-left-color:var(--amber)}
.clause-meta{display:flex;gap:9px;align-items:center;flex-wrap:wrap;font:10px 'Courier New',monospace;letter-spacing:1px;text-transform:uppercase;color:var(--muted);margin-bottom:7px}
.clause-text{font:14px/1.62 Georgia,serif;margin:0;white-space:pre-wrap;color:#1d252c}
.badge{font:10px 'Courier New',monospace;letter-spacing:1px;padding:3px 7px;border:1px solid currentColor;text-transform:uppercase}
.badge.high{color:var(--red);background:#fbe6e1}.badge.medium{color:#966009;background:#fbedd1}.badge.low{color:var(--green);background:#e4eee5}
.badge.review{color:#6b4c00;background:#fff0cf}
mark.hit-high{background:#f4b8ae;color:#5d1710;padding:1px 3px;box-shadow:0 0 0 1px #c65b4b inset}
mark.hit-medium{background:#f8d99a;color:#573a06;padding:1px 3px;box-shadow:0 0 0 1px #c68d23 inset}
mark.hit-low{background:#dce9d4;padding:1px 3px}
.trap{border:1px solid var(--line);border-left:6px solid var(--green);background:var(--panel);padding:15px 17px;margin:0 0 12px;box-shadow:4px 4px 0 rgba(16,24,32,.08)}
.trap.high{border-left-color:var(--red)}.trap.medium{border-left-color:var(--amber)}
.trap h3{font:700 16px/1.3 Georgia,serif;margin:7px 0 8px}
.trap-meta{display:flex;justify-content:space-between;gap:8px;flex-wrap:wrap;font:10px 'Courier New',monospace;letter-spacing:1px;text-transform:uppercase;color:var(--muted)}
.quote{font:13px/1.55 Georgia,serif;background:#f2eadb;border-left:3px solid var(--amber);padding:9px 12px;margin:9px 0}
.explain{font:13px/1.58 Georgia,serif;margin:9px 0;color:#26313a}
.redline{border-left:3px solid var(--green);background:#eef5ea;padding:9px 12px;font:13px/1.55 Georgia,serif;margin:9px 0}
.citations{font:10px 'Courier New',monospace;color:var(--muted);margin-top:6px}
.meter{height:7px;background:#e6ddcd;overflow:hidden;margin-top:10px}.meter i{display:block;height:100%;background:var(--green)}
.trap.high .meter i{background:var(--red)}.trap.medium .meter i{background:var(--amber)}
.prob-row{display:flex;align-items:center;gap:8px;font:10px 'Courier New',monospace;color:var(--muted);margin-top:4px;text-transform:uppercase}
.prob-row .bar{flex:1;height:4px;background:#e6ddcd}.prob-row .bar i{display:block;height:100%;background:#8b8374}
.hero-grid{display:grid;grid-template-columns:repeat(3,1fr);gap:14px;margin-top:22px}
.hero-card{border:2px solid var(--ink);background:var(--panel);padding:20px;min-height:190px;box-shadow:6px 6px 0 rgba(16,24,32,.12)}
.hero-card b{font:700 18px Georgia,serif;display:block;margin-bottom:8px}
.hero-card p{font:13px/1.6 Georgia,serif;color:#3c4650;margin:0}
.hero-card span{font:11px 'Courier New',monospace;letter-spacing:2px;color:var(--red)}
.downloads{display:flex;gap:8px;flex-wrap:wrap;margin:10px 0 18px}
.report-table{width:100%;border-collapse:collapse;background:var(--panel);border:2px solid var(--ink);font:12px 'Courier New',monospace;margin-bottom:18px}
.report-table th{background:var(--ink);color:var(--paper);text-align:left;padding:10px;letter-spacing:1.2px;text-transform:uppercase}
.report-table td{padding:9px 10px;border-top:1px solid var(--line)}
.report-table td:nth-child(2),.report-table td:nth-child(3),.report-table td:nth-child(4){text-align:right}
.matrix{font-size:10px}.matrix td,.matrix th{padding:5px}
.evidence{border-left:4px solid var(--amber);background:var(--panel);padding:10px 12px;margin:8px 0;font:13px/1.5 Georgia,serif}
.stButton>button{font-family:'Courier New',monospace!important;font-size:11px!important;letter-spacing:1.3px!important;text-transform:uppercase;border-radius:0!important;border:2px solid var(--ink)!important;background:var(--amber)!important;color:var(--ink)!important;font-weight:700!important}
.stButton>button:hover{background:var(--ink)!important;color:var(--paper)!important}
footer{font:11px 'Courier New',monospace;color:var(--muted);border-top:1px solid var(--line);margin-top:28px;padding-top:12px;letter-spacing:.6px}
@media(max-width:1100px){.metrics,.hero-grid{grid-template-columns:repeat(2,1fr)}.masthead h1{font-size:34px}}
@media(max-width:700px){.metrics,.hero-grid{grid-template-columns:1fr}.block-container{padding:18px}}
</style>
"""


@st.cache_resource(show_spinner=False)
def build_auditor(
    engine: str,
    baseline_path: str,
    transformer_path: str,
    broad: bool,
    context: AuditContext,
    language: str,
) -> Auditor:
    return Auditor(
        engine=engine,
        baseline_path=baseline_path or None,
        transformer_path=transformer_path or None,
        broad=broad,
        context=context,
        language=language,
    )


def review_badge(result) -> str:
    if result.review_decision:
        return f'<span class="badge">{html.escape(result.review_decision)}</span>'
    if result.needs_review:
        return '<span class="badge review">needs review</span>'
    return ""


def render_clauses(audit, query: str = "") -> str:
    needle = query.strip().lower()
    parts = []
    for result in audit.results:
        if needle and needle not in f"{result.clause.text} {result.category_name} {result.clause.page or ''}".lower():
            continue
        section = html.escape(result.clause.section or result.clause.id)
        page = f"p.{result.clause.page}" if result.clause.page else "no page"
        parts.append(
            f'<article class="clause {result.risk_level}">'
            f'<div class="clause-meta"><span>{section}</span><span>{html.escape(result.clause.id)}</span>'
            f'<span>{page}</span><span>{html.escape(result.category_name)}</span>'
            f'<span class="badge {result.risk_level}">{result.risk_level} {result.risk_score}</span>{review_badge(result)}</div>'
            f'<p class="clause-text">{highlighted_html(result.clause.text, result.triggers, result.risk_level)}</p>'
            f"</article>"
        )
    if not parts:
        return "<p>No clauses matched that search.</p>" if needle else "<p>No clauses were detected. Paste more text or upload a readable PDF.</p>"
    return "".join(parts)


def render_traps(audit, threshold: int, review_filter: str) -> str:
    visible = []
    for result in sorted(audit.flagged, key=lambda item: item.risk_score, reverse=True):
        if result.risk_score < threshold:
            continue
        if review_filter == "High confidence only" and result.needs_review:
            continue
        if review_filter == "Needs review only" and not result.needs_review:
            continue
        visible.append(result)
    if not audit.results:
        return (
            '<div class="trap"><h3>No clauses were detected</h3>'
            '<p class="explain">The file may be scanned, password-protected, or empty. Use OCR, paste text, or try the All-trap demo.</p></div>'
        )
    if not audit.flagged:
        return (
            f'<div class="trap"><h3>No risky patterns matched in {len(audit.results)} clauses</h3>'
            '<p class="explain">Ordinary clauses are expected to pass. Enable Broad screening or try the All-trap demo.</p></div>'
        )
    if not visible:
        return (
            f'<div class="trap"><h3>{len(audit.flagged)} flags are filtered out</h3>'
            '<p class="explain">Lower the risk threshold or change the review filter.</p></div>'
        )
    parts = []
    for result in visible:
        phrases = "; ".join(
            f'"{html.escape(" ".join(trigger.text.split()))}"'
            for trigger in sorted(result.triggers, key=lambda item: item.weight, reverse=True)[:3]
        ) or "No exact trigger phrase"
        probabilities = "".join(
            f'<div class="prob-row"><span>{html.escape(key.replace("_", " "))}</span>'
            f'<span class="bar"><i style="width:{max(2, min(100, round(value * 100)))}%"></i></span>'
            f"<b>{value:.0%}</b></div>"
            for key, value in sorted(result.probabilities.items(), key=lambda item: item[1], reverse=True)[:3]
            if value > 0
        )
        secondary = ""
        if result.secondary:
            secondary = f'<div class="prob-row">Model/rule disagreement: {html.escape(result.secondary[0].replace("_", " "))} {result.secondary[1]:.0%}</div>'
        reasons = ""
        if result.review_reasons:
            reasons = '<div class="citations">' + "; ".join(html.escape(reason) for reason in result.review_reasons) + "</div>"
        page = f"p.{result.clause.page}" if result.clause.page else "no page"
        redline = f'<div class="redline">{html.escape(result.redline)}</div>' if result.redline else ""
        citations = ""
        if result.citations:
            citations = '<div class="citations">' + "<br>".join(html.escape(item) for item in result.citations) + "</div>"
        parts.append(
            f'<article class="trap {result.risk_level}">'
            f'<div class="trap-meta"><span class="badge {result.risk_level}">{result.risk_level}</span>'
            f'<span>{html.escape(result.clause.id)} / {html.escape(result.clause.section or "unsectioned")} / {page}</span>'
            f"<span>{result.confidence:.0%} confidence</span>{review_badge(result)}</div>"
            f"<h3>{html.escape(result.category_name)}</h3>"
            f'<div class="quote">{phrases}</div>'
            f'<p class="explain">{html.escape(result.explanation)}</p>'
            f'<div class="meter"><i style="width:{result.risk_score}%"></i></div>'
            f'<div class="trap-meta" style="margin-top:8px"><span>Risk {result.risk_score}/100</span><span>{html.escape(result.model)}</span></div>'
            f"{reasons}{probabilities}{secondary}{redline}{citations}</article>"
        )
    return "".join(parts)


def render_model_report() -> None:
    evaluation_file = Path("artifacts/evaluation.json")
    baseline_file = Path("artifacts/baseline_metrics.json")
    bert_file = Path("artifacts/legal_bert_metrics.json")
    models = {}
    if evaluation_file.exists():
        payload = json.loads(evaluation_file.read_text(encoding="utf-8"))
        models = payload.get("models", {})
    else:
        for name, path in (("tfidf_logreg", baseline_file), ("legal_bert", bert_file)):
            if path.exists():
                models[name] = json.loads(path.read_text(encoding="utf-8"))
    if not models:
        st.info("No saved metrics yet. Run the training scripts or src.training.evaluate first.")
        return
    rows = []
    for name, metrics in models.items():
        rows.append(
            "<tr>"
            f"<td>{html.escape(name)}</td>"
            f"<td>{metrics.get('macro_f1', 0):.3f}</td>"
            f"<td>{metrics.get('weighted_f1', 0):.3f}</td>"
            f"<td>{metrics.get('accuracy', 0):.3f}</td>"
            "</tr>"
        )
    st.markdown(
        '<div class="panel-head"><span>Baseline comparison</span><span>macro-F1 is the headline metric</span></div>'
        '<table class="report-table"><thead><tr><th>Model</th><th>Macro-F1</th><th>Weighted-F1</th><th>Accuracy</th></tr></thead>'
        f'<tbody>{"".join(rows)}</tbody></table>',
        unsafe_allow_html=True,
    )
    for name, metrics in models.items():
        labels = metrics.get("labels", [])
        matrix = metrics.get("confusion_matrix", [])
        if not labels or not matrix:
            continue
        head = "".join(f"<th>{html.escape(str(label).replace('_', ' '))[:14]}</th>" for label in labels)
        body = "".join(
            "<tr>"
            f"<th>{html.escape(str(label).replace('_', ' '))[:14]}</th>"
            + "".join(f"<td>{value}</td>" for value in row)
            + "</tr>"
            for label, row in zip(labels, matrix)
        )
        st.markdown(
            f'<div class="panel-head"><span>{html.escape(name)} confusion matrix</span><span>rows: actual / columns: predicted</span></div>'
            f'<table class="report-table matrix"><thead><tr><th></th>{head}</tr></thead><tbody>{body}</tbody></table>',
            unsafe_allow_html=True,
        )


def render_batch_workspace(engine: str, broad: bool) -> None:
    st.markdown('<div class="masthead"><div class="eyebrow">Operations desk</div><h1>Batch screening and version comparison.</h1><p>Run the same rules across many files, then compare two versions to see what new risk entered the document.</p></div>', unsafe_allow_html=True)
    st.markdown('<div class="disclaimer">Batch output is screening output. Review flagged clauses before acting on it.</div>', unsafe_allow_html=True)
    files = st.file_uploader("Batch files", type=["pdf", "txt", "md"], accept_multiple_files=True, key="batch_files")
    if st.button("Run batch audit") and files:
        rows = []
        progress = st.progress(0.0, text="Starting batch")
        for index, uploaded in enumerate(files, start=1):
            try:
                text, _ = read_source_detailed(uploaded.getvalue(), uploaded.name)
                audit = Auditor(engine=engine, broad=broad).audit_text(text, uploaded.name, source_kind="file")
                rows.append(
                    {
                        "file": uploaded.name,
                        "clauses": len(audit.results),
                        "flags": len(audit.flagged),
                        "needs_review": audit.needs_review_count,
                        "safety": audit.score_display,
                    }
                )
            except Exception as error:
                rows.append({"file": uploaded.name, "clauses": 0, "flags": 0, "needs_review": 0, "safety": f"error: {error}"})
            progress.progress(index / len(files), text=f"Auditing {index} of {len(files)}")
        progress.empty()
        st.dataframe(rows, use_container_width=True)
        log_event("batch_audit", f" Audited {len(files)} files")

    st.markdown("---")
    st.markdown('<div class="panel-head"><span>Compare two versions</span><span>new flags are review items</span></div>', unsafe_allow_html=True)
    old_file = st.file_uploader("Old version", type=["pdf", "txt", "md"], key="old_version")
    new_file = st.file_uploader("New version", type=["pdf", "txt", "md"], key="new_version")
    if st.button("Compare versions") and old_file and new_file:
        old_text, _ = read_source_detailed(old_file.getvalue(), old_file.name)
        new_text, _ = read_source_detailed(new_file.getvalue(), new_file.name)
        old_audit = Auditor(engine=engine, broad=broad).audit_text(old_text, old_file.name, source_kind="file")
        new_audit = Auditor(engine=engine, broad=broad).audit_text(new_text, new_file.name, source_kind="file")
        comparison = compare_audits(old_audit, new_audit)
        st.metric("Added flags", len(comparison.added_flags))
        st.metric("Removed flags", len(comparison.removed_flags))
        if comparison.added_flags:
            st.dataframe(
                [
                    {
                        "clause": result.clause.id,
                        "page": result.clause.page,
                        "category": result.category_name,
                        "risk": result.risk_score,
                        "quote": result.clause.text[:160],
                    }
                    for result in comparison.added_flags
                ],
                use_container_width=True,
            )


def render_saved_workspace() -> None:
    init_db()
    st.markdown('<div class="masthead"><div class="eyebrow">Local records</div><h1>Saved audits, feedback, and privacy controls.</h1><p>All records stay in a local SQLite database. No document text is sent anywhere by this app.</p></div>', unsafe_allow_html=True)
    projects = list_projects()
    if projects:
        st.dataframe(projects, use_container_width=True)
    else:
        st.info("No saved audits yet. Use Save audit after an audit run.")
    reviews = list_reviews()
    st.markdown('<div class="panel-head"><span>Human feedback</span><span>active-learning labels</span></div>', unsafe_allow_html=True)
    if reviews:
        st.dataframe(reviews[:100], use_container_width=True)
    else:
        st.info("No reviewed clauses yet.")
    st.download_button("Export feedback JSONL", export_feedback_jsonl(), "clauselens_feedback.jsonl", "application/json")
    st.markdown('<div class="panel-head"><span>Audit log</span><span>local events</span></div>', unsafe_allow_html=True)
    st.dataframe(list_logs(100), use_container_width=True)


st.markdown(APP_CSS, unsafe_allow_html=True)
init_db()

with st.sidebar:
    st.markdown('<div class="brand">CLAUSELENS<small>contract risk desk</small></div>', unsafe_allow_html=True)
    view = st.radio(
        "Workspace",
        ["Clause auditor", "Model comparison", "Batch & compare", "Saved data & privacy"],
        index=0,
    )

    if view == "Clause auditor":
        mode = st.radio("Input", ["Sample contract", "Paste text", "Upload PDF or TXT"], index=0)
        sample_name = st.selectbox("Library", list(SAMPLES), index=0) if mode == "Sample contract" else None
        source_name = st.text_input("Document label", value=sample_name or "Pasted agreement")
        uploaded = None
        pasted = ""
        if mode == "Upload PDF or TXT":
            uploaded = st.file_uploader("Document", type=["pdf", "txt", "md"], help="20 MB local limit; scanned PDFs use OCR when available.")
        elif mode == "Paste text":
            pasted = st.text_area("Policy text", height=220, placeholder="Paste terms, policy, or agreement text here...")
        else:
            st.caption("Pre-loaded demo contracts with known trap patterns.")
            st.code("All-trap demo / loan app / rental lease\nInternship bond / social media ToS", language="text")

        with st.expander("Context and jurisdiction"):
            jurisdiction = st.selectbox("Jurisdiction", CONTEXT_OPTIONS["jurisdiction"])
            document_type = st.selectbox("Document type", CONTEXT_OPTIONS["document_type"])
            user_role = st.selectbox("Your role", CONTEXT_OPTIONS["user_role"])
            risk_tolerance = st.selectbox("Risk tolerance", CONTEXT_OPTIONS["risk_tolerance"])
            language = st.selectbox("Language", CONTEXT_OPTIONS["language"])

        engine = st.selectbox("Screening engine", ["auto", "rules", "baseline", "transformer"])
        broad = st.checkbox("Broad screening (show review items)", value=True)
        with st.expander("Optional trained artifacts"):
            baseline_path = st.text_input("TF-IDF baseline joblib", value="artifacts/baseline.joblib")
            transformer_path = st.text_input("Legal-BERT folder", value="artifacts/legal_bert")
        threshold = st.slider("Show flags at or above", 0, 90, 25, 5)
        review_filter = st.selectbox("Review filter", ["All flags", "High confidence only", "Needs review only"])
        live_preview = st.checkbox("Live preview while pasting", value=False)
        run = st.button("Run clause audit", use_container_width=True)
        context = AuditContext(jurisdiction, document_type, user_role, risk_tolerance, language)
    elif view == "Batch & compare":
        engine = "rules"
        broad = True
        context = AuditContext()
        language = "English"
    else:
        engine = "rules"
        broad = True
        context = AuditContext()
        language = "English"

    if view == "Saved data & privacy":
        with st.expander("Privacy controls"):
            st.text_input("Reviewer name", value="local reviewer", key="reviewer_name")
            retention_days = st.number_input("Retention days", min_value=1, max_value=365, value=int(get_setting("retention_days", "90")))
            if st.button("Apply retention"):
                set_setting("retention_days", str(retention_days))
                st.success(f"Retention set to {retention_days} days.")
            if st.button("Purge old data"):
                st.warning(f"Removed {purge_expired()} old rows.")
            if st.button("Delete all saved data"):
                clear_all()
                st.warning("All local reviews, projects, and logs were deleted.")
            st.caption(f"Local database: {db_path()}")
            st.caption(f"Local-only mode: {get_setting('local_only', '1') == '1'}")

if view == "Model comparison":
    st.markdown('<div class="masthead"><div class="eyebrow">Evaluation bench</div><h1>Baselines, metrics, and error surface.</h1><p>Review macro-F1, weighted-F1, accuracy, and per-category confusion matrices produced by the training scripts.</p></div>', unsafe_allow_html=True)
    st.markdown('<div class="disclaimer">AI risk screening tool - not formal legal advice. Benchmark scores do not guarantee performance on a new agreement.</div>', unsafe_allow_html=True)
    render_model_report()
    st.markdown('<footer>Use the held-out Indian-context CSV in data/ to report generalization separately from public benchmarks.</footer>', unsafe_allow_html=True)
    st.stop()

if view == "Batch & compare":
    render_batch_workspace(engine, broad)
    st.stop()

if view == "Saved data & privacy":
    render_saved_workspace()
    st.stop()

st.markdown('<div class="masthead"><div class="eyebrow">Clause-level risk triage</div><h1>Read the trap, see the evidence, fix the wording.</h1><p>Upload an agreement, isolate each clause, expose the exact trigger phrase, review uncertainty, and export a negotiation-ready checklist.</p></div>', unsafe_allow_html=True)
st.markdown('<div class="disclaimer">AI risk screening tool - not formal legal advice. Every flag includes confidence, review status, suggested wording, and a topic-level citation to verify.</div>', unsafe_allow_html=True)

if mode == "Paste text" and live_preview and pasted.strip():
    preview = build_auditor(engine, baseline_path, transformer_path, broad, context, language).audit_text(pasted, "live preview")
    st.info(f"Live preview: {len(preview.results)} clauses, {len(preview.flagged)} flags, {preview.needs_review_count} needing review.")

if run:
    try:
        notes = ""
        source_kind = "text"
        st.session_state["source_pdf"] = None
        if mode == "Sample contract":
            text = SAMPLES[sample_name]
        elif mode == "Paste text":
            text = pasted
        else:
            if uploaded is None:
                raise ValueError("Upload a PDF or text file first.")
            data = uploaded.getvalue()
            source_kind = "file"
            if data.startswith(b"%PDF") or uploaded.name.lower().endswith(".pdf"):
                st.session_state["source_pdf"] = data
            progress_bar = st.progress(0.0, text="Starting extraction")

            def update_progress(value: float, label: str) -> None:
                progress_bar.progress(max(0.0, min(1.0, value)), text=label)

            text, notes = read_source_detailed(data, uploaded.name, progress=update_progress)
            progress_bar.empty()
        if not text.strip():
            raise ValueError("There is no text to analyze yet.")
        with st.spinner("Splitting clauses, screening, and drafting suggested fixes..."):
            auditor = build_auditor(engine, baseline_path, transformer_path, broad, context, language)
            st.session_state["audit"] = auditor.audit_text(text, source_name, notes, source_kind)
            st.session_state["compare_result"] = None
        log_event("audit_run", f"{source_name} engine={auditor.engine} clauses={len(st.session_state['audit'].results)}")
    except Exception as error:
        st.error(f"Audit failed: {error}")

audit = st.session_state.get("audit")
if audit is not None:
    summary = review_summary(audit)
    st.markdown(
        '<div class="metrics">'
        f'<div class="metric {"good" if audit.safety_score >= 70 else "warn"}"><span>Contract safety</span><b>{audit.score_display}</b></div>'
        f'<div class="metric"><span>Clauses reviewed</span><b>{len(audit.results)}</b></div>'
        f'<div class="metric warn"><span>Flagged traps</span><b>{len(audit.flagged)}</b></div>'
        f'<div class="metric warn"><span>Needs review</span><b>{summary["needs_review"]}</b></div>'
        f'<div class="metric"><span>Engine</span><b style="font-size:19px">{html.escape(audit.engine.upper())}</b></div>'
        "</div>",
        unsafe_allow_html=True,
    )
    if audit.notes:
        st.warning(audit.notes)
    if not audit.results:
        st.error("No clauses were extracted. Safety is not scored. Enable OCR, paste text, or use a text-based PDF.")
    elif not audit.flagged:
        st.info("No risky patterns matched this document. Enable Broad screening or select All-trap demo for a guaranteed demo.")

    col1, col2 = st.columns([1.08, 0.92], gap="large")
    with col1:
        st.markdown(f'<div class="panel-head"><span>Color-coded document</span><span>{html.escape(audit.source_name)}</span></div>', unsafe_allow_html=True)
        search = st.text_input("Search clauses", placeholder="termination, fee, page number...")
        st.markdown(f'<div class="document">{render_clauses(audit, search)}</div>', unsafe_allow_html=True)
    with col2:
        st.markdown(f'<div class="panel-head"><span>Flagged traps and fix-it notes</span><span>{sum(1 for r in audit.flagged if r.risk_score >= threshold)} shown</span></div>', unsafe_allow_html=True)
        st.markdown(render_traps(audit, threshold, review_filter), unsafe_allow_html=True)

        if audit.flagged:
            with st.expander("Human review"):
                options = [f"{r.clause.id} | {r.category_name} | risk {r.risk_score}" for r in audit.flagged]
                selected_index = st.selectbox("Clause to review", range(len(options)), format_func=lambda index: options[index])
                selected = audit.flagged[selected_index]
                decision = st.radio("Decision", ["accept", "reject", "needs_lawyer", "ignore"], horizontal=True, key=f"decision_{selected.clause.id}")
                note = st.text_input("Reviewer note", key=f"note_{selected.clause.id}")
                if st.button("Save review"):
                    add_review(audit, selected, decision, note)
                    st.success(f"Saved {decision} for {selected.clause.id}.")
                    st.rerun()

    st.markdown('<div class="panel-head"><span>Risk heatmap</span><span>page-level triage</span></div>', unsafe_allow_html=True)
    heatmap_rows = page_heatmap(audit)
    if heatmap_rows:
        st.dataframe(heatmap_rows, use_container_width=True)

    st.markdown('<div class="panel-head"><span>Top issues to fix first</span><span>sorted by risk score</span></div>', unsafe_allow_html=True)
    priority = priority_queue(audit, 10)
    if priority:
        st.dataframe(
            [
                {
                    "clause": result.clause.id,
                    "page": result.clause.page,
                    "category": result.category_name,
                    "risk": result.risk_score,
                    "flag": result.category_name,
                    "suggested_fix": result.redline[:180],
                }
                for result in priority
            ],
            use_container_width=True,
        )
    else:
        st.info("No priority fixes from the active engine.")

    with st.expander("Ask this document"):
        question = st.text_input("Question", placeholder="Where can they terminate without notice?")
        if st.button("Ask") and question.strip():
            st.session_state["qa_answer"] = answer_question(audit, question.strip()).__dict__
        answer = st.session_state.get("qa_answer")
        if answer:
            st.markdown(f'<div class="evidence"><b>{html.escape(answer["question"])}</b><br>{html.escape(answer["answer"])}</div>', unsafe_allow_html=True)
            for item in answer["evidence"]:
                st.markdown(
                    f'<div class="evidence">{html.escape(item.clause_id)} / page {item.page or "n/a"} / {html.escape(item.category)}<br>{html.escape(item.quote)}</div>',
                    unsafe_allow_html=True,
                )

    report_json = to_json(audit)
    report_html = to_html(audit)
    checklist = to_checklist(audit)
    source_pdf = st.session_state.get("source_pdf")
    annotated = b""
    if source_pdf and any(result.clause.page for result in audit.flagged):
        annotated = to_annotated_pdf(audit, source_pdf)

    st.markdown('<div class="panel-head"><span>Exports and records</span><span>local only</span></div>', unsafe_allow_html=True)
    c1, c2, c3, c4, c5 = st.columns(5)
    with c1:
        st.download_button("JSON audit", report_json, "clauselens_audit.json", "application/json")
    with c2:
        st.download_button("HTML report", report_html, "clauselens_report.html", "text/html")
    with c3:
        st.download_button("Fix checklist", checklist, "clauselens_checklist.md", "text/markdown")
    with c4:
        st.download_button("Annotated PDF", annotated, output_name(audit), "application/pdf", disabled=not annotated)
    with c5:
        if st.button("Save audit"):
            project_id = save_project(audit)
            st.success(f"Saved audit #{project_id}.")
else:
    st.markdown(
        '<div class="hero-grid">'
        '<div class="hero-card"><span>01 / INGEST</span><b>Readable PDF to clean clauses</b><p>Layout-aware extraction, OCR fallback, page markers, and progress tracking prepare a real document.</p></div>'
        '<div class="hero-card"><span>02 / TRIAGE</span><b>15 risk families with uncertainty</b><p>Rules, optional trained models, context boosts, and review flags separate likely traps from review items.</p></div>'
        '<div class="hero-card"><span>03 / SOLVE</span><b>Evidence, rewrites, and exports</b><p>Ask questions, save human decisions, generate redlines, and export an annotated PDF plus a checklist.</p></div>'
        "</div>",
        unsafe_allow_html=True,
    )

st.markdown('<footer>Outputs are probabilistic screening aids. A low score is not approval, a high score is not a legal conclusion, and citations are topic-level prompts to verify.</footer>', unsafe_allow_html=True)
