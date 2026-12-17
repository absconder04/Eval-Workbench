"""Blind labelling (D24): a second person labels emails without seeing our labels.

make_blind_rows() -> rows with id and text only (no label, no category), shuffled.
compare_labels()  -> how often the second person agrees with the labels in the test set.

The CSV is written with a "BOM" (utf-8-sig), a hidden marker that makes Excel and
Numbers show Arabic, Urdu and accents correctly instead of garbled characters.
"""

import csv
import io
import random

from workbench.scorers import normalise

LABELS = ("billing", "bug", "feature_request")
SEED = 24  # fixed, so the shuffled order is the same every time the file is made


def make_blind_rows(cases, seed=SEED):
    """Return [{'id', 'input', 'label': ''}], shuffled.

    The order is shuffled and the category is left out on purpose: the cases are
    grouped by category in the JSON, and a category name such as 'keyword_trap'
    would hint that the obvious answer is wrong.
    """
    rows = [{"id": c["id"], "input": c["input"], "label": ""} for c in cases]
    random.Random(seed).shuffle(rows)
    return rows


def write_blind_csv(rows, path):
    with open(path, "w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=["id", "input", "label"])
        writer.writeheader()
        writer.writerows(rows)


def read_labels_csv(path):
    """Read a filled-in CSV and return {id: label as written}.

    Spreadsheet apps in some countries save with ';' instead of ',', so the
    separator is read from the header row ('id,input,label' or 'id;input;label').
    We don't use csv.Sniffer: it guesses from the email texts too, and quote marks
    inside an email made it guess wrong.
    """
    try:
        with open(path, encoding="utf-8-sig", newline="") as f:
            text = f.read()
    except UnicodeDecodeError:
        raise ValueError(
            f"{path}: the file isn't saved as UTF-8, so accented, Arabic and Urdu letters "
            "would be garbled. In Excel use File > Save As > 'CSV UTF-8'; in Numbers, "
            "File > Export To > CSV with Text Encoding 'Unicode (UTF-8)'."
        ) from None

    header = text.splitlines()[0] if text else ""
    delimiter = max([",", ";", "\t"], key=header.count)  # whichever appears most in the header
    reader = csv.DictReader(io.StringIO(text), delimiter=delimiter)

    if not reader.fieldnames or "id" not in reader.fieldnames or "label" not in reader.fieldnames:
        raise ValueError(f"{path}: the first row must have the column names 'id' and 'label'.")
    return {row["id"].strip(): (row["label"] or "") for row in reader if (row["id"] or "").strip()}


def clean_label(raw):
    """'Feature Request.' -> 'feature_request'. Same idea as the exact_match scorer."""
    return normalise(raw).replace("-", "_").replace(" ", "_")


def compare_labels(cases, their_labels):
    """Compare the second person's labels with the test set's 'expected' labels.

    Returns a dict:
      total, agreed, agreement (0-1),
      disagreements: [{id, category, ours, theirs, input}],
      problems: [text]   (missing ids, blank or unknown labels, ids not in the set)
    Problem rows are left out of the agreement figure.
    """
    problems = []
    disagreements = []
    agreed = 0
    total = 0

    known_ids = {c["id"] for c in cases}
    for extra in sorted(set(their_labels) - known_ids):
        problems.append(f"{extra}: this id is not one of the emails being labelled")

    for case in cases:
        if case["id"] not in their_labels:
            problems.append(f"{case['id']}: missing from the file")
            continue
        theirs = clean_label(their_labels[case["id"]])
        if not theirs:
            problems.append(f"{case['id']}: no label filled in")
            continue
        if theirs not in LABELS:
            problems.append(f"{case['id']}: unknown label {their_labels[case['id']]!r}")
            continue

        total += 1
        if theirs == case["expected"]:
            agreed += 1
        else:
            disagreements.append({
                "id": case["id"],
                "category": case["category"],
                "ours": case["expected"],
                "theirs": theirs,
                "input": case["input"],
            })

    return {
        "total": total,
        "agreed": agreed,
        "agreement": agreed / total if total else 0.0,
        "disagreements": disagreements,
        "problems": problems,
    }
