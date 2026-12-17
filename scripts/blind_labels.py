"""Blind labelling of the new emails in emails_v2 (D24).

Make the file for the second labeller (id + text, no labels):
    uv run python scripts/blind_labels.py make

Compare their filled-in file with our labels:
    uv run python scripts/blind_labels.py compare data/emails_v2_labels_huzaifa.csv
"""

import argparse
import json
import sys
import textwrap
from pathlib import Path

from workbench.blind_labels import compare_labels, make_blind_rows, read_labels_csv, write_blind_csv

PROJECT = Path(__file__).resolve().parent.parent
V1 = PROJECT / "data" / "emails_v1.json"
V2 = PROJECT / "data" / "emails_v2.json"
BLIND = PROJECT / "data" / "emails_v2_blind.csv"


def new_cases():
    """The emails in v2 that are not in v1: the ones that need a second labeller."""
    v1_ids = {c["id"] for c in json.loads(V1.read_text(encoding="utf-8"))}
    return [c for c in json.loads(V2.read_text(encoding="utf-8")) if c["id"] not in v1_ids]


def cmd_make(_args):
    rows = make_blind_rows(new_cases())
    write_blind_csv(rows, BLIND)
    print(f"Wrote {len(rows)} emails to {BLIND.relative_to(PROJECT)} (no labels, shuffled).")
    print("Fill the 'label' column with billing, bug or feature_request, then save under a new name.")


def cmd_compare(args):
    result = compare_labels(new_cases(), read_labels_csv(args.file))

    print(f"Agreement: {result['agreed']}/{result['total']} = {result['agreement']:.0%}")

    if result["problems"]:
        print(f"\nRows not counted: {len(result['problems'])} (fix these and run again):")
        for problem in result["problems"]:
            print(f"  - {problem}")

    if result["disagreements"]:
        print(f"\nDisagreements: {len(result['disagreements'])}")
        for d in result["disagreements"]:
            print(f"\n  {d['id']} ({d['category']}): ours = {d['ours']}, theirs = {d['theirs']}")
            text = " ".join(d["input"].split())  # one line, for a readable preview
            print(textwrap.indent(textwrap.fill(text[:300], 88), "    "))
    elif not result["problems"]:
        print("No disagreements.")


def main():
    # Windows terminals may not show Arabic or Urdu; replace those characters
    # with '?' instead of crashing.
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

    parser = argparse.ArgumentParser(description="Blind labelling for emails_v2 (D24).")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("make", help="write data/emails_v2_blind.csv").set_defaults(run=cmd_make)
    compare = commands.add_parser("compare", help="compare a filled-in CSV with our labels")
    compare.add_argument("file", help="the filled-in CSV")
    compare.set_defaults(run=cmd_compare)

    args = parser.parse_args()
    args.run(args)


if __name__ == "__main__":
    main()
