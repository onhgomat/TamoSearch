
import json
from pathlib import Path

INPUT_PATH = Path(
    "benchmark/reports/judgment_consistency_audit.json"
)

OUTPUT_PATH = Path(
    "benchmark/reports/clean_benchmark_judgments.json"
)


def main():
    with INPUT_PATH.open("r", encoding="utf-8") as file:
        audit = json.load(file)

    confirmed = audit.get("no_lexical_warning", [])
    uncertain = audit.get("needs_confirmation", [])

    output = {
        "metadata": {
            "total_checked": (
                len(confirmed) + len(uncertain)
            ),
            "confirmed_count": len(confirmed),
            "pending_confirmation_count": len(uncertain),
            "original_judgments_modified": False,
            "uncertain_judgments_excluded": True,
        },
        "confirmed_judgments": confirmed,
        "pending_confirmation": uncertain,
    }

    OUTPUT_PATH.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    with OUTPUT_PATH.open("w", encoding="utf-8") as file:
        json.dump(
            output,
            file,
            indent=4,
            ensure_ascii=False,
        )

    print("\nCLEAN BENCHMARK PREPARATION")
    print("=" * 50)
    print(
        f"Confirmed judgments: "
        f"{len(confirmed)}"
    )
    print(
        f"Pending confirmation: "
        f"{len(uncertain)}"
    )
    print(
        f"Output: {OUTPUT_PATH}"
    )
    print("Original judgments modified: No")
    print("=" * 50)


if __name__ == "__main__":
    main()
