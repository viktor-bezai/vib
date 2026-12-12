def normalize_username(raw: str) -> str:
    """A Telegram username as we store it: no @, lower case. Telegram usernames ignore case."""
    return raw.strip().lstrip("@").lower()
