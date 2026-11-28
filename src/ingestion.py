import io
import re
from pathlib import Path
from typing import BinaryIO, Callable

from .schema import Clause

ProgressCallback = Callable[[float, str], None] | None
MAX_UPLOAD_BYTES = 20 * 1024 * 1024

PAGE_MARKER_RE = re.compile(r"\[\[PAGE\s+(\d+)\]\]")
PAGE_MARKER_LINE = re.compile(r"^\s*\[\[PAGE\s+\d+\]\]\s*$", re.MULTILINE)
SECTION_MARKER = re.compile(
    r"(?im)^[ \t]*(?:(?:section|clause|article|schedule)\s+)?"
    r"(?:\d{1,2}(?:\.\d{1,2}){0,3}|[IVXLCDM]{1,6})\s*[.):]?[ \t]+"
)
HEADING_MARKER = re.compile(r"(?m)^[ \t]*[A-Z][A-Za-z /&'-]{2,60}:[ \t]*$")
PAGE_NUMBER = re.compile(r"(?im)^[ \t]*(?:page\s+)?\d{1,3}(?:\s+of\s+\d{1,3})?[ \t]*$")
SENTENCE_BOUNDARY = re.compile(r"(?<=[.!?])\s+(?=[A-Z0-9(\u201c\"])")
ABBREVIATIONS = ("e.g.", "i.e.", "etc.", "u.s.", "inc.", "ltd.", "no.", "dr.", "mr.")


def read_source(
    source: bytes | str | BinaryIO,
    name: str = "pasted text",
    progress: ProgressCallback = None,
) -> str:
    text, _ = read_source_detailed(source, name, progress=progress)
    return text


def read_source_detailed(
    source: bytes | str | BinaryIO,
    name: str = "pasted text",
    progress: ProgressCallback = None,
) -> tuple[str, str]:
    data = source.read() if hasattr(source, "read") else source
    if isinstance(data, bytes):
        if len(data) > MAX_UPLOAD_BYTES:
            raise ValueError("File is too large. The local safety limit is 20 MB.")
        if name.lower().endswith(".pdf") or data.startswith(b"%PDF"):
            return extract_pdf_text(data, progress=progress)
        return data.decode("utf-8", errors="replace"), ""
    return data, ""


def extract_pdf_text(data: bytes, ocr: str = "auto", progress: ProgressCallback = None) -> tuple[str, str]:
    try:
        import pymupdf
    except ImportError:
        try:
            import fitz as pymupdf
        except ImportError as error:
            raise RuntimeError("Install PyMuPDF to analyze PDF files.") from error
    document = pymupdf.open(stream=data, filetype="pdf")
    page_count = len(document)
    raw_pages = [_page_text(page) for page in document]
    needs_ocr = any(len(text.strip()) < 20 for text in raw_pages)
    ocr_ready = _ocr_available() if needs_ocr and ocr in {"auto", "force"} else False
    pages = []
    used_ocr = False
    ocr_confidences: list[float] = []
    for index, (page, text) in enumerate(zip(document, raw_pages), start=1):
        if len(text.strip()) < 20 and ocr in {"auto", "force"} and ocr_ready:
            ocr_text, confidence = _ocr_page(page, pymupdf)
            if ocr_text.strip():
                text = ocr_text
                used_ocr = True
                if confidence is not None:
                    ocr_confidences.append(confidence)
        pages.append(f"\n[[PAGE {index}]]\n{text}")
        if progress:
            progress(index / max(1, page_count), f"Reading page {index} of {page_count}")
    document.close()
    notes = []
    if used_ocr:
        confidence_note = ""
        if ocr_confidences:
            average = sum(ocr_confidences) / len(ocr_confidences)
            confidence_note = f" Average OCR confidence was {average:.0%}."
        notes.append(f"OCR was used for at least one page. OCR text can contain recognition errors.{confidence_note}")
    elif needs_ocr and not ocr_ready:
        notes.append("This PDF may be scanned. Install pytesseract and the Tesseract binary to enable OCR.")
    if page_count > 1:
        notes.append("Blocks were read in page order; complex tables may need manual review.")
    return "".join(pages), " ".join(notes)


def _page_text(page) -> str:
    try:
        blocks = page.get_text("blocks", sort=True)
        chunks = [str(block[4]) for block in blocks if len(block) > 6 and int(block[6]) == 0]
        if chunks:
            return "\n".join(chunks)
    except Exception:
        pass
    return page.get_text("text")


def _ocr_available() -> bool:
    try:
        import pytesseract

        pytesseract.get_tesseract_version()
        return True
    except Exception:
        return False


def _ocr_page(page, pymupdf) -> tuple[str, float | None]:
    try:
        from PIL import Image
        import pytesseract

        pixmap = page.get_pixmap(matrix=pymupdf.Matrix(2, 2), alpha=False)
        image = Image.open(io.BytesIO(pixmap.tobytes("png")))
        try:
            data = pytesseract.image_to_data(image, output_type=pytesseract.Output.DICT)
            confidences = [
                float(value)
                for value in data.get("conf", [])
                if str(value).replace(".", "", 1).isdigit() and float(value) > 0
            ]
            average = sum(confidences) / len(confidences) / 100 if confidences else None
        except Exception:
            average = None
        return pytesseract.image_to_string(image), average
    except Exception:
        return "", None


