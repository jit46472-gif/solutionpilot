"""Regression tests for deterministic Solution Brief PDF rendering."""

from datetime import datetime

from solution_brief import (
    BriefComponent,
    BriefRequirement,
    SolutionBriefData,
    brief_labels,
    render_solution_brief_pdf,
)


def _brief_with_unverified_requirement() -> SolutionBriefData:
    labels = brief_labels("zh")
    return SolutionBriefData(
        customer_name="Test Customer",
        industry="Retail",
        background="",
        generated_at=datetime.now(),
        solution_status="approved",
        needs_review=False,
        grounding_stale=False,
        solution_objective="Test objective",
        confirmed_count=2,
        capability_supported=0,
        capability_partial=1,
        capability_gap=1,
        capability_unverified=1,
        rematch_needed=False,
        business_problem="Problem",
        business_goal="Goal",
        requirements=[
            BriefRequirement(
                id=1,
                category="Technical Requirement",
                current_value="Unverified capability requirement",
                status="confirmed",
                capability_status="unverified",
                coverage_components=["Validation module"],
                addressed_via="component",
            ),
            BriefRequirement(
                id=2,
                category="Data / Privacy",
                current_value="Partially supported requirement",
                status="confirmed",
                capability_status="partially_supported",
                coverage_components=["Privacy module"],
                addressed_via="component",
            ),
            BriefRequirement(
                id=3,
                category="Deployment",
                current_value="Gap requirement",
                status="confirmed",
                capability_status="gap",
                coverage_components=["Gap module"],
                addressed_via="component",
            ),
        ],
        components=[
            BriefComponent(
                name="Validation module",
                description="Customer needs this capability.",
                why_recommended="Not yet evidenced.",
                grounding_type="validation_required",
                unresolved_note="Not verified in company documents.",
                requirement_labels=["Unverified capability requirement"],
                evidence=[],
                missing_live_evidence=False,
            )
        ],
        next_action="Review validation items",
        next_action_reason="",
        stale_explanation="",
        language="zh",
        labels=labels,
        traces_recorded=True,
    )


def test_pdf_renders_when_capability_matches_are_unverified_or_partial():
    pdf = render_solution_brief_pdf(_brief_with_unverified_requirement())
    assert pdf[:4] == b"%PDF"
    assert len(pdf) > 1000


if __name__ == "__main__":
    test_pdf_renders_when_capability_matches_are_unverified_or_partial()
    print("ok")
