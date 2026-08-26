import { useEffect, useMemo, useState } from 'react'
import { Link } from 'react-router-dom'
import {
  getCapabilityMatches,
  runCapabilityMatching,
} from '../api/client'
import { translateOrSelf, useLocale } from '../i18n'
import {
  CAPABILITY_VERIFIABLE_CATEGORIES,
  type CapabilityMatchItem,
  type CapabilityMatchesResponse,
  type Requirement,
} from '../types'

type CapabilityMatchingPanelProps = {
  customerId: number
  requirements: Requirement[]
  refreshNonce?: number
  onMatchesChange?: (data: CapabilityMatchesResponse | null) => void
}

function requirementFingerprint(requirements: Requirement[]): string {
  return requirements
    .filter((item) =>
      (CAPABILITY_VERIFIABLE_CATEGORIES as readonly string[]).includes(item.category),
    )
    .map(
      (item) =>
        `${item.id}:${item.status}:${item.updated_at}:${item.current_value ?? ''}`,
    )
    .join('|')
}

export function CapabilityMatchingPanel({
  customerId,
  requirements,
  refreshNonce = 0,
  onMatchesChange,
}: CapabilityMatchingPanelProps) {
  const { t } = useLocale()
  const [data, setData] = useState<CapabilityMatchesResponse | null>(null)
  const [loading, setLoading] = useState(true)
  const [running, setRunning] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [expandedIds, setExpandedIds] = useState<Set<number>>(new Set())
  const fingerprint = useMemo(
    () => requirementFingerprint(requirements),
    [requirements],
  )

  useEffect(() => {
    let cancelled = false
    setLoading(true)
    setError(null)
    void getCapabilityMatches(customerId)
      .then((result) => {
        if (!cancelled) {
          setData(result)
          onMatchesChange?.(result)
        }
      })
      .catch(() => {
        if (!cancelled) {
          setData(null)
          onMatchesChange?.(null)
          setError(t('capabilityPanel.loadError'))
        }
      })
      .finally(() => {
        if (!cancelled) {
          setLoading(false)
        }
      })
    return () => {
      cancelled = true
    }
  }, [customerId, fingerprint, refreshNonce, onMatchesChange])

  async function handleMatch() {
    if (running) {
      return
    }
    setRunning(true)
    setError(null)
    try {
      const result = await runCapabilityMatching(customerId)
      setData(result)
      onMatchesChange?.(result)
    } catch {
      setError(t('capabilityPanel.runError'))
    } finally {
      setRunning(false)
    }
  }

  const hasDocuments = (data?.company_document_count ?? 0) > 0
  const matches = data?.matches ?? []
  const summary = data?.summary

  return (
    <section className="capability-panel">
      <header className="capability-header">
        <h3 className="capability-title">{t('capabilityPanel.title')}</h3>
        <p className="capability-subtitle">{t('capabilityPanel.subtitle')}</p>
      </header>

      {loading ? (
        <p className="capability-muted">{t('capabilityPanel.loading')}</p>
      ) : !hasDocuments ? (
        <div className="capability-empty">
          <p className="capability-empty-title">{t('capabilityPanel.noDocsTitle')}</p>
          <p className="capability-muted">{t('capabilityPanel.noDocsCopy')}</p>
          <Link className="btn btn-secondary" to="/documents">
            {t('capabilityPanel.goDocs')}
          </Link>
        </div>
      ) : (
        <>
          {summary && matches.length > 0 ? (
            <div className="capability-summary">
              <div className="capability-summary-title">
                {t('capabilityPanel.coverage')}
              </div>
              <p className="capability-summary-count">
                {t('capabilityPanel.reqCount', {
                  n: summary.confirmed_requirement_count,
                })}
              </p>
              <ul className="capability-summary-list">
                <li>
                  {t('capabilityPanel.supportedN', { n: summary.supported })}
                </li>
                <li>
                  {t('capabilityPanel.partialN', {
                    n: summary.partially_supported,
                  })}
                </li>
                <li>{t('capabilityPanel.gapN', { n: summary.gap })}</li>
                <li>
                  {t('capabilityPanel.unverifiedN', { n: summary.unverified })}
                </li>
              </ul>
            </div>
          ) : null}

          {data?.rematch_needed ? (
            <p className="capability-stale">{t('capabilityPanel.stale')}</p>
          ) : matches.length === 0 ? (
            <p className="capability-empty-title">{t('capabilityPanel.notRun')}</p>
          ) : null}

          <button
            type="button"
            className="btn btn-primary"
            disabled={running}
            onClick={() => {
              void handleMatch()
            }}
          >
            {running ? t('capabilityPanel.matching') : t('capabilityPanel.match')}
          </button>

          {error ? <p className="modal-error">{error}</p> : null}

          {matches.length > 0 ? (
            <ul className="capability-results">
              {matches.map((item) => (
                <CapabilityMatchCard
                  key={item.requirement_id}
                  item={item}
                  expanded={expandedIds.has(item.requirement_id)}
                  onToggleExpand={() => {
                    setExpandedIds((current) => {
                      const next = new Set(current)
                      if (next.has(item.requirement_id)) {
                        next.delete(item.requirement_id)
                      } else {
                        next.add(item.requirement_id)
                      }
                      return next
                    })
                  }}
                />
              ))}
            </ul>
          ) : null}
        </>
      )}
    </section>
  )
}

function CapabilityMatchCard({
  item,
  expanded,
  onToggleExpand,
}: {
  item: CapabilityMatchItem
  expanded: boolean
  onToggleExpand: () => void
}) {
  const { t } = useLocale()
  const primary = item.evidence[0]
  const extra = item.evidence.slice(1)

  return (
    <li className="capability-result">
      <div className="capability-result-top">
        <div>
          <div className="capability-category">
            {translateOrSelf(t, 'category', item.category)}
          </div>
          <p className="capability-value">
            {item.current_value || t('capabilityPanel.emptyValue')}
          </p>
        </div>
        <span className={`capability-badge capability-badge-${item.status}`}>
          {translateOrSelf(t, 'capability', item.status)}
        </span>
      </div>

      <div className="capability-reason-label">{t('capabilityPanel.reason')}</div>
      <p className="capability-reason">{item.reason}</p>

      {primary ? (
        <div className="capability-evidence">
          <div className="capability-evidence-label">
            {t('capabilityPanel.evidence')}
          </div>
          <EvidenceBlock evidence={primary} />
          {extra.length > 0 ? (
            <>
              <button
                type="button"
                className="capability-more"
                onClick={onToggleExpand}
              >
                {expanded
                  ? t('capabilityPanel.hideExtra')
                  : t('capabilityPanel.showExtra', { n: extra.length })}
              </button>
              {expanded
                ? extra.map((entry, index) => (
                    <EvidenceBlock
                      key={`${entry.document_id}-${index}`}
                      evidence={entry}
                    />
                  ))
                : null}
            </>
          ) : null}
        </div>
      ) : item.status === 'unverified' ? null : (
        <p className="capability-muted">{t('capabilityPanel.noEvidence')}</p>
      )}
    </li>
  )
}

function EvidenceBlock({
  evidence,
}: {
  evidence: CapabilityMatchItem['evidence'][number]
}) {
  const { t } = useLocale()

  return (
    <figure className="capability-excerpt">
      <figcaption>
        {evidence.document_filename}
        {evidence.page_number != null
          ? ` · ${t('common.pageN', { n: evidence.page_number })}`
          : ''}
      </figcaption>
      <blockquote>“{evidence.excerpt}”</blockquote>
    </figure>
  )
}
