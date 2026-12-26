"""Reproduce counts from the preliminary review. No inference or network calls."""

import json
from collections import Counter
from pathlib import Path


def read(name):
    with Path(__file__).with_name(name + ".jsonl").open(encoding="utf-8") as stream:
        for line in stream:
            yield json.loads(line)


def report():
    inputs = {row["case_id"]: row["variants"] for row in read("inputs")}
    counts = Counter()
    for row in read("observations"):
        group = row["group"]
        views = row["variants"]
        variants = inputs.pop(row["case_id"])
        for data, view in zip(variants, views, strict=True):
            assert data["view"] == view["view"]
            assert not {"reference", "judgements"} & data["input"].keys()
            counts["views"] += 1
        if group == "matched":
            assert views[2]["reference"] == "N" and views[3]["reference"] == "C"
            counts["paired cases"] += 1
            if all(v["judgements"] == [v["reference"] + "H"] * 2 for v in views[2:]):
                counts["both variants correct with high agreement"] += 1
        if row["case_id"].startswith("P") and views[-1]["reference"] == "N":
            counts["constructed notices"] += 1
            for view in views:
                counts["both correct, high confidence, " + view["view"]] += int(
                    view["judgements"] == ["NH", "NH"]
                )
    assert not inputs
    return counts


if __name__ == "__main__":
    for key, value in sorted(report().items()):
        print(f"{key}: {value}")
