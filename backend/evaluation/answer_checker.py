"""Deterministic key-fact checker for generated answers.

A required fact is written as ``"alt one|alt two"``: it is present when any alternative
is found. An answer passes when every required fact is present. Matching is insensitive
to case, hyphens, punctuation, currency symbols, percent signs and thousands separators,
so ``Office-First`` matches ``OfficeFirst`` and ``$1,500`` matches ``1500``.
"""

import re
from typing import List, Sequence

REFUSAL_SENTENCE = "I cannot answer based on internal documentation."

_THOUSANDS = re.compile(r"(?<=\d),(?=\d{3}\b)")
_NON_WORD = re.compile(r"[^a-z0-9.]+")


def normalize(text: str) -> List[str]:
    """Lowercase, strip currency/percent symbols and thousands commas, return word tokens.

    Decimal points inside numbers are kept (``2.0`` stays one token); other punctuation
    and hyphens become token boundaries.
    """
    lowered = text.lower().replace("‑", "-").replace("–", "-").replace("—", "-")
    lowered = _THOUSANDS.sub("", lowered)
    lowered = re.sub(r"(?<!\d)\.|\.(?!\d)", " ", lowered)  # drop sentence dots, keep 2.0
    return [token for token in _NON_WORD.split(lowered) if token]


def contains_fact(answer: str, fact: str) -> bool:
    """True when ``fact`` (or any ``|``-separated alternative) appears in ``answer``.

    Facts must match whole tokens (``8`` does not match ``18``, ``eight`` does not match
    ``weighted``). Multi-word alphabetic facts also match when words were fused or split
    differently (``office-first`` vs ``OfficeFirst``).
    """
    answer_tokens = normalize(answer)
    squashed = "".join(answer_tokens)
    for alternative in fact.split("|"):
        fact_tokens = normalize(alternative)
        if not fact_tokens:
            continue
        width = len(fact_tokens)
        if any(answer_tokens[i : i + width] == fact_tokens for i in range(len(answer_tokens) - width + 1)):
            return True
        joined = "".join(fact_tokens)
        # Fused/split words ("office-first" vs "OfficeFirst") only for multi-word facts, so a
        # short word such as "eight" cannot match inside "weighted".
        if width >= 2 and joined.isalpha() and joined in squashed:
            return True
    return False


def check_answer(answer: str, required_facts: Sequence[str]) -> bool:
    """Pass when every required fact is present and the answer is not a mixed refusal.

    An answer that contains the refusal sentence next to other text contradicts itself and
    fails, as does an empty fact list (nothing to check against).
    """
    if not required_facts:
        return False
    if REFUSAL_SENTENCE.lower() in answer.lower():
        return False
    return all(contains_fact(answer, fact) for fact in required_facts)
