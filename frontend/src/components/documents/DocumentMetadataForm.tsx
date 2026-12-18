import { useState, type FormEvent } from 'react'
import type {
  DocumentCategory,
  DocumentUpdatePayload,
  KnowledgeDocument,
} from '../../types/document'

type DocumentMetadataFormProps = {
  document: KnowledgeDocument
  categories: DocumentCategory[]
  isBusy: boolean
  isSaving: boolean
  onCancel: () => void
  onSubmit: (data: DocumentUpdatePayload) => Promise<boolean>
}

export function DocumentMetadataForm({
  document,
  categories,
  isBusy,
  isSaving,
  onCancel,
  onSubmit,
}: DocumentMetadataFormProps) {
  const [title, setTitle] = useState(document.title)
  const [description, setDescription] = useState(document.description ?? '')
  const [author, setAuthor] = useState(document.document_author ?? '')
  const [documentDate, setDocumentDate] = useState(
    document.document_date?.slice(0, 10) ?? '',
  )
  const [tags, setTags] = useState(document.tags.join(', '))
  const [categoryIds, setCategoryIds] = useState(
    document.categories.map((category) => category.id),
  )

  function toggleCategory(categoryId: string) {
    setCategoryIds((current) =>
      current.includes(categoryId)
        ? current.filter((id) => id !== categoryId)
        : [...current, categoryId],
    )
  }

  async function submitUpdate(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    await onSubmit({
      title: title.trim(),
      description: description.trim() || null,
      document_author: author.trim() || null,
      document_date: documentDate || null,
      tags: [
        ...new Set(tags.split(',').map((tag) => tag.trim()).filter(Boolean)),
      ],
      category_ids: categoryIds,
    })
  }

  return (
    <form
      className="document-edit-form"
      onSubmit={(event) => void submitUpdate(event)}
    >
      <label>
        Titolo
        <input
          type="text"
          maxLength={240}
          required
          value={title}
          disabled={isBusy}
          onChange={(event) => setTitle(event.target.value)}
        />
      </label>
      <label>
        Autore del documento
        <input
          type="text"
          maxLength={240}
          value={author}
          disabled={isBusy}
          onChange={(event) => setAuthor(event.target.value)}
        />
      </label>
      <label>
        Data del documento
        <input
          type="date"
          value={documentDate}
          disabled={isBusy}
          onChange={(event) => setDocumentDate(event.target.value)}
        />
      </label>
      <label className="document-edit-wide">
        Descrizione
        <textarea
          maxLength={5000}
          rows={3}
          value={description}
          disabled={isBusy}
          onChange={(event) => setDescription(event.target.value)}
        />
      </label>
      <label className="document-edit-wide">
        Tag
        <input
          type="text"
          maxLength={6000}
          placeholder="Separati da virgola"
          value={tags}
          disabled={isBusy}
          onChange={(event) => setTags(event.target.value)}
        />
      </label>
      <fieldset className="documents-category-picker document-edit-wide">
        <legend>Categorie</legend>
        <div className="documents-category-options">
          {categories.map((category) => (
            <label key={category.id}>
              <input
                type="checkbox"
                checked={categoryIds.includes(category.id)}
                disabled={isBusy}
                onChange={() => toggleCategory(category.id)}
              />
              {category.name}
            </label>
          ))}
        </div>
        <span className="documents-inline-status">
          Se non selezioni categorie, verrà assegnata “Senza categoria”.
        </span>
      </fieldset>
      <div className="documents-upload-actions document-edit-wide">
        <button
          className="primary-button"
          type="submit"
          disabled={isBusy || !title.trim()}
        >
          {isSaving ? 'Salvataggio...' : 'Salva modifiche'}
        </button>
        <button
          className="secondary-button"
          type="button"
          disabled={isBusy}
          onClick={onCancel}
        >
          Annulla
        </button>
      </div>
    </form>
  )
}
