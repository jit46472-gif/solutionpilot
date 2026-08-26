import { useLocale } from '../i18n'
import type { NextAction } from '../types'

type NextActionPanelProps = {
  nextAction: NextAction | null
  error: string | null
  onRetry: () => void
}

export function NextActionPanel({
  nextAction,
  error,
  onRetry,
}: NextActionPanelProps) {
  const { t } = useLocale()

  return (
    <section className="side-panel">
      <h2 className="panel-title">{t('nextAction.title')}</h2>
      {error ? (
        <div className="panel-error">
          <div className="error-title">{t('nextAction.loadError')}</div>
          <button type="button" className="btn btn-secondary" onClick={onRetry}>
            {t('common.retry')}
          </button>
        </div>
      ) : nextAction ? (
        <>
          <p className="next-action-copy">{nextAction.recommended_action}</p>
          <h3 className="panel-kicker">{t('nextAction.why')}</h3>
          <p className="panel-body">{nextAction.reason}</p>
          <h3 className="panel-kicker">{t('nextAction.questions')}</h3>
          {nextAction.suggested_questions.length === 0 ? (
            <p className="panel-body is-muted">{t('nextAction.noQuestions')}</p>
          ) : (
            <ul className="question-list">
              {nextAction.suggested_questions.map((question) => (
                <li key={question}>{question}</li>
              ))}
            </ul>
          )}
        </>
      ) : null}
    </section>
  )
}
