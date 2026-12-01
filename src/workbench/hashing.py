"""Content hashing: give any piece of data a short, permanent fingerprint."""

import hashlib
import json


def content_id(obj):
    """Return a 12-character fingerprint of obj.

    The same content always gives the same ID, and any change gives a new one.
    obj can be anything JSON can represent: a dict, list, string, number...
    """
    # 1. Turn obj into text. sort_keys=True puts dict keys in alphabetical
    #    order, so {"a": 1, "b": 2} and {"b": 2, "a": 1} become identical text.
    #    ensure_ascii=False keeps non-English text (Urdu, Arabic...) as-is.
    text = json.dumps(obj, sort_keys=True, ensure_ascii=False)

    # 2. Hash the text. SHA-256 works on bytes, so encode the text as UTF-8 first.
    digest = hashlib.sha256(text.encode("utf-8")).hexdigest()  # 64 hex characters

    # 3. Keep only the first 12 characters: short enough to read, still unique.
    return digest[:12]
