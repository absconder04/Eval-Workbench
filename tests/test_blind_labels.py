import csv

import pytest

from workbench.blind_labels import (
    clean_label,
    compare_labels,
    make_blind_rows,
    read_labels_csv,
    write_blind_csv,
)

CASES = [
    {"id": "e061", "input": "Charged twice.", "expected": "billing", "category": "keyword_trap"},
    {"id": "e062", "input": "App crashes.", "expected": "bug", "category": "negation"},
    {"id": "e063", "input": "Please add export.", "expected": "feature_request", "category": "noisy"},
    {"id": "e064", "input": "Hola, أريد تغيير\nsecond line", "expected": "billing", "category": "code_switch"},
]


def test_blind_rows_hide_labels_and_categories():
    rows = make_blind_rows(CASES)
    assert sorted(r["id"] for r in rows) == ["e061", "e062", "e063", "e064"]
    for row in rows:
        assert set(row) == {"id", "input", "label"}
        assert row["label"] == ""


def test_blind_order_is_shuffled_but_repeatable():
    first = [r["id"] for r in make_blind_rows(CASES)]
    assert first == [r["id"] for r in make_blind_rows(CASES)]  # same seed, same order
    many = [{**CASES[0], "id": f"e{n:03d}"} for n in range(100)]
    assert [r["id"] for r in make_blind_rows(many)] != [c["id"] for c in many]


def test_csv_round_trip_keeps_non_english_text_and_line_breaks(tmp_path):
    path = tmp_path / "blind.csv"
    write_blind_csv(make_blind_rows(CASES), path)
    assert path.read_bytes().startswith(b"\xef\xbb\xbf")  # the BOM Excel needs
    with open(path, encoding="utf-8-sig", newline="") as f:
        texts = {row["id"]: row["input"] for row in csv.DictReader(f)}
    assert texts["e064"] == "Hola, أريد تغيير\nsecond line"


def test_read_semicolon_csv(tmp_path):
    # Some spreadsheet apps save with ';' between columns.
    path = tmp_path / "filled.csv"
    path.write_text("id;input;label\ne061;Charged twice.;billing\ne062;App crashes.;bug\n", encoding="utf-8")
    assert read_labels_csv(path) == {"e061": "billing", "e062": "bug"}


def test_read_email_with_quotes_and_line_breaks(tmp_path):
    # Regression test: quote marks inside an email (like e096) once made the
    # reader guess the file format wrong and split one email into junk rows.
    cases = [
        {"id": "e096", "input": 'Forwarded:\n"Upload freezes at 99%."\n\n--\nAhmed Raza\nIT Admin', "label": "bug"},
        {"id": "e097", "input": "Please fix invoice #4471, it shows 15 users.", "label": "billing"},
    ]
    path = tmp_path / "filled.csv"
    write_blind_csv(cases, path)
    assert read_labels_csv(path) == {"e096": "bug", "e097": "billing"}


def test_read_csv_not_utf8_gives_clear_error(tmp_path):
    path = tmp_path / "old_excel.csv"
    path.write_bytes("id,input,label\ne107,l'écran,feature_request\n".encode("cp1252"))
    with pytest.raises(ValueError, match="CSV UTF-8"):
        read_labels_csv(path)


def test_read_csv_without_label_column(tmp_path):
    path = tmp_path / "bad.csv"
    path.write_text("id,input\ne061,hi\n", encoding="utf-8")
    with pytest.raises(ValueError, match="label"):
        read_labels_csv(path)


@pytest.mark.parametrize("raw, cleaned", [
    (" Billing. ", "billing"),
    ("Feature Request", "feature_request"),
    ("feature-request", "feature_request"),
    ("BUG", "bug"),
])
def test_clean_label(raw, cleaned):
    assert clean_label(raw) == cleaned


def test_compare_all_agree():
    labels = {"e061": "billing", "e062": "Bug", "e063": "feature request", "e064": "billing"}
    result = compare_labels(CASES, labels)
    assert (result["agreed"], result["total"], result["agreement"]) == (4, 4, 1.0)
    assert result["disagreements"] == [] and result["problems"] == []


def test_compare_lists_disagreements():
    labels = {"e061": "bug", "e062": "bug", "e063": "feature_request", "e064": "billing"}
    result = compare_labels(CASES, labels)
    assert (result["agreed"], result["total"]) == (3, 4)
    [d] = result["disagreements"]
    assert (d["id"], d["category"], d["ours"], d["theirs"]) == ("e061", "keyword_trap", "billing", "bug")


def test_compare_reports_problems_and_leaves_them_out():
    labels = {"e061": "billing", "e062": "", "e063": "praise", "e999": "bug"}  # e064 missing
    result = compare_labels(CASES, labels)
    assert (result["agreed"], result["total"]) == (1, 1)
    problems = " | ".join(result["problems"])
    for expected in ("e062: no label", "e063: unknown label", "e064: missing", "e999: this id is not"):
        assert expected in problems
