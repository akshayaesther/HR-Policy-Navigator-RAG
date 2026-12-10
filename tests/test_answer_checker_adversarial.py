"""Wrong answers that contain the right words must fail; correct phrasings must still pass."""

import pytest

from backend.evaluation.answer_checker import answer_problems, check_answer, check_facts
from backend.evaluation.answer_rules import ANSWER_RULES
from backend.evaluation.evaluate import KEY_FACTS

ANNUAL = "How many annual leave days do full-time employees receive?"
PARENTAL_V2 = "How much primary parental leave is available in policy v2?"
PARENTAL_V1 = "What parental leave entitlement applied before the 2025 revision?"
LEAVE_2024 = "How many annual leave days were allowed on June 1, 2024?"
ACCRUAL = "What is the monthly annual leave accrual in the revised policy?"
INTERNET = "How much is the monthly internet subsidy?"
GIFT = "What is the gift threshold in the code of conduct?"
COMPETITOR = "Is secondary employment allowed with a competitor?"
ELIGIBLE = "When do employees become eligible for benefits?"
HSA = "How much HSA money does the employer contribute for family coverage?"
FOUND = "How long must employees wait before found items are donated?"
FRIDGE = "What happens to unlabeled items in the break-room refrigerator?"
REMOTE = "Do work-from-home days reduce annual leave balance?"
FLIGHT = "What is the maximum domestic flight reimbursement class?"
PER_DIEM = "What is the per diem meal limit for domestic travel?"

ADVERSARIAL = {
    # negation
    "negated-number": (ANNUAL, "Full-time employees do not receive 24 days."),
    "negated-contraction": (ANNUAL, "Full-time employees don't get 24 days."),
    "negated-after": (ANNUAL, "A 24 day entitlement is not provided to full-time staff."),
    "negated-verb": (FRIDGE, "Unlabeled containers will not be disposed of."),
    "negated-class": (FLIGHT, "Domestic flights are not reimbursed at economy class; it is not economy."),
    "negated-requirement": (COMPETITOR, "It is not prohibited and does not require approval."),
    # reversed conditions
    "reversed-permission": (COMPETITOR, "It is forbidden with authorization but allowed without approval."),
    "reversed-labels": (FRIDGE, "Labeled containers are disposed of; unlabeled ones are kept."),
    "reversed-remote": (REMOTE, "Approved remote days are deducted from leave; unauthorized days are not deducted."),
    "reversed-eligibility": (ELIGIBLE, "On the first day of employment, not the following month."),
    "reversed-gift": (GIFT, "Gifts over $50 may be accepted."),
    "reversed-donation": (FOUND, "Found items are donated immediately, long before 45 days."),
    # wrong units
    "weeks-not-days": (ANNUAL, "Full-time employees receive 24 weeks of annual leave."),
    "days-not-weeks": (PARENTAL_V2, "Primary caregivers receive 16 days of paid leave."),
    "hours-not-days": (FOUND, "Unclaimed items are donated after 45 hours."),
    "percent-not-dollars": (INTERNET, "The subsidy is 60% of your internet bill."),
    "yearly-not-monthly": (INTERNET, "The internet subsidy is $60 per year."),
    "yearly-accrual": (ACCRUAL, "Employees accrue 2.0 days per year."),
    # wrong eligibility
    "part-time-only": (ANNUAL, "Only part-time employees receive 24 days."),
    "contractors": (ELIGIBLE, "Contractors become eligible on the first day of the following month."),
    # correct number, wrong group or version
    "secondary-not-primary": (PARENTAL_V2, "Secondary caregivers receive 16 weeks."),
    "swapped-caregivers": (PARENTAL_V1, "Primary caregivers get 4 weeks and secondary caregivers get 12 weeks."),
    "individual-not-family": (HSA, "The individual coverage contribution is $1,500."),
    "international-not-domestic": (PER_DIEM, "International travel has a $65 per diem."),
    "later-version": (LEAVE_2024, "On that date employees were entitled to 24 days, up from 20."),
    # the number only appears in a citation
    "citation-only": (ACCRUAL, "Leave accrues every month (Leave_Policy_v2.pdf, version 2.0, page 1)."),
}

CORRECT = [
    (ANNUAL, "Full-time employees receive twenty-four (24) paid annual leave days per calendar year."),
    (ANNUAL, "Full-time employees get 24 days, not the 20 days of the old policy."),
    (PARENTAL_V2, "Primary caregivers receive 16 weeks, while secondary caregivers receive 6 weeks."),
    (PARENTAL_V1, "Primary caregivers had 12 weeks and secondary caregivers had 4 weeks."),
    (LEAVE_2024, "The 2024 policy allowed 20 days (Version: 1.0, Page 1, effective January 1, 2024)."),
    (INTERNET, "Approved remote staff receive $60 per month."),
    (COMPETITOR, "No. It is not allowed without prior written authorization."),
    (ELIGIBLE, "Regular full-time employees are eligible on the first day of the month following hire."),
    (HSA, "The employer contributes $750 for individual or $1,500 for family coverage."),
    (FOUND, "Items not claimed within 45 days are donated."),
    (FRIDGE, "Containers that are not labeled will be disposed of."),
]


@pytest.mark.parametrize("question,answer", ADVERSARIAL.values(), ids=ADVERSARIAL.keys())
def test_adversarial_answer_fails(question: str, answer: str) -> None:
    facts = KEY_FACTS[question]
    assert not check_answer(answer, facts, ANSWER_RULES.get(question)), "accepted a wrong answer"


@pytest.mark.parametrize("question,answer", CORRECT)
def test_correct_answer_still_passes(question: str, answer: str) -> None:
    assert answer_problems(answer, KEY_FACTS[question], ANSWER_RULES.get(question)) == []


def test_most_adversarial_answers_fooled_the_presence_only_checker() -> None:
    fooled = [name for name, (q, a) in ADVERSARIAL.items() if check_facts(a, KEY_FACTS[q])]
    assert len(fooled) == len(ADVERSARIAL), sorted(set(ADVERSARIAL) - set(fooled))


def test_rules_refer_to_real_questions_and_never_loosen() -> None:
    assert set(ANSWER_RULES) <= set(KEY_FACTS)
    for question, rules in ANSWER_RULES.items():
        assert len(rules.facts) <= len(KEY_FACTS[question])
        assert not check_answer("Nothing relevant.", KEY_FACTS[question], rules)
