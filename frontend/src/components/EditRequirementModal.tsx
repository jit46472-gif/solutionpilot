import { useEffect, useId, useState, type FormEvent } from 'react'
import { updateRequirement } from '../api/client'
import { translateOrSelf, useLocale } from '../i18n'
import { formatUpdatedAt } from '../lib/format'
import {
  REQUIREMENT_STATUSES,
  type Requirement,
  type RequirementStatus,
} from '../types'

type EditRequirementModalProps = {
  requirement: Requirement
  onClose: () => void
  onSaved: (requirement: Requirement) => void
}

function isRequirementStatus(value: string): value is RequirementStatus {
  return REQUIREMENT_STATUSES.includes(value as RequirementStatus)
}

export function EditRequirementModal({
  requirement,
  onClose,
  onSaved,
}: EditRequirementModalProps) {
  const { t, locale } = useLocale()
  const titleId = useId()
  const [currentValue, setCurrentValue] = useState(
    requirement.current_value ?? '',
  )
  const [status, setStatus] = useState<RequirementStatus>(
    isRequirementStatus(requirement.status) ? requirement.status : 'uncertain',
  )
  const [sourceText, setSourceText] = useState(requirement.source_text ?? '')
  const [submitting, setSubmitting] = useState(false)
  const [submitError, setSubmitError] = useState<string | null>(null)

  useEffect(() => {
    function onKeyDown(event: KeyboardEvent) {
      if (event.key === 'Escape' && !submitting) {
        onClose()
      }
    }
    window.addEventListener('keydown', onKeyDown)
    return () => window.removeEventListener('keydown', onKeyDown)
  }, [onClose, submitting])

  async function handleSubmit(event: FormEvent) {
    event.preventDefault()
    if (submitting) {
      return
    }

    setSubmitting(true)
    setSubmitError(null)
    try {
      const updated = await updateRequirement(requirement.id, {
        current_value: currentValue.trim() ? currentValue.trim() : null,
        status,
        source_text: sourceText.trim() ? sourceText.trim() : null,
      })
      onSaved(updated)
    } catch (error) {
      console.error(error)
      setSubmitError(t('editReq.saveError'))
    } finally {
      setSubmitting(false)
    }
  }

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
          {t('editReq.title')}
        </h2>
        <p className="modal-subtitle req-edit-note">{t('editReq.note')}</p>
        <form onSubmit={(event) => void handleSubmit(event)}>
          <label className="modal-field">
            {t('editReq.category')}
            <input
              type="text"
              value={translateOrSelf(t, 'category', requirement.category)}
              readOnly
              disabled
            />
          </label>
          <label className="modal-field">
            {t('editReq.currentValue')}
            <input
              type="text"
              value={currentValue}
              onChange={(event) => setCurrentValue(event.target.value)}
              disabled={submitting}
            />
          </label>
          <label className="modal-field">
            {t('editReq.status')}
            <select
              value={status}
              onChange={(event) =>
                setStatus(event.target.value as RequirementStatus)
              }
              disabled={submitting}
            >
              {REQUIREMENT_STATUSES.map((option) => (
                <option key={option} value={option}>
                  {translateOrSelf(t, 'status', option)}
                </option>
              ))}
            </select>
          </label>
          <label className="modal-field">
            {t('editReq.source')}
            <textarea
              rows={4}
              value={sourceText}
              onChange={(event) => setSourceText(event.target.value)}
              disabled={submitting}
            />
          </label>
          <p className="req-edit-meta">
            {t('requirements.lastUpdated', {
              date: formatUpdatedAt(requirement.updated_at, locale),
            })}
          </p>
          {submitError ? <p className="modal-error">{submitError}</p> : null}
          <div className="modal-actions">
            <button
              type="button"
              className="btn btn-secondary"
              onClick={onClose}
              disabled={submitting}
            >
              {t('common.cancel')}
            </button>
            <button type="submit" className="btn btn-primary" disabled={submitting}>
              {submitting ? t('common.saving') : t('editReq.save')}
            </button>
          </div>
        </form>
      </div>
    </div>
  )
}
