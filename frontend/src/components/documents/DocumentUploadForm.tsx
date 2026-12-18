import { useState, type FormEvent } from 'react'
import type { DocumentCategory } from '../../types/document'

type DocumentUploadFormProps = {
  categories: DocumentCategory[]
  isLoadingCategories: boolean
  isUploading: boolean
  error: string | null
  onCancel: () => void
  onSubmit: (formData: FormData) => Promise<void>
}

export function DocumentUploadForm({
  categories,
  isLoadingCategories,
  isUploading,
  error,
  onCancel,
  onSubmit,
}: DocumentUploadFormProps) {
  const [file, setFile] = useState<File | null>(null)
  const [title, setTitle] = useState('')
  const [description, setDescription] = useState('')
  const [author, setAuthor] = useState('')
  const [documentDate, setDocumentDate] = useState('')
  const [tags, setTags] = useState('')
  const [categoryIds, setCategoryIds] = useState<string[]>([])

  function submitUpload(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (!file) return

    const formData = new FormData()
    formData.append('file', file)
    if (title.trim()) formData.append('title', title.trim())
    if (description.trim()) formData.append('description', description.trim())
    if (author.trim()) formData.append('document_author', author.trim())
    if (documentDate) formData.append('document_date', documentDate)
    formData.append(
      'tags',
      JSON.stringify(
        [...new Set(tags.split(',').map((tag) => tag.trim()).filter(Boolean))],
      ),
    )
    categoryIds.forEach((categoryId) =>
      formData.append('category_ids', categoryId),
    )
    void onSubmit(formData)
  }

  function toggleCategory(categoryId: string) {
    setCategoryIds((current) =>
      current.includes(categoryId)
        ? current.filter((id) => id !== categoryId)
        : [...current, categoryId],
    )
  }

  return (
    <form
      className="admin-card documents-upload-form"
      onSubmit={submitUpload}
    >
      <div className="admin-section-heading">
        <h2>Carica un documento</h2>
        <span>PDF, DOCX, XLSX o TXT</span>
      </div>
      {error && (
        <p className="admin-feedback error" role="alert">
          {error}
        </p>
      )}
      <div className="documents-upload-fields">
        <label className="documents-upload-file">
          File <span aria-hidden="true">*</span>
          <input
            type="file"
            accept=".pdf,.docx,.xlsx,.txt"
            required
            disabled={isUploading}
            onChange={(event) => setFile(event.target.files?.[0] ?? null)}
          />
        </label>
        <label>
          Titolo
          <input
            type="text"
            maxLength={240}
            value={title}
            disabled={isUploading}
            onChange={(event) => setTitle(event.target.value)}
          />
        </label>
        <label>
          Autore del documento
          <input
            type="text"
            maxLength={240}
            value={author}
            disabled={isUploading}
            onChange={(event) => setAuthor(event.target.value)}
          />
        </label>
        <label>
          Data del documento
          <input
            type="date"
            value={documentDate}
            disabled={isUploading}
            onChange={(event) => setDocumentDate(event.target.value)}
          />
        </label>
        <label className="documents-upload-wide">
          Descrizione
          <textarea
            maxLength={5000}
            rows={3}
            value={description}
            disabled={isUploading}
            onChange={(event) => setDescription(event.target.value)}
          />
        </label>
        <label className="documents-upload-wide">
          Tag
          <input
            type="text"
            maxLength={6000}
            placeholder="Separati da virgola"
            value={tags}
            disabled={isUploading}
            onChange={(event) => setTags(event.target.value)}
          />
        </label>
      </div>

      <fieldset className="documents-category-picker">
        <legend>Categorie</legend>
        {isLoadingCategories ? (
          <span className="documents-inline-status">
            Caricamento categorie...
          </span>
        ) : categories.length ? (
          <div className="documents-category-options">
            {categories.map((category) => (
              <label key={category.id}>
                <input
                  type="checkbox"
                  checked={categoryIds.includes(category.id)}
                  disabled={isUploading}
                  onChange={() => toggleCategory(category.id)}
                />
                {category.name}
              </label>
            ))}
          </div>
        ) : (
          <span className="documents-inline-status">
            Nessuna categoria disponibile.
          </span>
        )}
      </fieldset>
      <div className="documents-upload-actions">
        <button
          className="primary-button"
          type="submit"
          disabled={isUploading || !file}
        >
          {isUploading ? 'Caricamento...' : 'Carica e indicizza'}
        </button>
        <button
          className="secondary-button"
          type="button"
          disabled={isUploading}
          onClick={onCancel}
        >
          Annulla
        </button>
      </div>
    </form>
  )
}
