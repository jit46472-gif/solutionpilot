import { useEffect, useId } from 'react'
import { translateOrSelf, useLocale } from '../i18n'
import type { Vars } from '../i18n/types'
import { formatDateTime } from '../lib/format'
import type { CompanyDocumentDetail } from '../types'

type DocumentDetailModalProps = {
  detail: CompanyDocumentDetail | null
  loading: boolean
  error: string | null
  onClose: () => void
}

export function DocumentDetailModal({
  detail,
  loading,
  error,
  onClose,
}: DocumentDetailModalProps) {
  const { t, locale } = useLocale()
  const titleId = useId()

  useEffect(() => {
    function onKeyDown(event: KeyboardEvent) {
      if (event.key === 'Escape') {
        onClose()
      }
    }
    window.addEventListener('keydown', onKeyDown)
    return () => window.removeEventListener('keydown', onKeyDown)
  }, [onClose])

  const pages = groupChunksByPage(detail, t)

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
          {detail?.original_filename ?? t('documents.detailFallback')}
        </h2>
        {loading ? <p className="history-empty">{t('common.loading')}</p> : null}
        {error ? <p className="modal-error">{error}</p> : null}
        {detail ? (
          <>
            <p className="modal-subtitle">
              {detail.page_count != null
                ? t('common.pageCount', { n: detail.page_count })
                : t('common.dash')}{' '}
              · {translateOrSelf(t, 'status', detail.extraction_status)} ·{' '}
              {formatDateTime(detail.created_at, locale)}
            </p>
            <div className="document-preview">
              {pages.length === 0 ? (
                <p className="history-empty">{t('documents.noText')}</p>
              ) : (
                pages.map((page) => (
                  <section key={page.label} className="document-page-preview">
                    <p className="field-label">{page.label}</p>
                    <p className="document-preview-text">{page.text}</p>
                  </section>
                ))
              )}
            </div>
          </>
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

function groupChunksByPage(
  detail: CompanyDocumentDetail | null,
  t: (key: string, vars?: Vars) => string,
) {
  if (!detail) {
    return []
  }
  const grouped = new Map<string, string[]>()
  for (const chunk of detail.chunks) {
    const label =
      chunk.page_number != null
        ? t('documents.pageLabel', { n: chunk.page_number })
        : t('documents.unknownPage')
    const texts = grouped.get(label) ?? []
    texts.push(chunk.text)
    grouped.set(label, texts)
  }
  return [...grouped.entries()].map(([label, texts]) => ({
    label,
    text: texts.join('\n\n'),
  }))
}
