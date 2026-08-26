import { useEffect, useId, useState, type FormEvent } from 'react'
import { createCustomer } from '../api/client'
import { useLocale } from '../i18n'
import type { Customer } from '../types'

type NewCustomerModalProps = {
  onClose: () => void
  onCreated: (customer: Customer) => void
}

export function NewCustomerModal({ onClose, onCreated }: NewCustomerModalProps) {
  const { t } = useLocale()
  const titleId = useId()
  const [name, setName] = useState('')
  const [industry, setIndustry] = useState('')
  const [background, setBackground] = useState('')
  const [nameError, setNameError] = useState<string | null>(null)
  const [industryError, setIndustryError] = useState<string | null>(null)
  const [submitError, setSubmitError] = useState<string | null>(null)
  const [submitting, setSubmitting] = useState(false)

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

    const trimmedName = name.trim()
    const trimmedIndustry = industry.trim()
    const trimmedBackground = background.trim()
    const nextNameError = trimmedName ? null : t('newCustomer.nameRequired')
    const nextIndustryError = trimmedIndustry ? null : t('newCustomer.industryRequired')
    setNameError(nextNameError)
    setIndustryError(nextIndustryError)
    setSubmitError(null)

    if (nextNameError || nextIndustryError) {
      return
    }

    setSubmitting(true)
    try {
      const customer = await createCustomer({
        name: trimmedName,
        industry: trimmedIndustry,
        background: trimmedBackground ? trimmedBackground : null,
      })
      onCreated(customer)
    } catch (error) {
      console.error(error)
      setSubmitError(t('newCustomer.submitError'))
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
        className="modal-card"
        role="dialog"
        aria-modal="true"
        aria-labelledby={titleId}
        onClick={(event) => event.stopPropagation()}
      >
        <h2 id={titleId} className="modal-title">
          {t('newCustomer.title')}
        </h2>
        <p className="modal-subtitle">{t('newCustomer.subtitle')}</p>

        <form onSubmit={(event) => void handleSubmit(event)}>
          <label className="modal-field">
            <span>{t('newCustomer.name')}</span>
            <input
              type="text"
              value={name}
              onChange={(event) => setName(event.target.value)}
              placeholder={t('newCustomer.namePlaceholder')}
              autoFocus
            />
            {nameError ? <span className="field-error">{nameError}</span> : null}
          </label>

          <label className="modal-field">
            <span>{t('newCustomer.industry')}</span>
            <input
              type="text"
              value={industry}
              onChange={(event) => setIndustry(event.target.value)}
              placeholder={t('newCustomer.industryPlaceholder')}
            />
            {industryError ? (
              <span className="field-error">{industryError}</span>
            ) : null}
          </label>

          <label className="modal-field">
            <span>{t('newCustomer.background')}</span>
            <textarea
              value={background}
              onChange={(event) => setBackground(event.target.value)}
              placeholder={t('newCustomer.backgroundPlaceholder')}
              rows={4}
            />
          </label>

          {submitError ? <p className="modal-error">{submitError}</p> : null}

          <div className="modal-actions">
            <button
              type="button"
              className="btn btn-secondary"
              disabled={submitting}
              onClick={onClose}
            >
              {t('common.cancel')}
            </button>
            <button type="submit" className="btn btn-primary" disabled={submitting}>
              {submitting ? t('newCustomer.creating') : t('newCustomer.create')}
            </button>
          </div>
        </form>
      </div>
    </div>
  )
}
