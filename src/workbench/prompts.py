"""Save prompt templates as permanent, numbered versions."""

from workbench.hashing import content_id

PLACEHOLDER = "{input}"  # where the test case's text (the email) goes


def save_prompt_version(conn, name, template):
    """Store a prompt template. Saving the same template twice is safe.

    Returns a dict: prompt_id, name, version, content_hash, already_existed.
    """
    # Check first, save later (same idea as import_testset).
    if not isinstance(name, str) or not name.strip():
        raise ValueError("The prompt name must not be empty.")
    if not isinstance(template, str) or not template.strip():
        raise ValueError("The prompt template must not be empty.")
    if PLACEHOLDER not in template:
        raise ValueError(
            f"The prompt template must contain {PLACEHOLDER}, which marks where the email goes."
        )

    content_hash = content_id(template)

    # Same template saved before? Return it and insert nothing.
    existing = conn.execute(
        "SELECT id, name, version FROM prompts WHERE content_hash = ?", (content_hash,)
    ).fetchone()
    if existing:
        return {
            "prompt_id": existing["id"],
            "name": existing["name"],
            "version": existing["version"],
            "content_hash": content_hash,
            "already_existed": True,
        }

    with conn:  # one transaction: read the next version number and insert together
        version = conn.execute(
            "SELECT COALESCE(MAX(version), 0) + 1 FROM prompts WHERE name = ?", (name,)
        ).fetchone()[0]
        cursor = conn.execute(
            "INSERT INTO prompts (name, version, template, content_hash) VALUES (?, ?, ?, ?)",
            (name, version, template, content_hash),
        )

    return {
        "prompt_id": cursor.lastrowid,
        "name": name,
        "version": version,
        "content_hash": content_hash,
        "already_existed": False,
    }
