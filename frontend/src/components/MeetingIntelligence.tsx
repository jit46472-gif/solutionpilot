import { Loader2, Sparkles } from 'lucide-react'
import { useState } from 'react'
import { extractRequirements, reviewRequirements } from '../api/client'
import { translateOrSelf, useLocale } from '../i18n'
import type { Vars } from '../i18n/types'
import type {
  ExtractedRequirement,
  ReconciliationType,
  ReviewAction,
  ReviewRequirementsResponse,
} from '../types'

type MeetingIntelligenceProps = {
  customerId: number
  onReviewSaved: () => void
}

export function MeetingIntelligence({
  customerId,
  onReviewSaved,
}: MeetingIntelligenceProps) {
  const { t } = useLocale()
  const [transcript, setTranscript] = useState('')
  const [extracting, setExtracting] = useState(false)
  const [candidates, setCandidates] = useState<ExtractedRequirement[] | null>(
    null,
  )
  const [extractedFrom, setExtractedFrom] = useState<string | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [decisions, setDecisions] = useState<Record<number, ReviewAction>>({})
  const [saving, setSaving] = useState(false)
  const [saved, setSaved] = useState(false)
  const [saveError, setSaveError] = useState<string | null>(null)
  const [saveSummary, setSaveSummary] = useState<string | null>(null)

  const characterCount = Array.from(transcript).length
  const canExtract = transcript.trim().length > 0 && !extracting
  const transcriptChanged =
    extractedFrom !== null && transcript !== extractedFrom
  const allReviewed =
    candidates !== null &&
    candidates.length > 0 &&
    candidates.every((_, index) => decisions[index] !== undefined)
  const canSave = allReviewed && !saving && !saved

  async function runExtraction() {
    if (!transcript.trim() || extracting) {
      return
    }

    setExtracting(true)
    setError(null)
    try {
      const results = await extractRequirements(customerId, transcript)
      setCandidates(results)
      setExtractedFrom(transcript)
      setDecisions({})
      setSaved(false)
      setSaveError(null)
      setSaveSummary(null)
    } catch (err) {
      console.error(err)
      setError(t('meeting.extractError'))
    } finally {
      setExtracting(false)
    }
  }

  async function saveReviews() {
    if (!candidates || !canSave) {
      return
    }

    setSaving(true)
    setSaveError(null)
    try {
      const payload = candidates.map((candidate, index) => ({
        action: decisions[index],
        category: candidate.category,
        current_value: candidate.current_value,
        status: statusForAction(decisions[index], candidate.status),
        source_text: candidate.source_text,
        matched_requirement_id: candidate.matched_requirement_id ?? null,
      }))
      const result = await reviewRequirements(customerId, payload)
      setSaved(true)
      setSaveSummary(formatSaveSummary(result, t))
      onReviewSaved()
    } catch (err) {
      console.error(err)
      setSaveError(t('meeting.saveFailed'))
    } finally {
      setSaving(false)
    }
  }

  return (
    <section className="intel">
      <div className="intel-header">
        <span className="intel-icon" aria-hidden="true">
          <Sparkles size={16} strokeWidth={1.8} />
        </span>
        <div>
          <h2 className="section-title">{t('meeting.title')}</h2>
          <p className="section-subtitle">{t('meeting.subtitle')}</p>
        </div>
      </div>

      <div className="transcript-panel">
        <div className="transcript-label">{t('meeting.transcript')}</div>
        <p className="section-subtitle">{t('meeting.transcriptHelp')}</p>
        <textarea
          className="transcript-input"
          value={transcript}
          onChange={(event) => setTranscript(event.target.value)}
          placeholder={t('meeting.placeholder')}
          rows={12}
        />
        <div className="transcript-footer">
          <span className="char-count">
            {t('meeting.chars', { n: characterCount })}
          </span>
          <button
            type="button"
            className="btn btn-primary"
            disabled={!canExtract}
            onClick={() => {
              void runExtraction()
            }}
          >
            {extracting ? (
              <>
                <Loader2 size={15} className="spin" />
                {t('meeting.analyzing')}
              </>
            ) : (
              <>
                <Sparkles size={15} />
                {t('meeting.extract')}
              </>
            )}
          </button>
        </div>
      </div>

      {error ? (
        <div className="panel-error intel-error">
          <div className="error-title">{t('meeting.extractError')}</div>
          <button
            type="button"
            className="btn btn-secondary"
            disabled={extracting || !transcript.trim()}
            onClick={() => {
              void runExtraction()
            }}
          >
            {t('common.retry')}
          </button>
        </div>
      ) : null}

      {candidates !== null ? (
        <div className="candidates-section">
          <div className="section-header compact">
            <div>
              <h2 className="section-title">{t('meeting.candidatesTitle')}</h2>
              <p className="section-subtitle">{t('meeting.candidatesSubtitle')}</p>
            </div>
            <span className="candidate-count">
              {t('meeting.candidateCount', { n: candidates.length })}
            </span>
          </div>

          {transcriptChanged ? (
            <p className="context-note">{t('meeting.transcriptChanged')}</p>
          ) : null}

          <p className="review-banner">{t('meeting.reviewBanner')}</p>

          {candidates.length === 0 ? (
            <div className="empty-state">
              <div className="empty-title">{t('meeting.noneTitle')}</div>
              <p className="empty-copy">{t('meeting.noneCopy')}</p>
            </div>
          ) : (
            <>
              <div className="candidate-list">
                {candidates.map((candidate, index) => (
                  <CandidateReviewCard
                    key={`${candidate.category}-${index}`}
                    candidate={candidate}
                    decision={decisions[index]}
                    saved={saved}
                    onDecide={(action) =>
                      setDecisions((current) => ({
                        ...current,
                        [index]: action,
                      }))
                    }
                  />
                ))}
              </div>

              {saveSummary ? (
                <p className="save-success">{saveSummary}</p>
              ) : null}

              {saveError ? (
                <div className="panel-error intel-error">
                  <div className="error-title">{t('meeting.saveFailed')}</div>
                  <button
                    type="button"
                    className="btn btn-secondary"
                    disabled={saving}
                    onClick={() => {
                      void saveReviews()
                    }}
                  >
                    {t('common.retry')}
                  </button>
                </div>
              ) : null}

              <div className="save-bar">
                <button
                  type="button"
                  className="btn btn-primary"
                  disabled={!canSave}
                  onClick={() => {
                    void saveReviews()
                  }}
                >
                  {saving ? (
                    <>
                      <Loader2 size={15} className="spin" />
                      {t('meeting.saving')}
                    </>
                  ) : saved ? (
                    t('meeting.saved')
                  ) : (
                    t('meeting.saveReview')
                  )}
                </button>
              </div>
            </>
          )}
        </div>
      ) : null}
    </section>
  )
}

