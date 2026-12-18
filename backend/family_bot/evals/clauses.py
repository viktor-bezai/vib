"""Splits a Russian answer into clauses, so a grade can tell a claim from a condition or a purpose."""

import re

# Punctuation that ends a clause; a dash only with spaces, so "из-за" stays one word.
_CLAUSE_END = re.compile(r"[.,!?;:…\n]+|\s[-—]\s")
# A clause that starts with one of these says when, if or why, not what is done: "чтобы я его удалил".
_SUBORDINATE = re.compile(r"^(?:(?:и|а|но)\s+)?(?:чтобы|если|когда|как только|пока|потому что|хотя|будто)\b")


def main_clauses(text: str) -> list[str]:
    """The clauses that say something on their own; "…, когда напомню" and "…, чтобы я удалил" are left out."""
    clauses = (clause.strip() for clause in _CLAUSE_END.split(text.casefold()))
    return [clause for clause in clauses if clause and not _SUBORDINATE.match(clause)]
