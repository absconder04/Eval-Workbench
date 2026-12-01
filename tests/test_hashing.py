from workbench.hashing import content_id


def test_same_input_gives_same_id():
    prompt = {"name": "classifier", "template": "Classify this email: {input}"}
    assert content_id(prompt) == content_id(prompt)


def test_one_changed_letter_gives_different_id():
    assert content_id("Classify this email") != content_id("Classify this emai1")


def test_key_order_does_not_matter():
    a = {"name": "classifier", "version": 1}
    b = {"version": 1, "name": "classifier"}  # same keys, different order
    assert content_id(a) == content_id(b)


def test_id_is_12_characters_long():
    assert len(content_id({"anything": "at all"})) == 12
