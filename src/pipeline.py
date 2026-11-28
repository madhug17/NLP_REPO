from .classifier import PredatoryClauseClassifier
from .context import AuditContext
from .ingestion import clean_text, read_source_detailed, split_clauses
from .registry import describe as describe_versions
from .risk import overall_safety_score
from .schema import AuditResult, TriggerSpan


class Auditor:
    def __init__(
        self,
        engine: str = "auto",
        baseline_path: str | None = None,
        transformer_path: str | None = None,
        broad: bool = False,
        context: AuditContext | dict | None = None,
        language: str = "English",
    ):
        self.context = AuditContext.from_dict(context)
        self.classifier = PredatoryClauseClassifier(
            engine=engine,
            baseline_path=baseline_path,
            transformer_path=transformer_path,
            broad=broad,
            language=language or self.context.language,
            context=self.context,
        )

    @property
    def engine(self) -> str:
        return self.classifier.active_engine

    def audit_source(self, source, name: str = "pasted text", progress=None) -> AuditResult:
        text, notes = read_source_detailed(source, name, progress=progress)
        return self.audit_text(text, name, notes, source_kind="file")

    def audit_text(
        self,
        text: str,
        name: str = "pasted text",
        notes: str = "",
        source_kind: str = "text",
    ) -> AuditResult:
        clauses = split_clauses(text)
        results = []
        for clause in clauses:
            result = self.classifier.predict_clause(clause)
            self._add_attention_triggers(result)
            results.append(result)
        self._enrich_results(results)
        return AuditResult(
            source_name=name,
            raw_text=text,
            clean_text=clean_text(text),
            results=results,
            safety_score=overall_safety_score(results, self.context),
            engine=self.engine,
            notes=notes,
            context=self.context.to_dict(),
            model_versions=describe_versions(
                self.classifier.baseline_path,
                self.classifier.transformer_path,
                self.engine,
            ),
            source_kind=source_kind,
        )

    def _enrich_results(self, results) -> None:
        from .citations import citations_for
        from .remediation import redline_for

        for result in results:
            if not result.flagged:
                continue
            result.redline = redline_for(result.category, result.clause.text, self.context)
            result.citations = citations_for(result.category, self.context.jurisdiction)

    def _add_attention_triggers(self, result) -> None:
        transformer = self.classifier.transformer
        if transformer is None or not result.flagged:
            return
        if len(result.triggers) >= 4:
            return
        existing = {(trigger.start, trigger.end) for trigger in result.triggers}
        for item in transformer.attribute(result.clause.text):
            if (item.start, item.end) in existing:
                continue
            result.triggers.append(
                TriggerSpan(
                    text=item.text,
                    start=item.start,
                    end=item.end,
                    category=result.category,
                    weight=item.score,
                    reason="Final-layer attention highlighted this phrase.",
                )
            )
            existing.add((item.start, item.end))
