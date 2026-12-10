"""Does an answer state something that needs a source?

Deliberately simple and erring towards "yes": every sentence is a factual claim unless it is a
question or conversational filler. A sentence containing a number is always a claim.
"""

import re

_FILLER = re.compile(
    r"^(?:please (?:contact|ask|check|let|feel)|let me know|i hope|hope this|"
    r"i(?: am|'m) (?:not sure|happy|glad)|thank|hello\b|hi\b)",
    re.IGNORECASE,
)


def has_factual_claim(answer: str) -> bool:
    """True when at least one sentence of ``answer`` asserts something."""
    for sentence in re.split(r"(?<=[.!?])\s+|\n+", answer):
        sentence = sentence.strip(" \t-*•")
        if not re.search(r"[A-Za-z0-9]", sentence):
            continue
        if re.search(r"\d", sentence):
            return True
        if not sentence.endswith("?") and not _FILLER.match(sentence):
            return True
    return False
