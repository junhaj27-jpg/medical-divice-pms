import csv
import json
from pathlib import Path


def write_report(result, directory):
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=True)
    (directory / "replay-results.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
    fields = sorted({key for row in result["results"] for key in row})
    with (directory / "replay-results.csv").open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields)
        writer.writeheader()
        writer.writerows(result["results"])
    (directory / "replay-report.md").write_text(
        "# 합성 부하 재생 결과\n\n실제 사용자 원문은 기록하지 않았습니다.\n\n```json\n"
        + json.dumps(result["summary"], indent=2)
        + "\n```\n",
        encoding="utf-8",
    )
    return str(directory)
