import { useCallback, useMemo, useState } from 'react'
import {
  approveSolution,
  generateSolutionDraft,
  runCapabilityMatching,
} from '../api/client'
import { translateOrSelf, useLocale } from '../i18n'
import { computeDeleteImpact, computeResponseCoverage } from '../lib/solutionCoverage'
import type {
  ApprovedSolution,
  CapabilityMatchesResponse,
  CompanyEvidenceRef,
  GroundingType,
  NextAction,
  Readiness,
  Requirement,
  ReviewedSolutionComponent,
  ReviewedSolutionDraft,
  SolutionDraft,
} from '../types'
import { ApprovedSolutionView } from './ApprovedSolutionView'
import { ApproveSolutionModal } from './ApproveSolutionModal'
import { CapabilityMatchingPanel } from './CapabilityMatchingPanel'
import { DeleteSolutionComponentModal } from './DeleteSolutionComponentModal'
import { EditSolutionComponentModal } from './EditSolutionComponentModal'
import { NextActionPanel } from './NextActionPanel'
import { ReadinessPanel } from './ReadinessPanel'
import { SolutionCoverageCards } from './SolutionCoverageCards'

type SolutionReadinessWorkspaceProps = {
  customerId: number
  requirements: Requirement[]
  readiness: Readiness | null
  readinessError: string | null
  nextAction: NextAction | null
  nextActionError: string | null
  draft: ReviewedSolutionDraft | null
  approvedSolution: ApprovedSolution | null
  onDraftChange: (draft: ReviewedSolutionDraft | null) => void
  onApprovedChange: (solution: ApprovedSolution | null) => void
  onRetryDerived: () => void
}

export function SolutionReadinessWorkspace({
  customerId,
  requirements,
  readiness,
  readinessError,
  nextAction,
  nextActionError,
  draft,
  approvedSolution,
  onDraftChange,
  onApprovedChange,
  onRetryDerived,
}: SolutionReadinessWorkspaceProps) {
  const { t } = useLocale()
  const isReady = readiness?.readiness_status === 'ready'
  const needsReview = approvedSolution?.status === 'needs_review'
  const [capability, setCapability] = useState<CapabilityMatchesResponse | null>(
    null,
  )
  const [matchNonce, setMatchNonce] = useState(0)
  const [matching, setMatching] = useState(false)
  const matchesReady = Boolean(capability && !capability.rematch_needed)
  const canGenerate =
    isReady && matchesReady && (!approvedSolution || needsReview)
  const [generating, setGenerating] = useState(false)
  const [generateError, setGenerateError] = useState<string | null>(null)

  const handleMatchesChange = useCallback(
    (data: CapabilityMatchesResponse | null) => {
      setCapability(data)
    },
    [],
  )

  async function handleMatch() {
    if (matching) {
      return
    }
    setMatching(true)
    setGenerateError(null)
    try {
      const result = await runCapabilityMatching(customerId)
      setCapability(result)
      setMatchNonce((value) => value + 1)
    } catch {
      setGenerateError(t('capabilityPanel.runError'))
    } finally {
      setMatching(false)
    }
  }

  async function handleGenerate() {
    if (generating || !canGenerate) {
      return
    }
    setGenerating(true)
    setGenerateError(null)
    try {
      const result = await generateSolutionDraft(customerId)
      onDraftChange(toReviewedDraft(result))
    } catch (error) {
      console.error(error)
      if (error instanceof Error && error.message === 'CAPABILITY_MATCH_REQUIRED') {
        setGenerateError(t('solution.needMatchTitle'))
      } else {
        setGenerateError(t('solution.generateError'))
      }
    } finally {
      setGenerating(false)
    }
  }

  return (
    <div className="solution-workspace">
      <header className="req-workspace-header">
        <h2 className="req-workspace-title">{t('solution.title')}</h2>
        <p className="req-workspace-subtitle">{t('solution.subtitle')}</p>
      </header>

      <div className="solution-layout">
        <div>
          <CapabilityMatchingPanel
            customerId={customerId}
            requirements={requirements}
            refreshNonce={matchNonce}
            onMatchesChange={handleMatchesChange}
          />

          {isReady && !matchesReady ? (
            <section className="solution-cta-card">
              <p className="capability-empty-title">{t('solution.needMatchTitle')}</p>
              <p className="solution-cta-copy">{t('solution.needMatchCopy')}</p>
              <button
                type="button"
                className="btn btn-primary"
                disabled={matching}
                onClick={() => {
                  void handleMatch()
                }}
              >
                {matching
                  ? t('capabilityPanel.matching')
                  : capability?.matches.length
                    ? t('capabilityPanel.rematch')
                    : t('capabilityPanel.match')}
              </button>
              {generateError ? (
                <p className="modal-error">{generateError}</p>
              ) : null}
            </section>
          ) : canGenerate ? (
            <section className="solution-cta-card">
              <p className="solution-cta-copy">
                {needsReview ? t('solution.rematchCopy') : t('solution.readyCopy')}
              </p>
              <button
                type="button"
                className="btn btn-primary"
                disabled={generating}
                onClick={() => {
                  void handleGenerate()
                }}
              >
                {generating
                  ? t('solution.generating')
                  : needsReview
                    ? t('solution.regenerate')
                    : t('solution.generate')}
              </button>
              {generateError ? (
                <p className="modal-error">{generateError}</p>
              ) : null}
            </section>
          ) : isReady ? null : (
            <section className="solution-cta-card">
              <p className="solution-cta-copy">{t('solution.notReady')}</p>
            </section>
          )}

          {approvedSolution ? (
            <ApprovedSolutionView
              customerId={customerId}
              solution={approvedSolution}
              requirements={requirements}
              capabilitySummary={capability?.summary ?? null}
            />
          ) : (
            <p className="solution-cta-copy" style={{ marginTop: 16 }}>
              {t('solution.exportNeedApprove')}
            </p>
          )}

          {draft ? (
            <SolutionDraftView
              draft={draft}
              requirements={requirements}
              capabilitySummary={capability?.summary ?? null}
              onDraftChange={onDraftChange}
              onApproved={(solution) => {
                onApprovedChange(solution)
                onDraftChange(null)
              }}
            />
          ) : null}
        </div>

        <aside className="workspace-aside">
          <ReadinessPanel
            readiness={readiness}
            error={readinessError}
            onRetry={onRetryDerived}
          />
          <NextActionPanel
            nextAction={nextAction}
            error={nextActionError}
            onRetry={onRetryDerived}
          />
        </aside>
      </div>
    </div>
  )
}

