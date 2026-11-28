import json
from html import escape

from .labels import DISPLAY_NAMES
from .rendering import highlighted_html
from .remediation import checklist_for
from .schema import AuditResult

REPORT_CSS = """
:root{--ink:#151b22;--paper:#f6f0e3;--red:#b23b2e;--amber:#d38b2e;--green:#3f7355;--line:#cbbea6}
*{box-sizing:border-box}body{margin:0;background:var(--paper);color:var(--ink);font:15px/1.6 Georgia,serif}
header{background:var(--ink);color:var(--paper);padding:30px 42px;border-bottom:6px solid var(--amber)}
header h1{margin:0;font:700 31px/1.1 Georgia,serif;letter-spacing:.4px}header p{margin:8px 0 0;color:#d7cbb2;font-family:'Courier New',monospace;font-size:12px;text-transform:uppercase}
main{max-width:1040px;margin:0 auto;padding:32px 42px 64px}
.disclaimer{border-left:5px solid var(--red);background:#fff7ed;padding:12px 16px;margin:0 0 26px;font-family:'Courier New',monospace;font-size:12px;text-transform:uppercase}
.summary{display:grid;grid-template-columns:160px 1fr;gap:24px;align-items:center;border:2px solid var(--ink);padding:22px;margin-bottom:28px;background:#fffaf0}
.score{width:140px;height:140px;border:9px solid var(--ink);border-radius:50%;display:grid;place-items:center;font:700 42px Georgia,serif}
.score small{display:block;font:11px 'Courier New',monospace;text-align:center;text-transform:uppercase}
.chips span{display:inline-block;border:1px solid var(--line);padding:5px 9px;margin:4px 5px 0 0;font:12px 'Courier New',monospace;background:#fff}
.clause{border:1px solid var(--line);border-left:7px solid var(--green);background:#fffdf8;padding:18px 20px;margin:0 0 16px;break-inside:avoid}
.clause.high{border-left-color:var(--red)}.clause.medium{border-left-color:var(--amber)}
.clause h3{margin:0 0 6px;font:700 16px Georgia,serif}.meta{font:11px 'Courier New',monospace;text-transform:uppercase;color:#6b6254;letter-spacing:.8px}
blockquote{margin:12px 0;padding:12px 14px;background:#f4eee1;white-space:pre-wrap;font:14px/1.7 Georgia,serif}
mark.hit-high{background:#f6c9c2;color:#6d1b12;padding:1px 3px}mark.hit-medium{background:#f8dfae;color:#5f3d05;padding:1px 3px}mark.hit-low{background:#dfe9d8;padding:1px 3px}
.warning{border-left:3px solid var(--amber);padding-left:12px;margin:10px 0 0;font-weight:700}
.redline{border-left:3px solid var(--green);background:#eef5ea;padding:10px 12px;margin:12px 0 0}
.citations{font:11px 'Courier New',monospace;color:#5f574a;margin-top:8px}
.review-tag{display:inline-block;background:#fff0cf;border:1px solid var(--amber);padding:2px 7px;font:11px 'Courier New',monospace}
@media print{body{background:#fff}header{background:#151b22!important;-webkit-print-color-adjust:exact;print-color-adjust:exact}main{padding:18px}.clause{break-inside:avoid}}
"""


def to_json(audit: AuditResult) -> bytes:
    payload = audit.to_dict()
    return json.dumps(payload, indent=2, ensure_ascii=False).encode("utf-8")


def to_html(audit: AuditResult) -> bytes:
    cards = []
    for result in sorted(
        audit.results,
        key=lambda item: (item.flagged, item.risk_score),
        reverse=True,
    ):
        triggers = result.triggers
        section = escape(result.clause.section or result.clause.id)
        page = f"p.{result.clause.page}" if result.clause.page else "no page"
        review = '<span class="review-tag">needs review</span>' if result.needs_review else ""
        redline = f'<p class="redline">{escape(result.redline)}</p>' if result.redline else ""
        citations = ""
        if result.citations:
            citations = '<div class="citations">' + "<br>".join(escape(item) for item in result.citations) + "</div>"
        cards.append(
            f'<section class="clause {result.risk_level}">'
            f'<div class="meta">{section} &middot; {page} &middot; {escape(result.category_name)} &middot; '
            f'{result.risk_score}/100 &middot; {result.confidence:.0%} confidence &middot; {escape(result.model)} {review}</div>'
            f'<blockquote>{highlighted_html(result.clause.text, triggers, result.risk_level)}</blockquote>'
            f'<p class="warning">{escape(result.explanation)}</p>'
            f"{redline}{citations}</section>"
        )
    counts = "".join(
        f'<span class="chip">{escape(DISPLAY_NAMES[key])}: <b>{value}</b></span>'
        for key, value in audit.counts.items()
        if value
    )
    notes = f'<p class="disclaimer">{escape(audit.notes)}</p>' if audit.notes else ""
    context = " &middot; ".join(f"{escape(key)}: {escape(value)}" for key, value in audit.context.items())
    payload = audit.to_dict()
    integrity = payload.get("integrity_sha256", "")
    html = f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><title>Audit report - {escape(audit.source_name)}</title>
<style>{REPORT_CSS}</style></head><body>
<header><h1>Predatory Clause Audit</h1><p>{escape(audit.source_name)} &middot; {escape(audit.created_at)}</p></header>
<main>
<p class="disclaimer">AI risk screening tool - not formal legal advice. Confidence scores, review flags, and suggested rewrites are shown for every flag.</p>
{notes}
<div class="summary"><div class="score">{escape(audit.score_display)}<small>safety score</small></div>
<div><h2>{len(audit.flagged)} flagged clauses from {len(audit.results)} reviewed</h2><div class="chips">{counts}</div>
<p class="meta">Engine: {escape(audit.engine)} &middot; {escape(context)}</p>
<p class="meta">Integrity SHA-256: {escape(integrity)}</p></div></div>
{''.join(cards)}
</main></body></html>"""
    return html.encode("utf-8")


def to_checklist(audit: AuditResult) -> bytes:
    lines = [
        f"# ClauseLens negotiation checklist - {audit.source_name}",
        "",
        f"Safety score: {audit.score_display}",
        f"Needs review: {audit.needs_review_count}",
        "",
    ]
    lines.extend(checklist_for(audit.flagged))
    return "\n".join(lines).encode("utf-8")
