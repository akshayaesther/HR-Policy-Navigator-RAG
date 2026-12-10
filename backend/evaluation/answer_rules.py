"""Unit, group and reversed-statement rules per evaluation question, written from the policy text.

Rules are listed in the same order as the question's required facts in ``evaluate.KEY_FACTS``.
"""

from typing import Dict

from backend.evaluation.answer_checker import AnswerRules, FactRule

_STAFF = {
    "right": ("full time",),
    "wrong": ("part time", "contractor", "contractors", "intern", "interns", "temporary"),
}
_DOLLARS = FactRule(unit="dollar")
_DAYS = FactRule(unit="day")
_FAMILY = FactRule(unit="dollar", right=("family",), wrong=("individual", "employee only"))
_PRIMARY = FactRule(unit="week", right=("primary",), wrong=("secondary",))
_SECONDARY = FactRule(unit="week", right=("secondary",), wrong=("primary",))

_REMOTE_REVERSED = (
    r"\b(?:authorized|approved) (?:remote work(?:ing)?(?: days)?|remote days|wfh days)"
    r"(?: \w+){0,3} deducted\b",
    r"\b(?:unauthorized|unapproved)\b.*\b(?:not|never) (?:be )?deducted\b",
)


def _states(values: str) -> str:
    """A later version's value stated as the answer to a question about an earlier one."""
    return rf"\b(?:is|are|was|were|receive|received|allowed|entitled to|up to)(?: exactly)? (?:{values})\b"


ANSWER_RULES: Dict[str, AnswerRules] = {
    "How many annual leave days do full-time employees receive?": AnswerRules(
        (FactRule(unit="day", **_STAFF),)),
    "What is the monthly annual leave accrual in the revised policy?": AnswerRules(
        contradictions=(r"\b2(?:\.0)?(?: paid| working)* days? (?:per|a|each) (?:year|week|day)\b",)),
    "How many leave days may be carried over under the revised policy?": AnswerRules((_DAYS,)),
    "How many health and wellness days are provided?": AnswerRules((_DAYS,)),
    "How much primary parental leave is available in policy v2?": AnswerRules((_PRIMARY,)),
    "How many annual leave days were allowed on June 1, 2024?": AnswerRules(
        (FactRule(unit="day", **_STAFF),), (_states("24|twenty four"),)),
    "What was the carryover limit under the first leave policy?": AnswerRules(
        (_DAYS,), (_states("8|eight"),)),
    "What parental leave entitlement applied before the 2025 revision?": AnswerRules(
        (_PRIMARY, _SECONDARY)),
    "What core hours must remote staff remain accessible?": AnswerRules(
        (FactRule(unit="hour"), FactRule(unit="hour"))),
    "How much is the monthly internet subsidy?": AnswerRules(
        (_DOLLARS,),
        (r"\b60(?: dollars)? (?:(?:per|a|each) (?:year|week|day)|annually|yearly|weekly|daily)\b",)),
    "Do work-from-home days reduce annual leave balance?": AnswerRules(
        contradictions=_REMOTE_REVERSED),
    "How does the leave policy interact with unauthorized remote work?": AnswerRules(
        contradictions=_REMOTE_REVERSED),
    "What is the gift threshold in the code of conduct?": AnswerRules(
        (_DOLLARS,),
        (r"\b(?:over|above|more than|exceeding) 50(?: dollars)?(?: \w+){0,3} may be accepted\b",)),
    "Is secondary employment allowed with a competitor?": AnswerRules(
        contradictions=(
            r"(?<!not )\b(?:allowed|permitted) without\b",
            r"\bno (?:prior )?(?:written )?(?:authorization|approval) (?:is )?(?:needed|required)\b",
        )),
    "When do employees become eligible for benefits?": AnswerRules(
        (FactRule(**_STAFF), FactRule()),
        (r"\bfirst day of (?:their )?(?:employment|hire|work)\b",)),
    "What is the Core HDHP family out-of-pocket maximum?": AnswerRules((_FAMILY,)),
    "How much HSA money does the employer contribute for family coverage?": AnswerRules((_FAMILY,)),
    "How many free EAP sessions are available per issue?": AnswerRules((FactRule(unit="session"),)),
    "What is the maximum domestic flight reimbursement class?": AnswerRules(
        contradictions=(r"(?<!not )\bup to (?:business|first) class\b",)),
    "What happens to unlabeled items in the break-room refrigerator?": AnswerRules(
        contradictions=(
            r"\blabell?ed (?:items|containers|food)\b.*\b(?:disposed|discarded|thrown)\b",
            r"\bunlabell?ed\b.*\b(?:kept|retained)\b",
        )),
    "How long must employees wait before found items are donated?": AnswerRules(
        (_DAYS,), (r"\bdonated (?:immediately|before|within)\b",)),
    "How many days of bereavement leave for an immediate family member were allowed under the "
    "original leave policy?": AnswerRules(
        (FactRule(unit="day", right=("immediate",), wrong=("extended",)),), (_states("7|seven"),)),
    "If an employee works remotely abroad without approval, what happens to their annual leave "
    "balance?": AnswerRules(contradictions=_REMOTE_REVERSED),
    "How much is the annual wellness reimbursement?": AnswerRules(
        (_DOLLARS,), (r"\b500(?: dollars)? (?:(?:per|a|each) (?:month|week|day)|monthly|weekly)\b",)),
    "What is the per diem meal limit for domestic travel?": AnswerRules(
        (FactRule(unit="dollar", right=("domestic",), wrong=("international",)),),
        (r"\b(?:65|sixty five)(?: dollars)? (?:per|a|each) (?:week|month|night|trip)\b",)),
}
