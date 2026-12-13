"""How a topic name the AI writes becomes the one stored, so "Счета " and "счета" are one topic."""

TOPIC_MAX_LENGTH = 40


def normalize_topic(name: str) -> str:
    """Lower case, single spaces. Raises ValueError for an empty or too long name."""
    topic = " ".join(name.split()).lower()
    if not topic or len(topic) > TOPIC_MAX_LENGTH:
        raise ValueError(f"a topic must have 1 to {TOPIC_MAX_LENGTH} characters")
    return topic
