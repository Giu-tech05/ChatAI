import { useState, type FormEvent } from 'react'
import type {
  DocumentCategory,
  DocumentCategoryUpdatePayload,
} from '../../types/document'

const DEFAULT_CATEGORY = 'Senza categoria'

type CategoryManagementPanelProps = {
  categories: DocumentCategory[]
  isLoading: boolean
  error: string | null
  onUpdate: (
    categoryId: string,
    data: DocumentCategoryUpdatePayload,
  ) => Promise<boolean>
  onDelete: (categoryId: string) => Promise<boolean>
}

export function CategoryManagementPanel({
  categories,
  isLoading,
  error,
  onUpdate,
  onDelete,
}: CategoryManagementPanelProps) {
  const [busyCategoryId, setBusyCategoryId] = useState<string | null>(null)

  async function updateCategory(
    categoryId: string,
    data: DocumentCategoryUpdatePayload,
  ) {
    setBusyCategoryId(categoryId)
    try {
      return await onUpdate(categoryId, data)
    } finally {
      setBusyCategoryId(null)
    }
  }

  async function deleteCategory(categoryId: string) {
    setBusyCategoryId(categoryId)
    try {
      return await onDelete(categoryId)
    } finally {
      setBusyCategoryId(null)
    }
  }

  return (
    <section className="admin-card category-management-panel">
      <div className="admin-section-heading">
        <h2>Gestisci categorie</h2>
        <span>{categories.length} categorie</span>
      </div>
      {error && (
        <p className="admin-feedback error" role="alert">
          {error}
        </p>
      )}
      {isLoading ? (
        <p className="admin-hint" role="status">
          Caricamento categorie...
        </p>
      ) : categories.length === 0 ? (
        <p className="admin-hint">Non ci sono categorie da gestire.</p>
      ) : (
        <ul className="category-management-list">
          {categories.map((category) => (
            <CategoryManagementEntry
              key={category.id}
              category={category}
              isBusy={busyCategoryId !== null}
              isProcessing={busyCategoryId === category.id}
              onUpdate={updateCategory}
              onDelete={deleteCategory}
            />
          ))}
        </ul>
      )}
    </section>
  )
}

type CategoryManagementEntryProps = {
  category: DocumentCategory
  isBusy: boolean
  isProcessing: boolean
  onUpdate: (
    categoryId: string,
    data: DocumentCategoryUpdatePayload,
  ) => Promise<boolean>
  onDelete: (categoryId: string) => Promise<boolean>
}

function CategoryManagementEntry({
  category,
  isBusy,
  isProcessing,
  onUpdate,
  onDelete,
}: CategoryManagementEntryProps) {
  const [isEditing, setIsEditing] = useState(false)
  const [name, setName] = useState(category.name)
  const [description, setDescription] = useState(category.description ?? '')
  const isDefault = category.name === DEFAULT_CATEGORY

  async function submitUpdate(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const updated = await onUpdate(category.id, {
      name: name.trim(),
      description: description.trim() || null,
    })
    if (updated) setIsEditing(false)
  }

  function cancelEdit() {
    setName(category.name)
    setDescription(category.description ?? '')
    setIsEditing(false)
  }

  function confirmDelete() {
    const confirmed = window.confirm(
      `Eliminare "${category.name}"? I documenti non verranno eliminati. Se non hanno altre categorie, saranno assegnati a "${DEFAULT_CATEGORY}".`,
    )
    if (confirmed) void onDelete(category.id)
  }

  return (
    <li className="category-management-entry">
      {isEditing ? (
        <form
          className="category-management-editor"
          onSubmit={(event) => void submitUpdate(event)}
        >
          <label>
            Nome
            <input
              type="text"
              value={name}
              maxLength={120}
              required
              autoFocus
              disabled={isBusy}
              onChange={(event) => setName(event.target.value)}
            />
          </label>
          <label>
            Descrizione
            <textarea
              value={description}
              maxLength={500}
              rows={2}
              disabled={isBusy}
              onChange={(event) => setDescription(event.target.value)}
            />
          </label>
          <div className="category-management-actions">
            <button
              className="primary-button"
              type="submit"
              disabled={isBusy || !name.trim()}
            >
              {isProcessing ? 'Salvataggio...' : 'Salva'}
            </button>
            <button
              className="secondary-button"
              type="button"
              disabled={isBusy}
              onClick={cancelEdit}
            >
              Annulla
            </button>
          </div>
        </form>
      ) : (
        <div className="category-management-row">
          <div className="category-management-details">
            <strong>{category.name}</strong>
            {category.description && <p>{category.description}</p>}
          </div>
          {isDefault ? (
            <span className="category-system-badge">Categoria di sistema</span>
          ) : (
            <div className="category-management-actions">
              <button
                className="secondary-button"
                type="button"
                disabled={isBusy}
                onClick={() => setIsEditing(true)}
              >
                Modifica
              </button>
              <button
                className="secondary-button danger-button"
                type="button"
                disabled={isBusy}
                onClick={confirmDelete}
              >
                {isProcessing ? 'Eliminazione...' : 'Elimina'}
              </button>
            </div>
          )}
        </div>
      )}
    </li>
  )
}