function reconciliationType(
  candidate: ExtractedRequirement,
): ReconciliationType {
  return candidate.reconciliation_type ?? 'new'
}

function reconLabelKey(type: ReconciliationType): string {
  if (type === 'duplicate') {
    return 'meeting.reconDuplicate'
  }
  if (type === 'update') {
    return 'meeting.reconUpdate'
  }
  if (type === 'resolve') {
    return 'meeting.reconResolve'
  }
  return 'meeting.reconNew'
}

type CandidateReviewCardProps = {
  candidate: ExtractedRequirement
  decision: ReviewAction | undefined
  saved: boolean
  onDecide: (action: ReviewAction) => void
}

function CandidateReviewCard({
  candidate,
  decision,
  saved,
  onDecide,
}: CandidateReviewCardProps) {
  const { t } = useLocale()
  const type = reconciliationType(candidate)
  const matched = candidate.matched_requirement
  const ignored = decision === 'reject' || decision === 'ignore'
  const applied =
    decision === 'confirm' ||
    decision === 'keep_uncertain' ||
    decision === 'update_existing' ||
    decision === 'update_and_confirm' ||
    decision === 'create_as_new'

  return (
    <article
      className={`candidate${ignored ? ' is-rejected' : ''}${applied ? ' is-confirmed' : ''}`}
    >
      <div className="candidate-grid">
        <div>
          <div className="field-label">{t('meeting.category')}</div>
          <div className="field-value">
            {translateOrSelf(t, 'category', candidate.category)}
          </div>
        </div>
        <div>
          <div className="field-label">{t('meeting.value')}</div>
          <div className="field-value">{candidate.current_value}</div>
        </div>
        <div>
          <div className="field-label">{t('meeting.status')}</div>
          <span className={`status-dot-label status-${candidate.status}`}>
            <span className="status-dot" aria-hidden="true" />
            {translateOrSelf(t, 'status', candidate.status)}
          </span>
        </div>
      </div>

      <div className="recon-meta">
        <div>
          <div className="field-label">{t('meeting.aiRecommendation')}</div>
          <div className="field-value">{t(reconLabelKey(type))}</div>
        </div>
        {candidate.reconciliation_reason ? (
          <div>
            <div className="field-label">{t('meeting.reconReason')}</div>
            <div className="field-value recon-reason">
              {candidate.reconciliation_reason}
            </div>
          </div>
        ) : null}
      </div>

      {type !== 'new' && matched ? (
        <div className="recon-compare">
          <div className="source-block">
            <div className="field-label">
              {type === 'resolve'
                ? t('meeting.existingUncertain')
                : t('meeting.existingRequirement')}
            </div>
            <blockquote>
              {matched.current_value || t('requirements.notCaptured')}
            </blockquote>
          </div>
          <div className="source-block">
            <div className="field-label">{t('meeting.newMeetingInfo')}</div>
            <blockquote>{candidate.current_value}</blockquote>
          </div>
        </div>
      ) : null}

      <div className="source-block">
        <div className="field-label">{t('meeting.sourceEvidence')}</div>
        <blockquote>{candidate.source_text}</blockquote>
      </div>

      <div
        className="review-actions"
        role="group"
        aria-label={t('meeting.reviewAria')}
      >
        {type === 'new' ? (
          <>
            <ReviewButton
              selected={decision === 'confirm'}
              suggested={candidate.status === 'confirmed' && !decision}
              disabled={saved}
              onClick={() => onDecide('confirm')}
            >
              {decision === 'confirm'
                ? t('meeting.confirmed')
                : t('meeting.confirm')}
            </ReviewButton>
            <ReviewButton
              selected={decision === 'keep_uncertain'}
              suggested={candidate.status === 'uncertain' && !decision}
              uncertain
              disabled={saved}
              onClick={() => onDecide('keep_uncertain')}
            >
              {decision === 'keep_uncertain'
                ? t('meeting.keepUncertainOn')
                : t('meeting.keepUncertain')}
            </ReviewButton>
            <ReviewButton
              selected={decision === 'reject'}
              reject
              disabled={saved}
              onClick={() => onDecide('reject')}
            >
              {t('meeting.reject')}
            </ReviewButton>
          </>
        ) : null}

        {type === 'duplicate' ? (
          <>
            <ReviewButton
              selected={decision === 'ignore'}
              suggested={!decision}
              disabled={saved}
              onClick={() => onDecide('ignore')}
            >
              {decision === 'ignore'
                ? t('meeting.keepExistingOn')
                : t('meeting.keepExisting')}
            </ReviewButton>
            <ReviewButton
              selected={decision === 'create_as_new'}
              disabled={saved}
              onClick={() => onDecide('create_as_new')}
            >
              {t('meeting.createAsNew')}
            </ReviewButton>
            <ReviewButton
              selected={decision === 'reject'}
              reject
              disabled={saved}
              onClick={() => onDecide('reject')}
            >
              {t('meeting.reject')}
            </ReviewButton>
          </>
        ) : null}

        {type === 'update' ? (
          <>
            <ReviewButton
              selected={decision === 'update_existing'}
              suggested={!decision}
              disabled={saved}
              onClick={() => onDecide('update_existing')}
            >
              {decision === 'update_existing'
                ? t('meeting.updateExistingOn')
                : t('meeting.updateExisting')}
            </ReviewButton>
            <ReviewButton
              selected={decision === 'create_as_new'}
              disabled={saved}
              onClick={() => onDecide('create_as_new')}
            >
              {t('meeting.createAsNew')}
            </ReviewButton>
            <ReviewButton
              selected={decision === 'ignore'}
              reject
              disabled={saved}
              onClick={() => onDecide('ignore')}
            >
              {t('meeting.ignore')}
            </ReviewButton>
          </>
        ) : null}

        {type === 'resolve' ? (
          <>
            <ReviewButton
              selected={decision === 'update_and_confirm'}
              suggested={!decision}
              disabled={saved}
              onClick={() => onDecide('update_and_confirm')}
            >
              {decision === 'update_and_confirm'
                ? t('meeting.updateAndConfirmOn')
                : t('meeting.updateAndConfirm')}
            </ReviewButton>
            <ReviewButton
              selected={decision === 'create_as_new'}
              disabled={saved}
              onClick={() => onDecide('create_as_new')}
            >
              {t('meeting.createAsNew')}
            </ReviewButton>
            <ReviewButton
              selected={decision === 'ignore'}
              reject
              disabled={saved}
              onClick={() => onDecide('ignore')}
            >
              {t('meeting.ignore')}
            </ReviewButton>
          </>
        ) : null}
      </div>
    </article>
  )
}

