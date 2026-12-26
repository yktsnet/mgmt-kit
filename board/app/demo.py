"""Fictional demo members and openings, and candidates' hiring stages. Names match the usage dummy roster so they can be joined with usage.

scripts/make_samples.py also uses this to build the dummy reviews and candidates.
"""

from dataclasses import dataclass

DOMAIN = "example.com"

STAFF = [
    "alice-walker", "emma-hughes", "ben-carter", "henry-ward", "chloe-evans",
    "felix-grant", "daniel-brooks", "grace-turner", "isla-morgan", "jack-foster",
]
# 3 Reviewers each review 3 people. alice-walker has no Reviewer
EVALUATORS = {
    "emma-hughes": "alice-walker", "ben-carter": "alice-walker", "daniel-brooks": "alice-walker",
    "chloe-evans": "emma-hughes", "felix-grant": "emma-hughes", "grace-turner": "emma-hughes",
    "henry-ward": "daniel-brooks", "isla-morgan": "daniel-brooks", "jack-foster": "daniel-brooks",
}
MANAGERS = {"alice-walker"}
# Animal matching the name's initial. Makes people easy to tell apart in the demo
ANIMALS = {
    "alice-walker": "🐊", "emma-hughes": "🐘", "ben-carter": "🐻", "henry-ward": "🦔", "chloe-evans": "🐱",
    "felix-grant": "🦊", "daniel-brooks": "🐬", "grace-turner": "🦒", "isla-morgan": "🦎", "jack-foster": "🐆",
}
# Give interviewers access to hiring. Managers have it without being granted
HIRING = {"emma-hughes", "daniel-brooks", "grace-turner"}

# Hiring stages each candidate has passed. The last is the current one; those still at 応募 are omitted
CANDIDATE_STAGES = {
    "liam-price": ["書類選考", "一次面接", "最終面接"],
    "mia-collins": ["書類選考", "一次面接", "最終面接", "内定"],
    "noah-reed": ["書類選考", "一次面接"],
    "olivia-hart": ["書類選考"],
    "sophie-lane": ["書類選考", "一次面接", "不採用"],
}

# (opening, headcount, reference persona, A-H). None is an axis that is not required
REQUISITIONS = [
    ("リード", 1, "L4", [4, 4, None, 3, None, 3, None, None]),
    ("開発", 2, "L3", [3, 3, None, None, 2, 3, 2, 2]),
]


@dataclass(frozen=True)
class DemoPerson:
    email: str
    name: str
    evaluator: str
    role: str
    hiring: bool


def email(name: str) -> str:
    return f"{name}@{DOMAIN}"


def people() -> list[DemoPerson]:
    return [
        DemoPerson(email(n), f"{ANIMALS[n]} {n.replace('-', ' ').title()}", email(EVALUATORS[n]) if n in EVALUATORS else "", "manager" if n in MANAGERS else "member", n in HIRING)
        for n in STAFF
    ]
