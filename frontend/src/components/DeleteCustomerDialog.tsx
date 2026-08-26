import { useEffect, useState } from 'react'
import { deleteCustomer } from '../api/client'
import { useLocale } from '../i18n'
import type { Customer } from '../types'

type DeleteCustomerDialogProps = {
  customer: Customer
  onClose: () => void
  onDeleted: () => void
}

export function DeleteCustomerDialog({
  customer,
  onClose,
  onDeleted,
}: DeleteCustomerDialogProps) {
  const { t } = useLocale()
  const [submitting, setSubmitting] = useState(false)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    function onKeyDown(event: KeyboardEvent) {
      if (event.key === 'Escape' && !submitting) {
        onClose()
      }
    }
    window.addEventListener('keydown', onKeyDown)
    return () => window.removeEventListener('keydown', onKeyDown)
  }, [onClose, submitting])

  async function handleDelete() {
    if (submitting) {
      return
    }
    setSubmitting(true)
    setError(null)
    try {
      await deleteCustomer(customer.id)
      onDeleted()
    } catch (err) {
      console.error(err)
      setError(t('deleteCustomer.error'))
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
        aria-labelledby="delete-customer-title"
        onClick={(event) => event.stopPropagation()}
      >
        <h2 id="delete-customer-title" className="modal-title">
          {t('deleteCustomer.title')}
        </h2>
        <p className="modal-subtitle">
          {t('deleteCustomer.copy', { name: customer.name })}
        </p>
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
            className="btn btn-danger"
            disabled={submitting}
            onClick={() => {
              void handleDelete()
            }}
          >
            {submitting ? t('common.deleting') : t('deleteCustomer.confirm')}
          </button>
        </div>
      </div>
    </div>
  )
}
