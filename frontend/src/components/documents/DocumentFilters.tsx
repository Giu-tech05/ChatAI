import type { FormEvent } from 'react'
import type {
  DocumentCategory,
  DocumentFilters as DocumentFilterValues,
} from '../../types/document'
import {
  isProcessingStatus,
  PROCESSING_STATUS_LABELS,
} from '../../utils/documents'

type DocumentFiltersProps = {
  categories: DocumentCategory[]
  filters: DocumentFilterValues
  onChange: (filters: DocumentFilterValues) => void
  onApply: (event: FormEvent<HTMLFormElement>) => void
  onReset: () => void
}

export function DocumentFilters({
  categories,
  filters,
  onChange,
  onApply,
  onReset,
}: DocumentFiltersProps) {
  return (
    <form className="documents-filters admin-card" onSubmit={onApply}>
      <label>
        Cerca
        <input
          type="search"
          maxLength={200}
          placeholder="Titolo, nome file, autore o tag"
          value={filters.search}
          onChange={(event) =>
            onChange({ ...filters, search: event.target.value })
          }
        />
      </label>
      <label>
        Categoria
        <select
          value={filters.categoryId}
          onChange={(event) =>
            onChange({ ...filters, categoryId: event.target.value })
          }
        >
          <option value="">Tutte le categorie</option>
          {categories.map((category) => (
            <option key={category.id} value={category.id}>
              {category.name}
            </option>
          ))}
        </select>
      </label>
      <label>
        Tipo file
        <select
          value={filters.mimeType}
          onChange={(event) =>
            onChange({ ...filters, mimeType: event.target.value })
          }
        >
          <option value="">Tutti i tipi</option>
          <option value="application/pdf">PDF</option>
          <option value="application/vnd.openxmlformats-officedocument.wordprocessingml.document">
            DOCX
          </option>
          <option value="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet">
            XLSX
          </option>
          <option value="text/plain">TXT</option>
        </select>
      </label>
      <label>
        Stato
        <select
          value={filters.processingStatus}
          onChange={(event) => {
            const value = event.target.value
            onChange({
              ...filters,
              processingStatus: isProcessingStatus(value) ? value : '',
            })
          }}
        >
          <option value="">Tutti gli stati</option>
          {Object.entries(PROCESSING_STATUS_LABELS).map(([value, label]) => (
            <option key={value} value={value}>
              {label}
            </option>
          ))}
        </select>
      </label>
      <div className="documents-filter-actions">
        <button className="primary-button" type="submit">
          Cerca
        </button>
        <button className="secondary-button" type="button" onClick={onReset}>
          Azzera
        </button>
      </div>
    </form>
  )
}
