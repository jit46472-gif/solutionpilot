import { useEffect, useId, useState, type FormEvent } from 'react'
import { useLocale } from '../i18n'
import type { ReviewedSolutionComponent } from '../types'

type EditSolutionComponentModalProps = {
  component: ReviewedSolutionComponent
  onClose: () => void
  onSave: (update: {
    name: string
    description: string
    why_recommended: string
  }) => void
}

export function EditSolutionComponentModal({
  component,
  onClose,
  onSave,
}: EditSolutionComponentModalProps) {
  const { t } = useLocale()
  const titleId = useId()
  const [name, setName] = useState(component.name)
  const [description, setDescription] = useState(component.description)
  const [whyRecommended, setWhyRecommended] = useState(component.why_recommended)
  const [nameError, setNameError] = useState<string | null>(null)
  const [descriptionError, setDescriptionError] = useState<string | null>(null)

  useEffect(() => {
    function onKeyDown(event: KeyboardEvent) {
      if (event.key === 'Escape') {
        onClose()
      }
    }
    window.addEventListener('keydown', onKeyDown)
    return () => window.removeEventListener('keydown', onKeyDown)
  }, [onClose])

  function handleSubmit(event: FormEvent) {
    event.preventDefault()
    const trimmedName = name.trim()
    const trimmedDescription = description.trim()
    const nextNameError = trimmedName ? null : t('editComponent.nameRequired')
    const nextDescriptionError = trimmedDescription
      ? null
      : t('editComponent.descRequired')
    setNameError(nextNameError)
    setDescriptionError(nextDescriptionError)
    if (nextNameError || nextDescriptionError) {
      return
    }
    onSave({
      name: trimmedName,
      description: trimmedDescription,
      why_recommended: whyRecommended.trim(),
    })
  }

  return (
    <div className="modal-overlay" onClick={onClose}>
      <div
        className="modal-card modal-card-wide"
        role="dialog"
        aria-modal="true"
        aria-labelledby={titleId}
        onClick={(event) => event.stopPropagation()}
      >
        <h2 id={titleId} className="modal-title">
          {t('editComponent.title')}
        </h2>
        <form onSubmit={handleSubmit}>
          <label className="modal-field">
            {t('editComponent.name')}
            <input
              type="text"
              value={name}
              onChange={(event) => setName(event.target.value)}
            />
            {nameError ? <span className="field-error">{nameError}</span> : null}
          </label>
          <label className="modal-field">
            {t('editComponent.description')}
            <textarea
              rows={4}
              value={description}
              onChange={(event) => setDescription(event.target.value)}
            />
            {descriptionError ? (
              <span className="field-error">{descriptionError}</span>
            ) : null}
          </label>
          <label className="modal-field">
            {t('editComponent.why')}
            <textarea
              rows={4}
              value={whyRecommended}
              onChange={(event) => setWhyRecommended(event.target.value)}
            />
          </label>
          <div className="modal-actions">
            <button type="button" className="btn btn-secondary" onClick={onClose}>
              {t('common.cancel')}
            </button>
            <button type="submit" className="btn btn-primary">
              {t('editComponent.save')}
            </button>
          </div>
        </form>
      </div>
    </div>
  )
}
