import type { ApprovedSolution, CapabilityMatchSummary, CompanyEvidenceRef, GroundingType, Requirement } from '../types'
import { exportSolutionBrief } from '../api/client'
import { translateOrSelf, useLocale } from '../i18n'
import { formatDateTime } from '../lib/format'
import { computeResponseCoverage } from '../lib/solutionCoverage'
import { SolutionCoverageCards } from './SolutionCoverageCards'
import { useState } from 'react'

type ApprovedSolutionViewProps = {
  customerId: number
  solution: ApprovedSolution
  requirements: Requirement[]
  capabilitySummary: CapabilityMatchSummary | null
}

export function ApprovedSolutionView({
  customerId,
  solution,
  requirements,
  capabilitySummary,
}: ApprovedSolutionViewProps) {
  const { t, locale } = useLocale()
  const tracesRecorded = Boolean(solution.traces_recorded)
  const coverage = tracesRecorded
    ? computeResponseCoverage(
        solution.requirement_traces,
        solution.components,
        requirements,
      )
    : null
  const needsReview = solution.status === 'needs_review'
  const groundingStale = Boolean(solution.grounding_stale)
  const unresolved =
    (solution.unresolved_validation_count ?? 0) +
    (solution.capability_gap_count ?? 0)
  const [exporting, setExporting] = useState(false)
  const [exportError, setExportError] = useState<string | null>(null)

  async function handleExport() {
    if (exporting) {
      return
    }
    setExporting(true)
    setExportError(null)
    try {
      const { blob, filename } = await exportSolutionBrief(customerId)
      const url = URL.createObjectURL(blob)
      const link = document.createElement('a')
      link.href = url
      link.download = filename
      document.body.appendChild(link)
      link.click()
      link.remove()
      URL.revokeObjectURL(url)
    } catch (error) {
      setExportError(
        error instanceof Error ? error.message : t('errors.exportPdf'),
      )
    } finally {
      setExporting(false)
    }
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
          <h3 className="solution-draft-title">{t('approved.title')}</h3>
          <p className="solution-draft-note">
            {t('approved.approvedAt', {
              date: formatDateTime(solution.approved_at, locale),
            })}
          </p>
        </div>
        <div className="approved-solution-actions">
          {needsReview ? (
            <span className="draft-badge badge-warning">
              {t('approved.needsReview')}
            </span>
          ) : unresolved > 0 ? (
            <span className="draft-badge badge-warning">
              {t('approved.approvedWithIssues', { n: unresolved })}
            </span>
          ) : (
            <span className="draft-badge badge-approved">
              {translateOrSelf(t, 'status', 'approved')}
            </span>
          )}
          <button
            type="button"
            className="btn btn-secondary"
            disabled={exporting}
            onClick={() => {
              void handleExport()
            }}
          >
            {exporting ? t('approved.exporting') : t('approved.exportPdf')}
          </button>
        </div>
      </div>
      {exportError ? <p className="modal-error">{exportError}</p> : null}
      {needsReview ? (
        <p className="solution-draft-note" style={{ marginTop: 0, marginBottom: 12 }}>
          {t('approved.exportStaleNote')}
        </p>
      ) : null}

      {needsReview ? (
        <section className="needs-review-card">
          <p className="delete-impact-warning">{t('approved.needsReview')}</p>
          <p className="req-value">
            {groundingStale ? t('approved.staleCopy') : t('approved.reqChangedCopy')}
          </p>
          {solution.changes.length > 0 ? (
            <>
              <p className="field-label" style={{ marginTop: 14 }}>
                {t('approved.changedReqs')}
              </p>
              <ul className="change-list">
                {solution.changes.map((change) => (
                  <li
                    key={`${change.requirement_id}-${change.category}`}
                    className="change-item"
                  >
                    <p className="linked-req-category">
                      {translateOrSelf(
                        t,
                        'category',
                        change.current_category || change.category,
                      )}
                    </p>
                    <div className="change-grid">
                      <div>
                        <p className="field-label">{t('approved.atApproval')}</p>
                        <p className="req-value">
                          {change.snapshot_current_value?.trim() || t('common.dash')}
                        </p>
                        {change.snapshot_status ? (
                          <p className="req-updated">
                            {translateOrSelf(t, 'status', change.snapshot_status)}
                          </p>
                        ) : null}
                        {change.snapshot_source_text?.trim() ? (
                          <p className="req-updated">
                            {change.snapshot_source_text}
                          </p>
                        ) : null}
                      </div>
                      <div>
                        <p className="field-label">{t('approved.currentReq')}</p>
                        <p className="req-value">
                          {change.current_value?.trim() || t('common.dash')}
                        </p>
                        {change.current_status ? (
                          <p className="req-updated">
                            {translateOrSelf(t, 'status', change.current_status)}
                          </p>
                        ) : null}
                        {change.current_source_text?.trim() ? (
                          <p className="req-updated">
                            {change.current_source_text}
                          </p>
                        ) : null}
                      </div>
                    </div>
                  </li>
                ))}
              </ul>
            </>
          ) : null}
          {solution.affected_components.length > 0 ? (
            <div className="source-block">
              <p className="field-label">{t('approved.affected')}</p>
              <ul className="uncovered-category-list">
                {solution.affected_components.map((component) => (
                  <li key={component.id}>{component.name}</li>
                ))}
              </ul>
            </div>
          ) : null}
        </section>
      ) : null}

      <div className="solution-objective-card">
        <p className="field-label">{t('solution.objective')}</p>
        <p className="history-value">{solution.solution_objective}</p>
      </div>

      <SolutionCoverageCards
        response={coverage}
        tracesUnknown={!tracesRecorded}
        capability={capabilitySummary}
      />

      <h3 className="history-section-title">{t('solution.components')}</h3>
      <div className="solution-component-list">
        {solution.components.map((component) => {
          const resolved = requirements.filter((requirement) =>
            component.requirement_ids.includes(requirement.id),
          )
          return (
            <article className="solution-component-card is-accepted" key={component.id}>
              <div className="req-item-top">
                <h4 className="req-category">{component.name}</h4>
                <div className="component-status-row">
                  {component.grounding_type ? (
                    <span
                      className={`capability-badge capability-badge-grounding-${component.grounding_type}`}
                    >
                      {translateOrSelf(t, 'grounding', component.grounding_type)}
                    </span>
                  ) : null}
                  <span className="status-dot-label status-confirmed">
                    <span className="status-dot" aria-hidden="true" />
                    {translateOrSelf(
                      t,
                      'status',
                      component.review_state === 'edited' ? 'edited' : 'accepted',
                    )}
                  </span>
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
                  {resolved.map((requirement) => (
                    <li key={requirement.id} className="linked-req">
                      <span className="linked-req-category">
                        {translateOrSelf(t, 'category', requirement.category)}
                      </span>
                      <span className="linked-req-value">
                        {requirement.current_value?.trim() || t('common.dash')}
                      </span>
                    </li>
                  ))}
                </ul>
              </div>
              {component.unresolved_note &&
              component.grounding_type &&
              component.grounding_type !== 'grounded' ? (
                <div className="source-block">
                  <p className="field-label">
                    {unresolvedNoteLabel(component.grounding_type)}
                  </p>
                  <p className="req-value">{component.unresolved_note}</p>
                </div>
              ) : null}
              <ApprovedCompanyEvidence
                evidence={component.company_evidence ?? []}
                groundingType={component.grounding_type}
              />
            </article>
          )
        })}
      </div>
    </section>
  )
}

function ApprovedCompanyEvidence({
  evidence,
  groundingType,
}: {
  evidence: CompanyEvidenceRef[]
  groundingType?: GroundingType
}) {
  const { t } = useLocale()
  if (groundingType === 'validation_required') {
    return <p className="capability-muted">{t('approved.validationNote')}</p>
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
