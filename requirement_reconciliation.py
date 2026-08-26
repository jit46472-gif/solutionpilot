from models import Requirement
from requirement_roles import P0_CATEGORIES
from schemas import (
    ExtractedRequirement,
    MatchedCurrentRequirement,
    ReconciliationType,
)


def current_requirements_for_prompt(requirements: list[Requirement]) -> list[dict]:
    return [
        {
            "id": requirement.id,
            "category": requirement.category,
            "current_value": requirement.current_value,
            "status": requirement.status,
            "source_text": requirement.source_text,
        }
        for requirement in requirements
    ]


def p0_categories_without_current_requirement(
    requirements: list[Requirement],
) -> list[str]:
    present = {requirement.category for requirement in requirements}
    return [category for category in P0_CATEGORIES if category not in present]


def _as_new_candidate(candidate: ExtractedRequirement) -> ExtractedRequirement:
    return candidate.model_copy(
        update={
            "reconciliation_type": ReconciliationType.new,
            "matched_requirement_id": None,
            "matched_requirement": None,
            "reconciliation_reason": None,
        }
    )


def sanitize_extracted_requirements(
    candidates: list[ExtractedRequirement],
    current_requirements: list[Requirement],
) -> list[ExtractedRequirement]:
    """Keep LLM reconciliation recommendations only when the match is valid.

    A matched_requirement_id is accepted only if it:
    - exists
    - belongs to this customer's current requirements
    - has the same category as the candidate

    Cross-category matches are discarded and the candidate is kept as `new`.
    The candidate category is never rewritten to follow the matched row.
    """
    current_by_id = {
        requirement.id: requirement for requirement in current_requirements
    }
    sanitized: list[ExtractedRequirement] = []
    for candidate in candidates:
        match = None
        if candidate.matched_requirement_id is not None:
            match = current_by_id.get(candidate.matched_requirement_id)

        rec_type = candidate.reconciliation_type
        same_category = (
            match is not None and match.category == candidate.category.value
        )
        if rec_type != ReconciliationType.new and not same_category:
            rec_type = ReconciliationType.new

        if rec_type == ReconciliationType.new:
            sanitized.append(_as_new_candidate(candidate))
            continue

        sanitized.append(
            candidate.model_copy(
                update={
                    "reconciliation_type": rec_type,
                    "matched_requirement_id": match.id,
                    "matched_requirement": MatchedCurrentRequirement(
                        id=match.id,
                        category=match.category,
                        current_value=match.current_value,
                        status=match.status,
                        source_text=match.source_text,
                    ),
                }
            )
        )
    return sanitized
