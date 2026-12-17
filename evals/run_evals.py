"""CLI entrypoint for SocialMind offline regression evaluation suite."""

from __future__ import annotations

from socialmind.evaluation.runner import run_eval_suite


def main() -> int:
    report = run_eval_suite("evals/cases.json")
    print(report.to_summary_text())
    return 0 if report.passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
