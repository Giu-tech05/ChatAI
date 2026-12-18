import type {
  DocumentListResponse,
  KnowledgeDocument,
} from '../../types/document'
import {
  DOCUMENT_PAGE_SIZE,
  mimeTypeLabel,
  processingStatusLabel,
} from '../../utils/documents'

type DocumentListProps = {
  page: DocumentListResponse
  isLoading: boolean
  isLoadingCategories: boolean
  error: string | null
  selectedDocumentId: string | null
  onSelect: (documentId: string) => void
  onPageChange: (offset: number) => void
}

export function DocumentList({
  page,
  isLoading,
  isLoadingCategories,
  error,
  selectedDocumentId,
  onSelect,
  onPageChange,
}: DocumentListProps) {
  const firstItem = page.total === 0 ? 0 : page.offset + 1
  const lastItem = Math.min(page.offset + page.limit, page.total)

  return (
    <section className="admin-card documents-list-card">
      <div className="admin-section-heading">
        <h2>Archivio</h2>
        {isLoadingCategories && (
          <span className="documents-inline-status">
            Caricamento categorie...
          </span>
        )}
      </div>
      {isLoading ? (
        <p className="admin-empty" role="status">
          Caricamento documenti...
        </p>
      ) : error ? null : page.items.length === 0 ? (
        <p className="admin-empty">
          Nessun documento corrisponde ai filtri selezionati.
        </p>
      ) : (
        <div className="documents-table-wrap">
          <table className="documents-table" aria-label="Elenco documenti">
            <thead>
              <tr>
                <th scope="col">Documento</th>
                <th scope="col" className="documents-type-column">
                  Tipo
                </th>
                <th scope="col" className="documents-category-column">
                  Categoria
                </th>
                <th scope="col">Stato</th>
              </tr>
            </thead>
            <tbody>
              {page.items.map((document: KnowledgeDocument) => (
                <tr
                  className={
                    document.id === selectedDocumentId ? 'selected' : ''
                  }
                  key={document.id}
                >
                  <td>
                    <button
                      className="document-select"
                      type="button"
                      aria-current={
                        document.id === selectedDocumentId ? 'true' : undefined
                      }
                      onClick={() => onSelect(document.id)}
                    >
                      <strong>{document.title}</strong>
                      <span>
                        {document.original_name ?? 'Nome file non disponibile'}
                      </span>
                    </button>
                  </td>
                  <td className="documents-type-column">
                    {mimeTypeLabel(document.mime_type)}
                  </td>
                  <td className="documents-category-column">
                    {document.categories.length
                      ? document.categories
                          .map((category) => category.name)
                          .join(', ')
                      : '—'}
                  </td>
                  <td>
                    <span
                      className={`document-status ${document.processing_status}`}
                    >
                      {processingStatusLabel(document.processing_status)}
                    </span>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      <nav className="documents-pagination" aria-label="Paginazione documenti">
        <span aria-live="polite">
          {firstItem}–{lastItem} di {page.total}
        </span>
        <div>
          <button
            className="secondary-button"
            type="button"
            disabled={isLoading || page.offset === 0}
            onClick={() =>
              onPageChange(Math.max(0, page.offset - DOCUMENT_PAGE_SIZE))
            }
          >
            Precedente
          </button>
          <button
            className="secondary-button"
            type="button"
            disabled={isLoading || page.offset + page.limit >= page.total}
            onClick={() => onPageChange(page.offset + DOCUMENT_PAGE_SIZE)}
          >
            Successiva
          </button>
        </div>
      </nav>
    </section>
  )
}
