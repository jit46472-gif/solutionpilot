from requirement_roles import is_capability_verifiable_category
from schemas import RequirementTrace, SolutionTraceVia


def validate_requirement_traces(
    traces: list[RequirementTrace],
    requirements: list,
    components: list,
) -> list[RequirementTrace]:
    """Keep only traces for current confirmed requirements.

    Component traces must point at a real component that already lists the
    same requirement_id. Cross-component or unknown ids are dropped.
    Context traces may use via=objective without company evidence.
    One trace is kept per requirement_id (component preferred over objective).
    """
    confirmed = {
        requirement.id: requirement
        for requirement in requirements
        if requirement.status == "confirmed"
    }
    by_requirement: dict[int, RequirementTrace] = {}

    def keep(trace: RequirementTrace) -> None:
        existing = by_requirement.get(trace.requirement_id)
        if existing is None:
            by_requirement[trace.requirement_id] = trace
            return
        if (
            existing.via == SolutionTraceVia.objective
            and trace.via == SolutionTraceVia.component
        ):
            by_requirement[trace.requirement_id] = trace

    for trace in traces:
        requirement = confirmed.get(trace.requirement_id)
        if requirement is None:
            continue
        if trace.via == SolutionTraceVia.objective:
            keep(
                RequirementTrace(
                    requirement_id=trace.requirement_id,
                    via=SolutionTraceVia.objective,
                    component_index=None,
                )
            )
            continue
        index = _resolve_component_index(trace, components)
        if index is None:
            continue
        keep(
            RequirementTrace(
                requirement_id=trace.requirement_id,
                via=SolutionTraceVia.component,
                component_index=index,
            )
        )
    return list(by_requirement.values())


def _resolve_component_index(trace: RequirementTrace, components: list) -> int | None:
    if (
        trace.component_index is not None
        and 0 <= trace.component_index < len(components)
        and trace.requirement_id in components[trace.component_index].requirement_ids
    ):
        return trace.component_index
    matches = [
        index
        for index, component in enumerate(components)
        if trace.requirement_id in component.requirement_ids
    ]
    if len(matches) == 1:
        return matches[0]
    if matches:
        return matches[0]
    return None


def attach_capability_component_traces(
    traces: list[RequirementTrace],
    requirements: list,
    components: list,
) -> list[RequirementTrace]:
    """Deterministically trace capability requirements already mapped to components."""
    confirmed = {
        requirement.id: requirement
        for requirement in requirements
        if requirement.status == "confirmed"
    }
    merged = validate_requirement_traces(traces, requirements, components)
    traced = {trace.requirement_id for trace in merged}
    extras: list[RequirementTrace] = []
    for index, component in enumerate(components):
        for requirement_id in component.requirement_ids:
            if requirement_id in traced:
                continue
            requirement = confirmed.get(requirement_id)
            if requirement is None:
                continue
            if not is_capability_verifiable_category(requirement.category):
                continue
            extras.append(
                RequirementTrace(
                    requirement_id=requirement_id,
                    via=SolutionTraceVia.component,
                    component_index=index,
                )
            )
            traced.add(requirement_id)
    return merged + extras