function toReviewedDraft(draft: SolutionDraft): ReviewedSolutionDraft {
  return {
    customer_id: draft.customer_id,
    solution_objective: draft.solution_objective,
    requirement_traces: draft.requirement_traces ?? [],
    components: draft.components.map((component, index) => ({
      ...component,
      grounding_type: component.grounding_type,
      unresolved_note: component.unresolved_note,
      evidence_ids: component.evidence_ids ?? [],
      company_evidence: component.company_evidence ?? [],
      localId: `${Date.now()}-${index}`,
      reviewStatus: 'pending',
    })),
  }
}

function SolutionDraftView({
  draft,
  requirements,
  capabilitySummary,
  onDraftChange,
  onApproved,
}: {
  draft: ReviewedSolutionDraft
  requirements: Requirement[]
  capabilitySummary: CapabilityMatchesResponse['summary'] | null
  onDraftChange: (draft: ReviewedSolutionDraft) => void
  onApproved: (solution: ApprovedSolution) => void
}) {
  const { t } = useLocale()
  const [editing, setEditing] = useState<ReviewedSolutionComponent | null>(null)
  const [deleting, setDeleting] = useState<ReviewedSolutionComponent | null>(
    null,
  )
  const [approveOpen, setApproveOpen] = useState(false)
  const [approving, setApproving] = useState(false)
  const [approveError, setApproveError] = useState<string | null>(null)
  const byId = useMemo(() => {
    const map = new Map<number, Requirement>()
    for (const requirement of requirements) {
      map.set(requirement.id, requirement)
    }
    return map
  }, [requirements])

  const coverage = useMemo(
    () =>
      computeResponseCoverage(
        draft.requirement_traces,
        draft.components,
        requirements,
      ),
    [draft.requirement_traces, draft.components, requirements],
  )
  const deleteImpact = deleting
    ? computeDeleteImpact(
        draft.components,
        deleting.localId,
        requirements,
        draft.requirement_traces,
      )
    : null
  const reviewedCount = draft.components.filter(
    (component) =>
      component.reviewStatus === 'accepted' ||
      component.reviewStatus === 'edited',
  ).length
  const pendingCount = draft.components.filter(
    (component) => component.reviewStatus === 'pending',
  ).length
  const unresolvedCount = draft.components.filter(
    (component) =>
      component.grounding_type === 'validation_required' ||
      component.grounding_type === 'capability_gap',
  ).length
  const coverageIncomplete =
    coverage.coveredRequirements < coverage.totalRequirements ||
    draft.components.length === 0
  const canApprove = pendingCount === 0 && !coverageIncomplete

  function updateComponent(
    localId: string,
    updater: (component: ReviewedSolutionComponent) => ReviewedSolutionComponent,
  ) {
    onDraftChange({
      ...draft,
      components: draft.components.map((component) =>
        component.localId === localId ? updater(component) : component,
      ),
    })
  }

  function unresolvedNoteLabel(type: GroundingType): string {
    if (type === 'partially_grounded') {
      return t('solution.pendingPartial')
    }
    if (type === 'capability_gap') {
      return t('solution.pendingGap')
    }
    return t('solution.pendingValidation')
  }

  return (
    <section className="solution-draft">
      <div className="solution-draft-header">
        <div>
          <h3 className="solution-draft-title">{t('solution.draftTitle')}</h3>
          <p className="solution-draft-note">{t('solution.draftNote')}</p>
          <p className="review-progress">
            {t('solution.reviewedCount', {
              done: reviewedCount,
              total: draft.components.length,
            })}
          </p>
        </div>
        <span className="draft-badge">{t('solution.aiDraft')}</span>
      </div>

      <div className="solution-objective-card">
        <p className="field-label">{t('solution.objective')}</p>
        <p className="history-value">{draft.solution_objective}</p>
      </div>

      <SolutionCoverageCards
        response={coverage}
        capability={capabilitySummary}
      />

      <h3 className="history-section-title">{t('solution.components')}</h3>
      {draft.components.length === 0 ? (
        <p className="history-empty">{t('solution.noComponents')}</p>
      ) : (
        <div className="solution-component-list">
          {draft.components.map((component) => {
            const resolvedRequirements = component.requirement_ids.flatMap(
              (requirementId) => {
                const requirement = byId.get(requirementId)
                return requirement ? [requirement] : []
              },
            )
            return (
              <article
                className={`solution-component-card is-${component.reviewStatus} is-grounding-${component.grounding_type}`}
                key={component.localId}
              >
                <div className="req-item-top">
                  <h4 className="req-category">{component.name}</h4>
                  <div className="component-status-row">
                    <GroundingBadge type={component.grounding_type} />
                    <ReviewStatusLabel status={component.reviewStatus} />
                  </div>
                </div>
                <p className="req-value">{component.description}</p>
                <div className="source-block">
                  <p className="field-label">{t('solution.why')}</p>
                  <p className="req-value">{component.why_recommended}</p>
                </div>
                <div className="source-block">
                  <p className="field-label">{t('solution.coveredReqs')}</p>
                  <ul className="linked-req-list">
                    {resolvedRequirements.length === 0 ? (
                      <li className="linked-req is-missing">
                        {t('solution.noLinked')}
                      </li>
                    ) : (
                      resolvedRequirements.map((requirement) => (
                        <li key={requirement.id} className="linked-req">
                          <span className="linked-req-category">
                            {translateOrSelf(t, 'category', requirement.category)}
                          </span>
                          <span className="linked-req-value">
                            {requirement.current_value?.trim() || t('common.dash')}
                          </span>
                        </li>
                      ))
                    )}
                  </ul>
                </div>
                {component.unresolved_note &&
                component.grounding_type !== 'grounded' ? (
                  <div className="source-block">
                    <p className="field-label">
                      {unresolvedNoteLabel(component.grounding_type)}
                    </p>
                    <p className="req-value">{component.unresolved_note}</p>
                  </div>
                ) : null}
                <CompanyEvidenceList
                  evidence={component.company_evidence}
                  groundingType={component.grounding_type}
                />
                <div className="req-card-actions">
                  {component.reviewStatus !== 'accepted' ? (
                    <button
                      type="button"
                      className="text-action"
                      onClick={() =>
                        updateComponent(component.localId, (item) => ({
                          ...item,
                          reviewStatus: 'accepted',
                        }))
                      }
                    >
                      {t('solution.accept')}
                    </button>
                  ) : null}
                  <button
                    type="button"
                    className="text-action is-subtle"
                    onClick={() => setEditing(component)}
                  >
                    {t('common.edit')}
                  </button>
                  <button
                    type="button"
                    className="text-action is-danger"
                    onClick={() => setDeleting(component)}
                  >
                    {t('common.delete')}
                  </button>
                </div>
              </article>
            )
          })}
        </div>
      )}

      <div className="approve-bar">
        {pendingCount > 0 ? (
          <p className="approve-hint">
            {t('solution.pendingHint', { n: pendingCount })}
          </p>
        ) : null}
        {coverageIncomplete ? (
          <p className="approve-hint">{t('solution.coverageHint')}</p>
        ) : null}
        {unresolvedCount > 0 ? (
          <p className="approve-hint">
            {t('solution.unresolvedHint', { n: unresolvedCount })}
          </p>
        ) : null}
        <button
          type="button"
          className="btn btn-primary"
          disabled={!canApprove}
          onClick={() => {
            if (!canApprove) {
              return
            }
            setApproveError(null)
            setApproveOpen(true)
          }}
        >
          {t('solution.approve')}
        </button>
      </div>

      {editing ? (
        <EditSolutionComponentModal
          component={editing}
          onClose={() => setEditing(null)}
          onSave={(update) => {
            updateComponent(editing.localId, (item) => ({
              ...item,
              ...update,
              reviewStatus: 'edited',
            }))
            setEditing(null)
          }}
        />
      ) : null}
      {deleting && deleteImpact ? (
        <DeleteSolutionComponentModal
          component={deleting}
          impact={deleteImpact}
          onClose={() => setDeleting(null)}
          onConfirm={() => {
            onDraftChange({
              ...draft,
              components: draft.components.filter(
                (component) => component.localId !== deleting.localId,
              ),
              requirement_traces: deleteImpact.remainingTraces,
            })
            setDeleting(null)
          }}
        />
      ) : null}
      {approveOpen ? (
        <ApproveSolutionModal
          componentCount={draft.components.length}
          coverage={coverage}
          unresolvedCount={unresolvedCount}
          submitting={approving}
          error={approveError}
          onClose={() => {
            if (!approving) {
              setApproveOpen(false)
            }
          }}
          onConfirm={() => {
            void (async () => {
              if (approving) {
                return
              }
              setApproving(true)
              setApproveError(null)
              try {
                const approved = await approveSolution(draft.customer_id, draft)
                onApproved(approved)
              } catch (error) {
                console.error(error)
                setApproveError(t('solution.approveError'))
              } finally {
                setApproving(false)
              }
            })()
          }}
        />
      ) : null}
    </section>
  )
}

