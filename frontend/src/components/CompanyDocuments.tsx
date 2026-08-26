import { Plus } from 'lucide-react'
import { useCallback, useEffect, useState } from 'react'
import {
  getCompanyDocument,
  getCompanyDocuments,
} from '../api/client'
import { translateOrSelf, useLocale } from '../i18n'
import { formatDateTime } from '../lib/format'
import type { CompanyDocument, CompanyDocumentDetail } from '../types'
import { DeleteDocumentDialog } from './DeleteDocumentDialog'
import { DocumentDetailModal } from './DocumentDetailModal'
import { UploadDocumentModal } from './UploadDocumentModal'

export function CompanyDocuments() {
  const { t, locale } = useLocale()
  const [documents, setDocuments] = useState<CompanyDocument[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [uploadOpen, setUploadOpen] = useState(false)
  const [deleteTarget, setDeleteTarget] = useState<CompanyDocument | null>(null)
  const [detail, setDetail] = useState<CompanyDocumentDetail | null>(null)
  const [detailLoading, setDetailLoading] = useState(false)
  const [detailError, setDetailError] = useState<string | null>(null)

  const loadDocuments = useCallback(async () => {
    setLoading(true)
    setError(null)
    try {
      const data = await getCompanyDocuments()
      setDocuments(data)
    } catch {
      setDocuments([])
      setError(t('documents.loadError'))
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => {
    void loadDocuments()
  }, [loadDocuments])

  async function openDetail(documentId: number) {
    setDetailLoading(true)
    setDetailError(null)
    try {
      const data = await getCompanyDocument(documentId)
      setDetail(data)
    } catch {
      setDetailError(t('documents.detailError'))
      setDetail(null)
    } finally {
      setDetailLoading(false)
    }
  }

  return (
    <div className="page">
      <header className="page-header">
        <div>
          <div className="eyebrow">{t('documents.eyebrow')}</div>
          <h1 className="page-title">{t('documents.title')}</h1>
          <p className="page-subtitle">{t('documents.subtitle')}</p>
          <p className="page-note">{t('documents.note')}</p>
        </div>
        <button
          type="button"
          className="btn btn-primary"
          onClick={() => setUploadOpen(true)}
        >
          <Plus size={15} />
          {t('documents.upload')}
        </button>
      </header>

      <section>
        <div className="list-card">
          <div className="list-head document-head">
            <span>{t('documents.colName')}</span>
            <span>{t('documents.colPages')}</span>
            <span>{t('documents.colStatus')}</span>
            <span>{t('documents.colUploaded')}</span>
            <span className="col-action">{t('documents.colActions')}</span>
          </div>

          {loading ? (
            <div className="empty-state">
              <div className="empty-title">{t('common.loading')}</div>
            </div>
          ) : null}

          {!loading && error ? (
            <div className="error-state">
              <div className="error-title">{error}</div>
              <button
                type="button"
                className="btn btn-secondary"
                onClick={() => {
                  void loadDocuments()
                }}
              >
                {t('common.retry')}
              </button>
            </div>
          ) : null}

          {!loading && !error && documents.length === 0 ? (
            <div className="empty-state">
              <div className="empty-title">{t('documents.emptyTitle')}</div>
              <p className="empty-copy">{t('documents.emptyCopy')}</p>
            </div>
          ) : null}

          {!loading && !error
            ? documents.map((document) => (
                <div className="document-row" key={document.id}>
                  <span className="document-name">
                    {document.original_filename}
                  </span>
                  <span>{document.page_count ?? t('common.dash')}</span>
                  <span
                    className={`status-dot-label ${document.extraction_status === 'parsed' ? 'status-confirmed' : 'status-missing'}`}
                  >
                    <span className="status-dot" aria-hidden="true" />
                    {translateOrSelf(t, 'status', document.extraction_status)}
                  </span>
                  <span>{formatDateTime(document.created_at, locale)}</span>
                  <span className="document-actions">
                    <button
                      type="button"
                      className="text-action"
                      onClick={() => {
                        void openDetail(document.id)
                      }}
                    >
                      {t('common.view')}
                    </button>
                    <button
                      type="button"
                      className="text-action is-danger"
                      onClick={() => setDeleteTarget(document)}
                    >
                      {t('documents.delete')}
                    </button>
                  </span>
                </div>
              ))
            : null}
        </div>
      </section>

      {uploadOpen ? (
        <UploadDocumentModal
          onClose={() => setUploadOpen(false)}
          onUploaded={(document) => {
            setDocuments((current) => [
              document,
              ...current.filter((item) => item.id !== document.id),
            ])
            setUploadOpen(false)
          }}
        />
      ) : null}
      {detail || detailLoading || detailError ? (
        <DocumentDetailModal
          detail={detail}
          loading={detailLoading}
          error={detailError}
          onClose={() => {
            setDetail(null)
            setDetailError(null)
          }}
        />
      ) : null}
      {deleteTarget ? (
        <DeleteDocumentDialog
          document={deleteTarget}
          onClose={() => setDeleteTarget(null)}
          onDeleted={(documentId) => {
            setDocuments((current) =>
              current.filter((item) => item.id !== documentId),
            )
            setDeleteTarget(null)
          }}
        />
      ) : null}
    </div>
  )
}
