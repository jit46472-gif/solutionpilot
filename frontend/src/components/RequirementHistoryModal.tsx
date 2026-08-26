import { useEffect, useId, useState } from 'react'
import { getRequirementHistory } from '../api/client'
import { translateOrSelf, useLocale } from '../i18n'
import { formatHistoryDate } from '../lib/format'
import type { Requirement, RequirementHistoryItem } from '../types'

type RequirementHistoryModalProps = {
  requirement: Requirement
  onClose: () => void
}

export function RequirementHistoryModal({
  requirement,
  onClose,
}: RequirementHistoryModalProps) {
  const { t, locale } = useLocale()
  const titleId = useId()
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [history, setHistory] = useState<RequirementHistoryItem[]>([])

  useEffect(() => {
    let cancelled = false

    async function load() {
      setLoading(true)
      setError(null)
      try {
        const data = await getRequirementHistory(requirement.id)
        if (!cancelled) {
          setHistory(data.history)
        }
      } catch (loadError) {
        console.error(loadError)
        if (!cancelled) {
          setError(t('history.loadError'))
        }
      } finally {
        if (!cancelled) {
          setLoading(false)
        }
      }
    }

    void load()
    return () => {
      cancelled = true
    }
  }, [requirement.id])

  useEffect(() => {
    function onKeyDown(event: KeyboardEvent) {
      if (event.key === 'Escape') {
        onClose()
      }
    }
    window.addEventListener('keydown', onKeyDown)
    return () => window.removeEventListener('keydown', onKeyDown)
  }, [onClose])

  return (
    <div className="modal-overlay" onClick={onClose}>
      <div
        className="modal-card modal-card-wide history-modal"
        role="dialog"
        aria-modal="true"
        aria-labelledby={titleId}
        onClick={(event) => event.stopPropagation()}
      >
        <h2 id={titleId} className="modal-title">
          {t('history.title')}
        </h2>

        <section className="history-current">
          <p className="field-label">{t('history.current')}</p>
          <p className="history-value">
            {requirement.current_value?.trim() || t('common.dash')}
          </p>
          <span className={`status-dot-label status-${requirement.status}`}>
            <span className="status-dot" aria-hidden="true" />
            {translateOrSelf(t, 'status', requirement.status)}
          </span>
        </section>

        <h3 className="history-section-title">{t('history.versions')}</h3>

        {loading ? <p className="history-empty">{t('common.loading')}</p> : null}
        {error ? <p className="modal-error">{error}</p> : null}
        {!loading && !error && history.length === 0 ? (
          <div className="history-empty">
            <p>{t('history.emptyTitle')}</p>
            <p>{t('history.emptyCopy')}</p>
          </div>
        ) : null}
        {!loading && !error && history.length > 0 ? (
          <ol className="history-list">
            {history.map((item) => (
              <li key={item.version_number} className="history-item">
                <div className="history-item-top">
                  <span>
                    {t('history.version', {
                      n: item.version_number,
                      date: formatHistoryDate(item.created_at, locale),
                    })}
                  </span>
                  <span className={`status-dot-label status-${item.status}`}>
                    <span className="status-dot" aria-hidden="true" />
                    {translateOrSelf(t, 'status', item.status)}
                  </span>
                </div>
                <p className="history-value">
                  {item.current_value?.trim() || t('common.dash')}
                </p>
                {item.source_text?.trim() ? (
                  <div className="source-block">
                    <p className="field-label">{t('history.source')}</p>
                    <blockquote>{item.source_text}</blockquote>
                  </div>
                ) : null}
              </li>
            ))}
          </ol>
        ) : null}

        <div className="modal-actions">
          <button type="button" className="btn btn-secondary" onClick={onClose}>
            {t('common.close')}
          </button>
        </div>
      </div>
    </div>
  )
}
