
import json
from pathlib import Path
from typing import Any

from benchmark.human_judgment_evaluator import (
    HumanJudgmentBenchmarkEvaluator,
)

CANDIDATES_PATH = Path("benchmark/reports/candidates.json")
JUDGMENTS_PATH = Path("benchmark/reports/judgments.json")
REPORT_PATH = Path(
    "benchmark/reports/human_judgment_benchmark.json"
)


def load_json(path: Path) -> dict[str, Any]:
    """Load and validate a JSON object."""

    if not path.exists():
        raise FileNotFoundError(f"File not found: {path}")

    with path.open("r", encoding="utf-8") as file:
        data = json.load(file)

    if not isinstance(data, dict):
        raise ValueError(f"Expected a JSON object in {path}")

    return data


def main() -> None:
    print("\nLoading benchmark data...")

    candidates = load_json(CANDIDATES_PATH)
    judgments = load_json(JUDGMENTS_PATH)

    evaluator = HumanJudgmentBenchmarkEvaluator(top_k=10)

    report = evaluator.evaluate(
        candidates=candidates,
        judgments=judgments,
    )

    summary = report["summary"]

    print("\n" + "=" * 65)
    print("TAMOSEARCH HUMAN-JUDGMENT BENCHMARK")
    print("=" * 65)

    print(f"Total queries:          {summary['total_queries']}")
    print(f"Evaluated queries:      {summary['evaluated_queries']}")
    print(
        f"Partially reviewed:     "
        f"{summary['partially_reviewed_queries']}"
    )
    print(f"Unreviewed:             {summary['unreviewed_queries']}")
    print(f"No candidates:          {summary['no_candidate_queries']}")

    print("\nAGGREGATE METRICS")
    print("-" * 65)

    for metric, value in summary["metric_averages"].items():
        formatted = (
            f"{value:.4f}"
            if value is not None
            else "Not available"
        )
        print(f"{metric:<25} {formatted}")

    print("\nQUERY EVALUATION STATUS")
    print("-" * 65)

    for query in report["queries"]:
        print(
            f"[{query['status'].upper()}] "
            f"{query['category']} / {query['query']}"
        )

        if query["metrics"] is not None:
            metrics = query["metrics"]
            print(
                f"  P@10={metrics['precision_at_k']:.4f} "
                f"R@10={metrics['recall_at_k']:.4f} "
                f"F1={metrics['f1_at_k']:.4f} "
                f"MRR={metrics['reciprocal_rank']:.4f} "
                f"NDCG@10={metrics['ndcg_at_k']:.4f}"
            )

    if report["errors"]:
        print("\nVALIDATION ERRORS")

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

    print(f"\nReport saved to: {REPORT_PATH}")
    print("=" * 65)

    if not report["valid"]:
        raise SystemExit(1)


if __name__ == "__main__":
    try:
        main()
    except (FileNotFoundError, ValueError, json.JSONDecodeError) as exc:
        print(f"\nBenchmark failed: {exc}")
        raise SystemExit(1) from exc
