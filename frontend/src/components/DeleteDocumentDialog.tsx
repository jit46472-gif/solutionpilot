import { useEffect, useState } from 'react'
import { deleteCompanyDocument } from '../api/client'
import { useLocale } from '../i18n'
import type { CompanyDocument } from '../types'

type DeleteDocumentDialogProps = {
  document: CompanyDocument
  onClose: () => void
  onDeleted: (documentId: number) => void
}

export function DeleteDocumentDialog({
  document,
  onClose,
  onDeleted,
}: DeleteDocumentDialogProps) {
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
      await deleteCompanyDocument(document.id)
      onDeleted(document.id)
    } catch (err) {
      console.error(err)
      setError(t('documents.deleteError'))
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
        aria-labelledby="delete-document-title"
        onClick={(event) => event.stopPropagation()}
      >
        <h2 id="delete-document-title" className="modal-title">
          {t('documents.deleteTitle')}
        </h2>
        <p className="modal-subtitle">{t('documents.deleteCopy')}</p>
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
            {submitting ? t('common.deleting') : t('documents.deleteConfirm')}
          </button>
        </div>
      </div>
    </div>
  )
}
