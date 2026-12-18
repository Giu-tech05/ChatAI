import { useEffect, useState } from 'react'
import {
  listDocumentCategories,
  listDocuments,
} from '../services/documentsApi'
import type {
  DocumentCategory,
  DocumentFilters,
  DocumentListResponse,
  KnowledgeDocument,
} from '../types/document'
import type { ChatSourceFilters } from '../types/chat'

const MAX_SOURCE_SELECTION = 50
const MAX_DOCUMENT_OPTIONS = 200

const readyDocumentsFilter: DocumentFilters = {
  search: '',
  categoryId: '',
  mimeType: '',
  processingStatus: 'ready',
}

function getErrorMessage(error: unknown): string {
  return error instanceof Error ? error.message : 'Operazione non riuscita.'
}

type SourceFilterPanelProps = {
  filters: ChatSourceFilters
  onChange: (filters: ChatSourceFilters) => void
}

export function SourceFilterPanel({
  filters,
  onChange,
}: SourceFilterPanelProps) {
  const [categories, setCategories] = useState<DocumentCategory[]>([])
  const [documents, setDocuments] = useState<DocumentListResponse>({
    items: [],
    total: 0,
    offset: 0,
    limit: MAX_DOCUMENT_OPTIONS,
  })
  const [documentSearch, setDocumentSearch] = useState('')
  const [isLoading, setIsLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    let isCurrent = true
    Promise.all([
      listDocumentCategories(),
      listDocuments(readyDocumentsFilter, 0, MAX_DOCUMENT_OPTIONS),
    ])
      .then(([categoryResult, documentResult]) => {
        if (!isCurrent) return
        setCategories(categoryResult)
        setDocuments(documentResult)
      })
      .catch((requestError: unknown) => {
        if (isCurrent) setError(getErrorMessage(requestError))
      })
      .finally(() => {
        if (isCurrent) setIsLoading(false)
      })
    return () => {
      isCurrent = false
    }
  }, [])

  function toggleCategory(categoryId: string) {
    const categoryIds = filters.categoryIds.includes(categoryId)
      ? filters.categoryIds.filter((id) => id !== categoryId)
      : [...filters.categoryIds, categoryId]
    onChange({ ...filters, categoryIds })
  }

  function toggleDocument(documentId: string) {
    const documentIds = filters.documentIds.includes(documentId)
      ? filters.documentIds.filter((id) => id !== documentId)
      : [...filters.documentIds, documentId]
    onChange({ ...filters, documentIds })
  }

  function clearFilters() {
    onChange({ documentIds: [], categoryIds: [] })
  }

  const matchingDocuments = documents.items.filter((document) => {
    const query = documentSearch.trim().toLocaleLowerCase()
    if (!query) return true
    return `${document.title} ${document.original_name ?? ''}`
      .toLocaleLowerCase()
      .includes(query)
  })
  const selectedCount =
    filters.documentIds.length + filters.categoryIds.length

  return (
    <section className="source-filter-panel">
      <details>
        <summary>
          <strong>Fonti per la risposta</strong>
          <span>
            {selectedCount
              ? `${filters.documentIds.length} documenti, ${filters.categoryIds.length} categorie selezionati`
              : 'Tutti i documenti disponibili'}
          </span>
        </summary>
        <div className="source-filter-content">
          <p>
            Senza filtri la chat cerca in tutto l’archivio condiviso; se
            selezioni categorie e documenti, entrambi i filtri si applicano.
            Gli allegati sopra sono privati di questa chat e vengono considerati
            anche quando selezioni filtri.
          </p>
          {error && (
            <p className="admin-feedback error" role="alert">
              Impossibile caricare le fonti: {error}
            </p>
          )}
          {isLoading ? (
            <p className="documents-inline-status" role="status">
              Caricamento fonti...
            </p>
          ) : !error ? (
            <>
              <fieldset className="source-filter-group">
                <legend>Categorie</legend>
                {categories.length ? (
                  <div className="source-filter-options">
                    {categories.map((category) => (
                      <label key={category.id}>
                        <input
                          type="checkbox"
                          checked={filters.categoryIds.includes(category.id)}
                          disabled={
                            !filters.categoryIds.includes(category.id) &&
                            filters.categoryIds.length >= MAX_SOURCE_SELECTION
                          }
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
              <fieldset className="source-filter-group">
                <legend>Documenti pronti</legend>
                <input
                  type="search"
                  aria-label="Cerca tra i documenti disponibili"
                  placeholder="Filtra i documenti caricati"
                  value={documentSearch}
                  onChange={(event) => setDocumentSearch(event.target.value)}
                />
                {matchingDocuments.length ? (
                  <div className="source-document-options">
                    {matchingDocuments.map((document) => (
                      <DocumentOption
                        key={document.id}
                        document={document}
                        isSelected={filters.documentIds.includes(document.id)}
                        isSelectionLimitReached={
                          filters.documentIds.length >= MAX_SOURCE_SELECTION
                        }
                        onToggle={toggleDocument}
                      />
                    ))}
                  </div>
                ) : (
                  <span className="documents-inline-status">
                    Nessun documento pronto corrisponde alla ricerca.
                  </span>
                )}
                {documents.total > documents.items.length && (
                  <span className="documents-inline-status">
                    Mostrati i {documents.items.length} documenti più recenti
                    su {documents.total}.
                  </span>
                )}
              </fieldset>
              {(filters.documentIds.length >= MAX_SOURCE_SELECTION ||
                filters.categoryIds.length >= MAX_SOURCE_SELECTION) && (
                <span className="documents-inline-status">
                  Puoi selezionare al massimo {MAX_SOURCE_SELECTION} fonti per
                  tipo.
                </span>
              )}
            </>
          ) : null}
          {selectedCount > 0 && (
            <button
              className="secondary-button"
              type="button"
              onClick={clearFilters}
            >
              Rimuovi filtri fonti
            </button>
          )}
        </div>
      </details>
    </section>
  )
}

type DocumentOptionProps = {
  document: KnowledgeDocument
  isSelected: boolean
  isSelectionLimitReached: boolean
  onToggle: (documentId: string) => void
}

function DocumentOption({
  document,
  isSelected,
  isSelectionLimitReached,
  onToggle,
}: DocumentOptionProps) {
  return (
    <label>
      <input
        type="checkbox"
        checked={isSelected}
        disabled={!isSelected && isSelectionLimitReached}
        onChange={() => onToggle(document.id)}
      />
      <span>
        <strong>{document.title}</strong>
        <small>{document.original_name ?? 'File originale non disponibile'}</small>
      </span>
    </label>
  )
}