def clean_text(text: str, keep_pages: bool = False) -> str:
    text = text.replace("\r\n", "\n").replace("\r", "\n").replace("\f", "\n")
    text = PAGE_MARKER_RE.sub(lambda match: f"\n\n[[PAGE {match.group(1)}]]\n\n", text)
    text = (
        text.replace("\u2018", "'")
        .replace("\u2019", "'")
        .replace("\u201c", '"')
        .replace("\u201d", '"')
        .replace("\u2013", "-")
        .replace("\u2014", "-")
        .replace("\u00a0", " ")
    )
    lines = [line.rstrip() for line in text.split("\n")]
    counts: dict[str, int] = {}
    for line in lines:
        stripped = line.strip()
        if PAGE_MARKER_RE.fullmatch(stripped):
            continue
        if 3 <= len(stripped) <= 90 and not SECTION_MARKER.match(stripped):
            counts[stripped] = counts.get(stripped, 0) + 1
    kept = []
    for line in lines:
        stripped = line.strip()
        marker = PAGE_MARKER_RE.fullmatch(stripped)
        if marker:
            kept.append(f"[[PAGE {marker.group(1)}]]")
            continue
        if PAGE_NUMBER.fullmatch(stripped):
            continue
        if counts.get(stripped, 0) >= 3 and len(stripped) <= 90:
            continue
        kept.append(line)
    text = "\n".join(kept)
    text = re.sub(r"(\w)-\n(\w)", r"\1\2", text)
    text = re.sub(r"[ \t]+\n", "\n", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    paragraphs = []
    for paragraph in text.split("\n\n"):
        if PAGE_MARKER_RE.fullmatch(paragraph.strip()):
            paragraphs.append(paragraph.strip())
            continue
        paragraph = re.sub(r"(?<!\n)\n(?!\n)", " ", paragraph)
        paragraph = re.sub(r"[ \t]{2,}", " ", paragraph).strip()
        if paragraph:
            paragraphs.append(paragraph)
    result = "\n\n".join(paragraphs)
    if not keep_pages:
        result = PAGE_MARKER_RE.sub("", result)
        result = re.sub(r"\n{3,}", "\n\n", result).strip()
    return result


def split_clauses(text: str) -> list[Clause]:
    cleaned = clean_text(text, keep_pages=True)
    if not cleaned.strip():
        return []
    markers = list(PAGE_MARKER_RE.finditer(cleaned))
    segments: list[tuple[int, int, int | None]] = []
    if not markers:
        segments.append((0, len(cleaned), None))
    else:
        if markers[0].start() > 0:
            segments.append((0, markers[0].start(), None))
        for index, marker in enumerate(markers):
            end = markers[index + 1].start() if index + 1 < len(markers) else len(cleaned)
            segments.append((marker.end(), end, int(marker.group(1))))
    clauses: list[Clause] = []
    next_id = 1
    for start, end, page in segments:
        segment_clauses = _split_segment(cleaned[start:end], start, page, next_id)
        clauses.extend(segment_clauses)
        next_id += len(segment_clauses)
    return clauses


def _split_segment(segment: str, offset: int, page: int | None, start_id: int) -> list[Clause]:
    if not segment.strip():
        return []
    markers = list(SECTION_MARKER.finditer(segment)) + list(HEADING_MARKER.finditer(segment))
    markers.sort(key=lambda match: match.start())
    boundaries = []
    last_start = -1
    for marker in markers:
        if marker.start() == last_start:
            continue
        last_start = marker.start()
        boundaries.append((marker.start(), marker.group(0).strip()))
    if boundaries and boundaries[0][0] > 80:
        boundaries.insert(0, (0, ""))
    if not boundaries:
        boundaries = [(0, "")]
    chunks = []
    for index, (start, section) in enumerate(boundaries):
        end = boundaries[index + 1][0] if index + 1 < len(boundaries) else len(segment)
        chunk = segment[start:end].strip()
        if chunk:
            chunks.append((chunk, section))
    sentences: list[tuple[str, str]] = []
    for chunk, section in chunks:
        for sentence in split_sentences(chunk):
            stripped = sentence.strip()
            if stripped:
                sentences.append((stripped, section))
    merged = merge_short_sentences(sentences)
    clauses = []
    cursor = 0
    for index, (sentence, section) in enumerate(merged, start=start_id):
        position = segment.find(sentence, cursor)
        if position < 0:
            position = cursor
        end = position + len(sentence)
        cursor = max(cursor, end)
        clauses.append(
            Clause(
                id=f"C{index:03d}",
                text=sentence,
                section=section,
                start_char=offset + position,
                end_char=offset + end,
                page=page,
            )
        )
    return clauses


def split_sentences(chunk: str) -> list[str]:
    protected = chunk
    for abbreviation in ABBREVIATIONS:
        protected = protected.replace(abbreviation, abbreviation.replace(".", "<dot>"))
    parts = SENTENCE_BOUNDARY.split(protected)
    return [part.replace("<dot>", ".").strip() for part in parts if part.strip()]


def merge_short_sentences(sentences: list[tuple[str, str]]) -> list[tuple[str, str]]:
    merged: list[tuple[str, str]] = []
    index = 0
    while index < len(sentences):
        text, section = sentences[index]
        while (
            len(text) < 55
            and index + 1 < len(sentences)
            and sentences[index + 1][1] == section
            and not SENTENCE_BOUNDARY.search(text[-1:] + " ")
        ):
            index += 1
            text = f"{text} {sentences[index][0]}"
        merged.append((text, section))
        index += 1
    return merged


def source_label(name: str) -> str:
    return Path(name).name if name else "pasted text"
