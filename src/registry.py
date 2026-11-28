from pathlib import Path

from .labels import CATEGORIES

APP_VERSION = "1.0.0"
RULESET_VERSION = "2026.11-r2"
TAXONOMY_VERSION = "16-category-v1"


def describe(baseline_path: str | None = None, transformer_path: str | None = None, engine: str = "auto") -> dict[str, str]:
    versions = {
        "clauselens": APP_VERSION,
        "ruleset": RULESET_VERSION,
        "taxonomy": TAXONOMY_VERSION,
        "engine": engine,
        "categories": str(len(CATEGORIES)),
    }
    if baseline_path and Path(baseline_path).exists():
        versions["baseline"] = Path(baseline_path).name
    if transformer_path and Path(transformer_path).exists():
        versions["transformer"] = Path(transformer_path).name
    return versions
