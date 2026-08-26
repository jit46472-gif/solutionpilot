import { useEffect, useId } from 'react'
import { useLocale } from '../i18n'
import { P0_CATEGORIES } from '../types'
import type { CoverageResult } from '../lib/solutionCoverage'

type ApproveSolutionModalProps = {
  componentCount: number
  coverage: CoverageResult
  unresolvedCount?: number
  submitting: boolean
  error: string | null
  onClose: () => void
  onConfirm: () => void
}

export function ApproveSolutionModal({
  componentCount,
  coverage,
  unresolvedCount = 0,
  submitting,
  error,
  onClose,
  onConfirm,
}: ApproveSolutionModalProps) {
  const { t } = useLocale()
  const titleId = useId()

  useEffect(() => {
    function onKeyDown(event: KeyboardEvent) {
      if (event.key === 'Escape' && !submitting) {
        onClose()
      }
    }
    window.addEventListener('keydown', onKeyDown)
    return () => window.removeEventListener('keydown', onKeyDown)
  }, [onClose, submitting])

  return (
    <div
      className="modal-overlay"
      onClick={() => {
        if (!submitting) {
          onClose()
        }
      }}
    >
      <div
        className="modal-card modal-card-wide"
        role="dialog"
        aria-modal="true"
        aria-labelledby={titleId}
        onClick={(event) => event.stopPropagation()}
      >
        <h2 id={titleId} className="modal-title">
          {t('approveModal.title')}
        </h2>
        <p className="modal-subtitle">{t('approveModal.copy')}</p>
        <ul className="approve-summary">
          <li>
            <span>{t('approveModal.components')}</span>
            <strong>{t('approveModal.componentCount', { n: componentCount })}</strong>
          </li>
          <li>
            <span>{t('approveModal.coverage')}</span>
            <strong>
              {coverage.coveredRequirements} / {coverage.totalRequirements}
            </strong>
          </li>
          <li>
            <span>{t('approveModal.p0')}</span>
            <strong>
              {coverage.coveredCategories} / {P0_CATEGORIES.length}
            </strong>
          </li>
          {unresolvedCount > 0 ? (
            <li>
              <span>{t('approveModal.unresolved')}</span>
              <strong>
                {t('approveModal.unresolvedCount', { n: unresolvedCount })}
              </strong>
            </li>
          ) : null}
        </ul>
        {unresolvedCount > 0 ? (
          <p className="modal-subtitle">{t('approveModal.unresolvedNote')}</p>
        ) : null}
        {error ? <p className="modal-error">{error}</p> : null}
        <div className="modal-actions">
          <button
            type="button"
            className="btn btn-secondary"
            disabled={submitting}
            onClick={onClose}
          >
            {t('common.cancel')}
          </button>
          <button
            type="button"
            className="btn btn-primary"
            disabled={submitting}
            onClick={onConfirm}
          >
            {submitting ? t('approveModal.confirming') : t('approveModal.confirm')}
          </button>
        </div>
      </div>
    </div>
  )
}
