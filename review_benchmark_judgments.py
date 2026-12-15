
from benchmark.judgment_manager import BenchmarkJudgmentManager

CANDIDATES_PATH = "benchmark/reports/candidates.json"
JUDGMENTS_PATH = "benchmark/reports/judgments.json"


def main() -> None:
    try:
        manager = BenchmarkJudgmentManager(
            candidates_path=CANDIDATES_PATH,
            judgments_path=JUDGMENTS_PATH,
        )

        manager.show_summary()
        manager.review()
        manager.show_summary()

    except FileNotFoundError as exc:
        print(f"\nFile error: {exc}")

    except (ValueError, TypeError) as exc:
        print(f"\nInvalid benchmark data: {exc}")

    except KeyboardInterrupt:
        print("\nReview interrupted. Saved judgments remain available.")


if __name__ == "__main__":
    main()
