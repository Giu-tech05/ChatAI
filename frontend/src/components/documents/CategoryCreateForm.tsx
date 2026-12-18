import { useState, type FormEvent } from 'react'
import type { DocumentCategoryCreatePayload } from '../../types/document'

type CategoryCreateFormProps = {
  isCreating: boolean
  error: string | null
  onCancel: () => void
  onSubmit: (data: DocumentCategoryCreatePayload) => Promise<boolean>
}

export function CategoryCreateForm({
  isCreating,
  error,
  onCancel,
  onSubmit,
}: CategoryCreateFormProps) {
  const [name, setName] = useState('')
  const [description, setDescription] = useState('')

  async function submitCategory(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const created = await onSubmit({
      name: name.trim(),
      description: description.trim() || null,
    })
    if (created) {
      setName('')
      setDescription('')
    }
  }

  return (
    <form
      className="admin-card documents-upload-form"
      onSubmit={(event) => void submitCategory(event)}
    >
      <div className="admin-section-heading">
        <h2>Nuova categoria</h2>
        <span>Nome obbligatorio, descrizione facoltativa</span>
      </div>
      {error && (
        <p className="admin-feedback error" role="alert">
          {error}
        </p>
      )}
      <div className="documents-upload-fields">
        <label>
          Nome <span aria-hidden="true">*</span>
          <input
            type="text"
            value={name}
            maxLength={120}
            required
            autoFocus
            disabled={isCreating}
            onChange={(event) => setName(event.target.value)}
          />
        </label>
        <label className="documents-upload-wide">
          Descrizione
          <textarea
            value={description}
            maxLength={500}
            rows={2}
            disabled={isCreating}
            onChange={(event) => setDescription(event.target.value)}
          />
        </label>
      </div>
      <div className="documents-upload-actions">
        <button
          className="primary-button"
          type="submit"
          disabled={isCreating || !name.trim()}
        >
          {isCreating ? 'Creazione...' : 'Crea categoria'}
        </button>
        <button
          className="secondary-button"
          type="button"
          disabled={isCreating}
          onClick={onCancel}
        >
          Annulla
        </button>
      </div>
    </form>
  )
}
