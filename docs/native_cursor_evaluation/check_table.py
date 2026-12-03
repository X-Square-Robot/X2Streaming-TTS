"""Check the published comparison rows against the aggregate evaluation export."""
import json
from pathlib import Path

root = Path(__file__).resolve().parent
metrics = json.loads((root / "metrics.json").read_text())
table = (root / "README.md").read_text().splitlines()
for text, prefix, summary in [
    ("Complete", "fulltext", "fulltext_summary"),
    ("Incremental", "live", "online_summary"),
]:
    references = [("Mandarin", "mms-unshifted_zh")]
    if text == "Incremental":
        references.append(("English-word anchors", "wav2vec2-english_english"))
    for label, reference in references:
        for clock, key in [("Original", "raw"), ("Calibrated", "calibrated")]:
            rows = [
                metrics[summary][f"{prefix}_{method}"][reference][key]
                for method in ("native", "b1", "b3", "shallow")
            ]
            counts = {row["n"] for row in rows}
            assert len(counts) == 1
            values = [f'{row["char_mae"]:.3f}' for row in rows]
            fields = [text, f"{label}, {counts.pop()}", clock, *values]
            expected = "| " + " | ".join(fields) + " |"
            assert expected in table, expected
print("Verified all six comparison rows.")
