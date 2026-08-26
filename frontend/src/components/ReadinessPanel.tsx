import { translateOrSelf, useLocale } from '../i18n'
import type { Readiness } from '../types'

type ReadinessPanelProps = {
  readiness: Readiness | null
  error: string | null
  onRetry: () => void
}

function solutionStateClass(status: string | undefined) {
  if (status === 'ready') {
    return 'readiness-ready'
  }
  if (status === 'capability_gap') {
    return 'readiness-not_ready'
  }
  return 'readiness-warning'
}

export function ReadinessPanel({
  readiness,
  error,
  onRetry,
}: ReadinessPanelProps) {
  const { t } = useLocale()
  const p0Confirmed = readiness?.p0_confirmed_count ?? 0
  const p0Total = readiness?.p0_total ?? 6
  const solutionStatus = readiness?.solution_readiness_status

  return (
    <section className="side-panel">
      <h2 className="panel-title">{t('readinessPanel.title')}</h2>
      {error ? (
        <div className="panel-error">
          <div className="error-title">{t('readinessPanel.loadError')}</div>
          <button type="button" className="btn btn-secondary" onClick={onRetry}>
            {t('common.retry')}
          </button>
        </div>
      ) : readiness ? (
        <>
          <div
            className={`readiness-state readiness-${readiness.readiness_status}`}
          >
            {translateOrSelf(t, 'status', readiness.readiness_status)}
          </div>
          <p className="readiness-gaps">
            {t('readinessPanel.p0Progress', {
              confirmed: p0Confirmed,
              total: p0Total,
            })}
          </p>
          <p className="readiness-gaps">
            {readiness.blocking_gap_count === 0
              ? t('readinessPanel.noGaps')
              : t('readinessPanel.gaps', { count: readiness.blocking_gap_count })}
          </p>
          {readiness.blocking_gaps.length > 0 ? (
            <ul className="gap-list">
              {readiness.blocking_gaps.map((gap) => (
                <li key={`${gap.category}-${gap.status}`}>
                  <span>{translateOrSelf(t, 'category', gap.category)}</span>
                  <span className={`status-dot-label status-${gap.status}`}>
                    <span className="status-dot" aria-hidden="true" />
                    {translateOrSelf(t, 'status', gap.status)}
                  </span>
                </li>
              ))}
            </ul>
          ) : null}

          {solutionStatus ? (
            <div className="solution-readiness-block">
              <h3 className="panel-kicker">{t('readinessPanel.solutionTitle')}</h3>
              <div className={`readiness-state ${solutionStateClass(solutionStatus)}`}>
                {translateOrSelf(t, 'solutionStatus', solutionStatus)}
              </div>
              <p className="readiness-gaps">
                {t('readinessPanel.capabilityCounts', {
                  supported: readiness.capability_supported ?? 0,
                  partial: readiness.capability_partially_supported ?? 0,
                  unverified: readiness.capability_unverified ?? 0,
                  gap: readiness.capability_gap ?? 0,
                })}
              </p>
            </div>
          ) : null}
        </>
      ) : null}
    </section>
  )
}
