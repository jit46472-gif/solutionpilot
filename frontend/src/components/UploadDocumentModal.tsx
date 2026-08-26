import { useEffect, useId, useState, type FormEvent } from 'react'
import { uploadCompanyDocument } from '../api/client'
import { useLocale } from '../i18n'
import type { CompanyDocument } from '../types'

const MAX_BYTES = 10 * 1024 * 1024

type UploadDocumentModalProps = {
  onClose: () => void
  onUploaded: (document: CompanyDocument) => void
}

export function UploadDocumentModal({
  onClose,
  onUploaded,
}: UploadDocumentModalProps) {
  const { t } = useLocale()
  const titleId = useId()
  const [file, setFile] = useState<File | null>(null)
  const [fileError, setFileError] = useState<string | null>(null)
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

    if (!file) {
      setFileError(t('documents.needPdf'))
      return
    }
    if (!file.name.toLowerCase().endsWith('.pdf')) {
      setFileError(t('documents.pdfOnly'))
      return
    }
    if (file.size > MAX_BYTES) {
      setFileError(t('documents.tooLarge'))
      return
    }

    setFileError(null)
    setSubmitError(null)
    setSubmitting(true)
    try {
      const document = await uploadCompanyDocument(file)
      onUploaded(document)
    } catch (error) {
      console.error(error)
      setSubmitError(
        error instanceof Error ? error.message : t('documents.parseFail'),
      )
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
          {t('documents.uploadTitle')}
        </h2>
        <p className="modal-subtitle">{t('documents.uploadHelp')}</p>
        <form onSubmit={(event) => void handleSubmit(event)}>
          <label className="modal-field">
            {t('documents.chooseFile')}
            <input
              type="file"
              accept="application/pdf,.pdf"
              disabled={submitting}
              onChange={(event) => {
                const next = event.target.files?.[0] ?? null
                setFile(next)
                setFileError(null)
                setSubmitError(null)
              }}
            />
            {fileError ? <span className="field-error">{fileError}</span> : null}
          </label>
          <p className="modal-subtitle">{t('documents.uploadScanNote')}</p>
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
              {submitting ? t('documents.uploading') : t('documents.uploadSubmit')}
            </button>
          </div>
        </form>
      </div>
    </div>
  )
}
