from pathlib import Path

COLORS = {
    "high": (1.0, 0.25, 0.18),
    "medium": (1.0, 0.62, 0.12),
    "low": (0.22, 0.62, 0.34),
}


def to_annotated_pdf(audit, pdf_bytes: bytes) -> bytes:
    try:
        import pymupdf
    except ImportError:
        try:
            import fitz as pymupdf
        except ImportError as error:
            raise RuntimeError("Install PyMuPDF to export annotated PDFs.") from error
    document = pymupdf.open(stream=pdf_bytes, filetype="pdf")
    for result in audit.flagged:
        if not result.clause.page:
            continue
        page_index = result.clause.page - 1
        if page_index < 0 or page_index >= len(document):
            continue
        page = document[page_index]
        phrases = [trigger.text.strip() for trigger in result.triggers if trigger.text.strip()]
        phrases.append(result.clause.text.strip())
        seen: set[str] = set()
        for phrase in phrases:
            key = " ".join(phrase.split())[:120]
            if not key or key in seen:
                continue
            seen.add(key)
            rects = page.search_for(key[:120])
            for rect in rects[:3]:
                annotation = page.add_highlight_annot(rect)
                annotation.set_colors(stroke=COLORS.get(result.risk_level, COLORS["low"]))
                annotation.set_info(
                    title="ClauseLens",
                    content=f"{result.category_name}: {result.explanation}"[:2000],
                )
                annotation.update()
    output = document.tobytes(garbage=4, deflate=True)
    document.close()
    return output


def output_name(audit) -> str:
    stem = Path(audit.source_name).stem or "document"
    return f"{stem}_clauselens_annotated.pdf"
