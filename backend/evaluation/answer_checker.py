"""Deterministic key-fact checker for generated answers.

A required fact is written as ``"alt one|alt two"``: it is present when any alternative
is found. Matching is insensitive to case, hyphens, punctuation, currency symbols, percent
signs and thousands separators, so ``Office-First`` matches ``OfficeFirst`` and ``$1,500``
matches ``1500``.

``check_facts`` only asks whether every fact appears. ``check_answer`` is that test *and*
the stricter rules below, so it can never accept an answer ``check_facts`` rejects:

- numbers that only appear in a citation (version, page, section, date) do not count;
- a fact that is negated ("do not receive 24 days") does not count;
- with ``AnswerRules``: a number followed by the wrong unit or attached to the wrong group
  does not count, and listed reversed statements fail the answer.

These are word-pattern rules, not language understanding: they catch the cases they name.
"""

import re
from dataclasses import dataclass
from typing import List, Optional, Sequence, Tuple

REFUSAL_SENTENCE = "I cannot answer based on internal documentation."

_THOUSANDS = re.compile(r"(?<=\d),(?=\d{3}\b)")
_NON_WORD = re.compile(r"[^a-z0-9.]+")


@dataclass(frozen=True)
class FactRule:
    """Extra conditions for one required fact."""

    unit: Optional[str] = None          # day, week, month, year, hour, session or dollar
    right: Tuple[str, ...] = ()         # the group the fact belongs to
    wrong: Tuple[str, ...] = ()         # groups it must not be attached to


@dataclass(frozen=True)
class AnswerRules:
    """Per-question rules: one ``FactRule`` per required fact, plus reversed statements."""

    facts: Tuple[FactRule, ...] = ()
    contradictions: Tuple[str, ...] = ()  # regexes matched against each normalised sentence


_MONTHS = "january|february|march|april|may|june|july|august|september|october|november|december"
# Text that identifies a source rather than stating policy.
_REFERENCES = (
    re.compile(r"policy version\(s\) used:.*", re.I | re.S),
    re.compile(r"\bdocument id\s*:?\s*[A-Z0-9-]+", re.I),
    re.compile(r"\bversion\s*:?\s*\d+(?:\.\d+)+|\bversion\s*:\s*\d+", re.I),
    re.compile(r"\b(?:section|page)s?\s*:?\s*\d+(?:\.\d+)*", re.I),
    re.compile(r"\b\d{4}-\d{2}-\d{2}\b"),
    re.compile(rf"\b(?:{_MONTHS})\s+\d{{1,2}}(?:,?\s+\d{{4}})?", re.I),
)

_NEGATORS = {"not", "no", "never", "neither", "nor"}
# Words that may sit between a negator and the fact it negates ("not be entitled to 24").
_LINKING = set(
    "be been being is are was were do does did will would shall may might can could should must "
    "to the a an any of for receive receives received get gets entitled eligible provided offered "
    "granted given allowed permitted have has accrue accrues carry carried forward over up exactly "
    "paid full contribute contributes require requires required need needs reimbursed at".split()
)
_UNITS = {
    "day": "day", "days": "day", "week": "week", "weeks": "week", "month": "month", "months": "month",
    "year": "year", "years": "year", "hour": "hour", "hours": "hour", "session": "session",
    "sessions": "session", "dollar": "dollar", "dollars": "dollar", "percent": "percent",
}
_UNIT_FILLERS = set(
    "paid fully annual leave unused business working calendar consecutive free us full of "
    "supplementary additional health and wellness counseling".split()
)
# Words that may sit between a number and the group it is stated for ("1500 dollars for family").
_GROUP_LINKS = set(_UNITS) | {"for", "per", "to", "of"}
_POST_NEGATION = re.compile(
    r"\b(?:is|are|was|were|does|do|will|would) not (?:be )?"
    r"(?:apply|applicable|provided|granted|available|offered|received|correct)\b"
)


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


def check_facts(answer: str, required_facts: Sequence[str]) -> bool:
    """Presence-only check: every required fact appears and the answer is not a mixed refusal.

    This was the whole checker for the saved evaluation runs; it is kept so their figures
    stay reproducible. New evaluations use ``check_answer``.
    """
    if not required_facts:
        return False
    if REFUSAL_SENTENCE.lower() in answer.lower():
        return False
    return all(contains_fact(answer, fact) for fact in required_facts)


def _statements(answer: str) -> str:
    """The answer without citation text, with $, % and n't written out."""
    for pattern in _REFERENCES:
        answer = pattern.sub(" ", answer)
    answer = re.sub(r"\$\s*([\d,]+(?:\.\d+)?)", r"\1 dollars", answer)
    answer = answer.replace("%", " percent ").replace("’", "'")
    return re.sub(r"\bcannot\b", "can not", re.sub(r"n't\b", " not", answer, flags=re.I), flags=re.I)