function GroundingBadge({ type }: { type: GroundingType }) {
  const { t } = useLocale()
  return (
    <span className={`capability-badge capability-badge-grounding-${type}`}>
      {translateOrSelf(t, 'grounding', type)}
    </span>
  )
}

function CompanyEvidenceList({
  evidence,
  groundingType,
}: {
  evidence: CompanyEvidenceRef[]
  groundingType: GroundingType
}) {
  const { t } = useLocale()
  if (groundingType === 'validation_required') {
    return (
      <p className="capability-muted">{t('solution.validationNoEvidence')}</p>
    )
  }
  if (!evidence.length) {
    return null
  }
  return (
    <div className="source-block">
      <p className="field-label">{t('solution.companyEvidence')}</p>
      {evidence.map((item, index) => (
        <figure className="capability-excerpt" key={`${item.document_id}-${index}`}>
          <figcaption>
            {item.document_filename}
            {item.page_number != null
              ? ` · ${t('common.pageN', { n: item.page_number })}`
              : ''}
          </figcaption>
          <blockquote>“{item.excerpt}”</blockquote>
        </figure>
      ))}
    </div>
  )
}

function ReviewStatusLabel({
  status,
}: {
  status: ReviewedSolutionComponent['reviewStatus']
}) {
  const { t } = useLocale()
  if (status === 'accepted') {
    return (
      <span className="status-dot-label status-confirmed">
        <span className="status-dot" aria-hidden="true" />
        {translateOrSelf(t, 'status', 'accepted')}
      </span>
    )
  }
  if (status === 'edited') {
    return (
      <span className="status-dot-label status-edited">
        <span className="status-dot" aria-hidden="true" />
        {translateOrSelf(t, 'status', 'edited')}
      </span>
    )
  }
  return (
    <span className="status-dot-label status-missing">
      <span className="status-dot" aria-hidden="true" />
      {translateOrSelf(t, 'status', 'pending')}
    </span>
  )
}