function ReviewButton({
  selected,
  suggested,
  uncertain,
  reject,
  disabled,
  onClick,
  children,
}: {
  selected: boolean
  suggested?: boolean
  uncertain?: boolean
  reject?: boolean
  disabled: boolean
  onClick: () => void
  children: string
}) {
  const className = [
    'review-btn',
    selected ? 'is-selected' : '',
    selected && uncertain ? 'is-uncertain' : '',
    selected && reject ? 'is-reject' : '',
    suggested ? 'is-suggested' : '',
  ]
    .filter(Boolean)
    .join(' ')

  return (
    <button
      type="button"
      className={className}
      disabled={disabled}
      onClick={onClick}
    >
      {children}
    </button>
  )
}

function statusForAction(action: ReviewAction, extractedStatus: string): string {
  if (action === 'confirm' || action === 'update_and_confirm') {
    return 'confirmed'
  }
  if (action === 'keep_uncertain') {
    return 'uncertain'
  }
  return extractedStatus
}

function formatSaveSummary(
  result: ReviewRequirementsResponse,
  t: (key: string, vars?: Vars) => string,
): string {
  return t('meeting.saveSummary', {
    created: result.created_count ?? 0,
    updated: result.updated_count ?? 0,
    ignored: result.ignored_count ?? 0,
    rejected: result.rejected_count,
  })
}