def _sentences(text: str) -> List[Tuple[List[str], List[int]]]:
    """(tokens, clause number of each token) for every sentence."""
    sentences = []
    for sentence in re.split(r"(?<=[.!?;])\s+|\n+", text):
        tokens: List[str] = []
        clauses: List[int] = []
        parts = re.split(r",\s|\bwhile\b|\bwhereas\b|\bbut\b|\bhowever\b", sentence, flags=re.I)
        for number, part in enumerate(parts):
            words = normalize(part)
            tokens += words
            clauses += [number] * len(words)
        if tokens:
            sentences.append((tokens, clauses))
    return sentences


def _positions(tokens: List[str], phrase: str) -> List[Tuple[int, int]]:
    """(start, width) of every whole-token match of ``phrase``, including its fused spelling."""
    words = normalize(phrase)
    if not words:
        return []
    width, joined = len(words), "".join(words)
    found = [(i, width) for i in range(len(tokens) - width + 1) if tokens[i : i + width] == words]
    if width >= 2 and joined.isalpha():
        found += [(i, 1) for i, token in enumerate(tokens) if token == joined]
    return found


def _is_negated(tokens: List[str], start: int, width: int) -> bool:
    for index in range(start - 1, max(start - 6, -1), -1):
        if tokens[index] in _NEGATORS:
            return True
        if tokens[index] not in _LINKING:
            break
    return bool(_POST_NEGATION.search(" ".join(tokens[start + width : start + width + 6])))


def _wrong_unit(tokens: List[str], start: int, width: int, expected: str) -> Optional[str]:
    for token in tokens[start + width : start + width + 5]:
        if token in _UNITS:
            return None if _UNITS[token] == expected else _UNITS[token]
        if token not in _UNIT_FILLERS and not token.isdigit():
            return None
    return None


def _wrong_group(tokens: List[str], clauses: List[int], start: int, rule: FactRule) -> Optional[str]:
    """The wrong group the fact is attached to.

    A group stated right after the fact ("1500 for family") decides; otherwise the nearest
    group before it in its clause, falling back to the rest of the sentence.
    """
    mentions = [
        (position, group, is_right)
        for groups, is_right in ((rule.right, True), (rule.wrong, False))
        for group in groups
        for position, _ in _positions(tokens, group)
    ]
    for position, group, is_right in sorted(mentions):
        if (position > start and clauses[position] == clauses[start]
                and all(token in _GROUP_LINKS for token in tokens[start + 1 : position])):
            return None if is_right else group
    nearby = [m for m in mentions if clauses[m[0]] == clauses[start]] or mentions
    if all(is_right for _, _, is_right in nearby):
        return None
    before = [m for m in nearby if m[0] < start]
    _, group, is_right = max(before) if before else min(nearby)
    return None if is_right else group


def answer_problems(
    answer: str, required_facts: Sequence[str], rules: Optional[AnswerRules] = None
) -> List[str]:
    """Why an answer fails, empty when it passes."""
    if not required_facts:
        return ["no required facts to check against"]
    if REFUSAL_SENTENCE.lower() in answer.lower():
        return ["contains the refusal sentence"]
    missing = [f"missing fact '{fact}'" for fact in required_facts if not contains_fact(answer, fact)]
    if missing:
        return missing

    rules = rules or AnswerRules()
    statements = _statements(answer)
    sentences = _sentences(statements)
    problems: List[str] = []
    for number, fact in enumerate(required_facts):
        rule = rules.facts[number] if number < len(rules.facts) else FactRule()
        if not contains_fact(statements, fact):
            problems.append(f"'{fact}' appears only in citation text")
            continue
        rejected: List[str] = []
        located = clean = False
        for tokens, clauses in sentences:
            for alternative in fact.split("|"):
                for start, width in _positions(tokens, alternative):
                    located = True
                    unit = rule.unit and _wrong_unit(tokens, start, width, rule.unit)
                    group = _wrong_group(tokens, clauses, start, rule)
                    if _is_negated(tokens, start, width):
                        rejected.append(f"'{fact}' is negated")
                    elif unit:
                        rejected.append(f"'{fact}' has the wrong unit ({unit}, expected {rule.unit})")
                    elif group:
                        rejected.append(f"'{fact}' is attached to the wrong group ({group})")
                    else:
                        clean = True
        if located and not clean:
            problems.extend(dict.fromkeys(rejected))
    for pattern in rules.contradictions:
        for tokens, _ in sentences:
            match = re.search(pattern, " ".join(tokens))
            if match:
                problems.append(f"reversed or contradicting statement: '{match.group(0)}'")
                break
    return problems


def check_answer(
    answer: str, required_facts: Sequence[str], rules: Optional[AnswerRules] = None
) -> bool:
    """Pass only when ``answer_problems`` finds nothing (empty fact lists and mixed refusals fail)."""
    return not answer_problems(answer, required_facts, rules)
