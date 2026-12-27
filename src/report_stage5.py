"""Generate the Stage 5 report from the frozen analysis output."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from src.common import start_script


OUT = Path("outputs/v2/stage5/STAGE5_REPORT.md")
SUMMARY = Path("outputs/v2/stage5/analysis/stage5_summary.json")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", default=str(OUT))
    args = parser.parse_args(argv)
    start_script("report_stage5")
    if not SUMMARY.exists():
        raise RuntimeError(f"{SUMMARY} missing; run python -m src.analyze_stage5")
    summary = json.loads(SUMMARY.read_text(encoding="utf-8"))
    lines = [
        "# Stage 5 confirmatory report",
        "",
        "Generated from `outputs/v2/stage5/`; no values are typed by hand.",
        "",
    ]
    if summary["status"] == "pending":
        lines += [
            "## Status",
            "",
            "Stage 5 data is not generated yet.",
            f"- Task count: {summary['tasks']}",
            f"- Bug count: {summary['bugs']}",
        ]
    else:
        lines += ["## Primary result", ""]
        for row in summary["contrasts"]:
            lines.append(
                f"- `{row['model']}`: difference {row['mean_diff_points']:+.2f} points "
                f"[{row['ci_low']:+.2f}, {row['ci_high']:+.2f}], "
                f"Wilcoxon p={row['wilcoxon_p']:.4f}, "
                f"confirmed={str(row['confirmed']).lower()}."
            )
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"wrote {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
