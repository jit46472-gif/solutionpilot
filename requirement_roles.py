"""Requirement category roles for V1.1 logic hardening.

Stored category strings are unchanged. Context categories stay in discovery
readiness, Agent, PDF, and generation framing, but are not capability-matched.
"""

from schemas import CapabilityMatchesResponse, SolutionReadinessStatus

CONTEXT_CATEGORIES = frozenset(
    {
        "Business Problem",
        "Business Goal",
        "Current Environment",
    }
)

CAPABILITY_VERIFIABLE_CATEGORIES = frozenset(
    {
        "Technical Requirement",
        "Deployment",
        "Data / Privacy",
    }
)

P0_CATEGORIES = [
    "Business Problem",
    "Business Goal",
    "Current Environment",
    "Technical Requirement",
    "Deployment",
    "Data / Privacy",
]


def is_context_category(category: str) -> bool:
    return category in CONTEXT_CATEGORIES


def is_capability_verifiable_category(category: str) -> bool:
    return category in CAPABILITY_VERIFIABLE_CATEGORIES


def confirmed_capability_requirements(requirements) -> list:
    return [
        requirement
        for requirement in requirements
        if requirement.status == "confirmed"
        and is_capability_verifiable_category(requirement.category)
    ]


def context_requirements(requirements) -> list:
    return [
        requirement
        for requirement in requirements
        if is_context_category(requirement.category)
    ]


def evaluate_solution_readiness(
    matches: CapabilityMatchesResponse,
    capability_confirmed_count: int,
) -> SolutionReadinessStatus:
    if matches.company_document_count == 0 or matches.rematch_needed:
        return SolutionReadinessStatus.matching_required
    if capability_confirmed_count == 0:
        return SolutionReadinessStatus.matching_required
    if matches.summary.gap > 0:
        return SolutionReadinessStatus.capability_gap
    if (
        matches.summary.unverified > 0
        or matches.summary.partially_supported > 0
    ):
        return SolutionReadinessStatus.validation_required
    if matches.summary.supported >= capability_confirmed_count:
        return SolutionReadinessStatus.ready
    return SolutionReadinessStatus.matching_required
