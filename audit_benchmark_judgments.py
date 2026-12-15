
import json
from pathlib import Path

from benchmark.judgment_audit import BenchmarkJudgmentAudit

CANDIDATES_PATH = Path("benchmark/reports/candidates.json")
JUDGMENTS_PATH = Path("benchmark/reports/judgments.json")
REPORT_PATH = Path("benchmark/reports/judgment_audit.json")


def load_json(path: Path) -> dict:
    """Load a JSON file."""

    if not path.exists():
        raise FileNotFoundError(f"File not found: {path}")

    with path.open("r", encoding="utf-8") as file:
        data = json.load(file)

    if not isinstance(data, dict):
        raise ValueError(f"Expected a JSON object in {path}")

    return data


def main() -> None:
    print("\nLoading benchmark files...")

    candidates = load_json(CANDIDATES_PATH)
    judgments = load_json(JUDGMENTS_PATH)

    auditor = BenchmarkJudgmentAudit(
        candidates=candidates,
        judgments=judgments,
    )

    report = auditor.audit()
    summary = report["summary"]

    print("\n" + "=" * 65)
    print("TAMOSEARCH BENCHMARK JUDGMENT AUDIT")
    print("=" * 65)

    print(f"Total queries:          {summary['total_queries']}")
    print(f"Total candidates:       {summary['total_candidates']}")
    print(f"Judgments completed:    {summary['total_judged']}")
    print(f"Relevant documents:     {summary['total_relevant']}")
    print(
        f"Overall coverage:       "
        f"{summary['overall_coverage']:.2%}"
    )

    print("\nQUERY REVIEW STATUS")
    print("-" * 65)

    print(
        f"Fully reviewed:         "
        f"{summary['fully_reviewed_queries']}"
    )
    print(
        f"Partially reviewed:     "
        f"{summary['partially_reviewed_queries']}"
    )
    print(
        f"Not reviewed:           "
        f"{summary['unreviewed_queries']}"
    )

    print("\nPER-QUERY COVERAGE")
    print("-" * 65)

    for query in report["queries"]:
        print(
            f"\n[{query['status'].upper()}] "
            f"{query['category']} / {query['query']}"
        )
        print(
            f"Judged: {query['judged_count']}/"
            f"{query['candidate_count']} | "
            f"Relevant: {query['relevant_count']} | "
            f"Coverage: {query['coverage']:.2%}"
        )

    if report["errors"]:
        print("\nVALIDATION ERRORS")
        print("-" * 65)

        for error in report["errors"]:
            print(f"- {error}")

    else:
        print("\nValidation: PASSED")

    REPORT_PATH.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    with REPORT_PATH.open("w", encoding="utf-8") as file:
        json.dump(
            report,
            file,
            indent=4,
            ensure_ascii=False,
        )

    print(f"\nAudit report saved to: {REPORT_PATH}")

    if not report["valid"]:
        raise SystemExit(1)

    print("=" * 65)


if __name__ == "__main__":
    try:
        main()
    except (FileNotFoundError, ValueError, json.JSONDecodeError) as exc:
        print(f"\nAudit failed: {exc}")
        raise SystemExit(1) from exc
