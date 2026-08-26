import {
  CAPABILITY_VERIFIABLE_CATEGORIES,
  P0_CATEGORIES,
  type P0Category,
  type Requirement,
  type RequirementTrace,
} from '../types'

export type CoverageCategory = {
  category: P0Category
  covered: boolean
}

export type CoverageResult = {
  coveredRequirements: number
  totalRequirements: number
  coveredCategories: number
  coveredRequirementIds: number[]
  categories: CoverageCategory[]
}

export type DeleteImpact = {
  after: CoverageResult
  afterResponse: CoverageResult
  remainingTraces: RequirementTrace[]
  uncoveredRequirements: Requirement[]
  uncoveredCategories: P0Category[]
  losesRequirementCoverage: boolean
}

export function confirmedRequirements(
  requirements: Requirement[],
): Requirement[] {
  return requirements.filter((requirement) => requirement.status === 'confirmed')
}

export function validTraces(
  traces: RequirementTrace[] | undefined,
  components: { requirement_ids: number[] }[],
  requirements: Requirement[],
): RequirementTrace[] {
  const confirmedIds = new Set(
    confirmedRequirements(requirements).map((requirement) => requirement.id),
  )
  const kept: RequirementTrace[] = []
  const seen = new Set<number>()
  for (const trace of traces ?? []) {
    if (!confirmedIds.has(trace.requirement_id) || seen.has(trace.requirement_id)) {
      continue
    }
    if (trace.via === 'objective') {
      kept.push({
        requirement_id: trace.requirement_id,
        via: 'objective',
        component_index: null,
      })
      seen.add(trace.requirement_id)
      continue
    }
    const index = resolveComponentIndex(trace, components)
    if (index === null) {
      continue
    }
    kept.push({
      requirement_id: trace.requirement_id,
      via: 'component',
      component_index: index,
    })
    seen.add(trace.requirement_id)
  }
  return kept
}

function resolveComponentIndex(
  trace: RequirementTrace,
  components: { requirement_ids: number[] }[],
): number | null {
  const index = trace.component_index
  if (
    index !== null &&
    index !== undefined &&
    index >= 0 &&
    index < components.length &&
    components[index].requirement_ids.includes(trace.requirement_id)
  ) {
    return index
  }
  const matches = components
    .map((component, componentIndex) =>
      component.requirement_ids.includes(trace.requirement_id)
        ? componentIndex
        : -1,
    )
    .filter((componentIndex) => componentIndex >= 0)
  return matches[0] ?? null
}

function attachCapabilityComponentTraces(
  traces: RequirementTrace[],
  components: { requirement_ids: number[] }[],
  requirements: Requirement[],
): RequirementTrace[] {
  const merged = validTraces(traces, components, requirements)
  const traced = new Set(merged.map((trace) => trace.requirement_id))
  const confirmed = new Map(
    confirmedRequirements(requirements).map((requirement) => [
      requirement.id,
      requirement,
    ]),
  )
  for (const [index, component] of components.entries()) {
    for (const requirementId of component.requirement_ids) {
      if (traced.has(requirementId)) {
        continue
      }
      const requirement = confirmed.get(requirementId)
      if (
        !requirement ||
        !(CAPABILITY_VERIFIABLE_CATEGORIES as readonly string[]).includes(
          requirement.category,
        )
      ) {
        continue
      }
      merged.push({
        requirement_id: requirementId,
        via: 'component',
        component_index: index,
      })
      traced.add(requirementId)
    }
  }
  return merged
}

export function computeResponseCoverage(
  traces: RequirementTrace[] | undefined,
  components: { requirement_ids: number[] }[],
  requirements: Requirement[],
): CoverageResult {
  const confirmed = confirmedRequirements(requirements)
  const addressed = new Set(
    validTraces(traces, components, requirements).map(
      (trace) => trace.requirement_id,
    ),
  )
  const categories = P0_CATEGORIES.map((category) => ({
    category,
    covered: confirmed.some(
      (requirement) =>
        requirement.category === category && addressed.has(requirement.id),
    ),
  }))
  return {
    coveredRequirements: confirmed.filter((requirement) =>
      addressed.has(requirement.id),
    ).length,
    totalRequirements: confirmed.length,
    coveredCategories: categories.filter((item) => item.covered).length,
    coveredRequirementIds: [...addressed],
    categories,
  }
}

/** Capability-component link coverage. Used for delete-impact of mapped reqs. */
export function computeCoverage(
  components: { requirement_ids: number[] }[],
  requirements: Requirement[],
): CoverageResult {
  const linkedIds = new Set(
    components.flatMap((component) => component.requirement_ids),
  )
  const currentIds = new Set(requirements.map((requirement) => requirement.id))
  const coveredRequirementIds = [...linkedIds].filter((id) => currentIds.has(id))

  const categories = P0_CATEGORIES.map((category) => ({
    category,
    covered: requirements.some(
      (requirement) =>
        requirement.category === category && linkedIds.has(requirement.id),
    ),
  }))

  return {
    coveredRequirements: coveredRequirementIds.length,
    totalRequirements: requirements.length,
    coveredCategories: categories.filter((item) => item.covered).length,
    coveredRequirementIds,
    categories,
  }
}

export function tracesAfterDeletingComponent(
  traces: RequirementTrace[] | undefined,
  components: { localId: string; requirement_ids: number[] }[],
  removeLocalId: string,
): RequirementTrace[] {
  const removedIndex = components.findIndex(
    (component) => component.localId === removeLocalId,
  )
  return (traces ?? []).flatMap((trace) => {
    if (trace.via !== 'component') {
      return [trace]
    }
    if (trace.component_index === null || trace.component_index === undefined) {
      return []
    }
    if (trace.component_index === removedIndex) {
      return []
    }
    if (trace.component_index > removedIndex && removedIndex >= 0) {
      return [
        {
          ...trace,
          component_index: trace.component_index - 1,
        },
      ]
    }
    return [trace]
  })
}

export function computeDeleteImpact(
  components: { localId: string; requirement_ids: number[] }[],
  removeLocalId: string,
  requirements: Requirement[],
  traces?: RequirementTrace[],
): DeleteImpact {
  const remaining = components.filter(
    (component) => component.localId !== removeLocalId,
  )
  const remappedTraces = tracesAfterDeletingComponent(
    traces,
    components,
    removeLocalId,
  )
  const remainingTraces = attachCapabilityComponentTraces(
    remappedTraces,
    remaining,
    requirements,
  )
  const before = computeCoverage(components, requirements)
  const after = computeCoverage(remaining, requirements)
  const afterResponse = computeResponseCoverage(
    remainingTraces,
    remaining,
    requirements,
  )
  const remainingIds = new Set(
    remaining.flatMap((component) => component.requirement_ids),
  )
  const currentById = new Map(
    requirements.map((requirement) => [requirement.id, requirement]),
  )
  const deleted = components.find(
    (component) => component.localId === removeLocalId,
  )
  const uncoveredRequirements = [
    ...new Set(deleted?.requirement_ids ?? []),
  ].flatMap((requirementId) => {
    const requirement = currentById.get(requirementId)
    if (!requirement || remainingIds.has(requirementId)) {
      return []
    }
    return [requirement]
  })
  const uncoveredCategories = before.categories
    .filter((item) => item.covered)
    .filter(
      (item) =>
        after.categories.find((entry) => entry.category === item.category)
          ?.covered !== true,
    )
    .map((item) => item.category)

  return {
    after,
    afterResponse,
    remainingTraces,
    uncoveredRequirements,
    uncoveredCategories,
    losesRequirementCoverage: uncoveredRequirements.length > 0,
  }
}
