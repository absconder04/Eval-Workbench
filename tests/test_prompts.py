import pytest

from workbench.db import connect, init_db
from workbench.prompts import save_prompt_version

TEMPLATE = "Classify this support email as billing, bug or feature_request.\n\nEmail: {input}"


@pytest.fixture
def conn():
    conn = connect(":memory:")
    init_db(conn)
    return conn


def count_prompts(conn):
    return conn.execute("SELECT COUNT(*) FROM prompts").fetchone()[0]


def test_first_save_is_version_1(conn):
    result = save_prompt_version(conn, "classifier", TEMPLATE)
    assert result["version"] == 1
    assert result["already_existed"] is False
    assert len(result["content_hash"]) == 12
    assert count_prompts(conn) == 1


def test_saving_same_template_twice_does_not_duplicate(conn):
    first = save_prompt_version(conn, "classifier", TEMPLATE)
    second = save_prompt_version(conn, "classifier", TEMPLATE)
    assert second["prompt_id"] == first["prompt_id"]
    assert second["already_existed"] is True
    assert count_prompts(conn) == 1


def test_changing_one_word_gives_version_2(conn):
    first = save_prompt_version(conn, "classifier", TEMPLATE)
    second = save_prompt_version(conn, "classifier", TEMPLATE.replace("Classify", "Label"))
    assert second["prompt_id"] != first["prompt_id"]
    assert second["version"] == 2


def test_versions_are_counted_per_name(conn):
    save_prompt_version(conn, "classifier", TEMPLATE)
    other = save_prompt_version(conn, "polite-reply", "Write a polite reply to: {input}")
    assert other["version"] == 1


def test_template_without_placeholder_raises(conn):
    with pytest.raises(ValueError, match=r"\{input\}"):
        save_prompt_version(conn, "classifier", "Classify this email.")
    assert count_prompts(conn) == 0


def test_empty_name_raises(conn):
    with pytest.raises(ValueError, match="name"):
        save_prompt_version(conn, "  ", TEMPLATE)
