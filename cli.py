import argparse
import json
from pathlib import Path

from src.ingestion import read_source_detailed
from src.pipeline import Auditor
from src.storage import export_feedback_jsonl, init_db


def main() -> None:
    parser = argparse.ArgumentParser(description="ClauseLens CLI for local batch screening.")
    subparsers = parser.add_subparsers(dest="command", required=True)

    audit_parser = subparsers.add_parser("audit", help="Audit one text or PDF file.")
    audit_parser.add_argument("path")
    audit_parser.add_argument("--engine", default="rules")
    audit_parser.add_argument("--broad", action="store_true")
    audit_parser.add_argument("--json", action="store_true")

    batch_parser = subparsers.add_parser("batch", help="Audit every supported file in a folder.")
    batch_parser.add_argument("folder")
    batch_parser.add_argument("--engine", default="rules")
    batch_parser.add_argument("--broad", action="store_true")

    subparsers.add_parser("feedback", help="Export reviewed feedback as JSONL.")

    args = parser.parse_args()

    if args.command == "feedback":
        init_db()
        payload = export_feedback_jsonl()
        output = Path("artifacts/feedback.jsonl")
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_bytes(payload)
        print(f"Exported {len(payload)} bytes to {output}")
        return

    if args.command == "batch":
        folder = Path(args.folder)
        rows = []
        for path in sorted(folder.iterdir()):
            if path.suffix.lower() not in {".pdf", ".txt", ".md"} or not path.is_file():
                continue
            text, _ = read_source_detailed(path.read_bytes(), path.name)
            audit = Auditor(engine=args.engine, broad=args.broad).audit_text(text, path.name, source_kind="file")
            rows.append((path.name, len(audit.results), len(audit.flagged), audit.score_display))
        for row in rows:
            print(f"{row[0]}\tclauses={row[1]}\tflags={row[2]}\tsafety={row[3]}")
        return

    path = Path(args.path)
    text, notes = read_source_detailed(path.read_bytes(), path.name)
    audit = Auditor(engine=args.engine, broad=args.broad).audit_text(text, path.name, notes, source_kind="file")
    if args.json:
        print(json.dumps(audit.to_dict(), indent=2, ensure_ascii=False))
        return
    print(f"Source: {audit.source_name}")
    print(f"Clauses: {len(audit.results)}")
    print(f"Flags: {len(audit.flagged)}")
    print(f"Needs review: {audit.needs_review_count}")
    print(f"Safety: {audit.score_display}")
    for result in audit.flagged[:10]:
        page = result.clause.page or "n/a"
        print(f"- {result.clause.id} p.{page} {result.category_name} risk={result.risk_score}")


if __name__ == "__main__":
    main()
