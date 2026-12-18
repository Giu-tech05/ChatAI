import { DocumentDetailPanel } from './DocumentDetailPanel'
import type {
  DocumentCategory,
  DocumentUpdatePayload,
  KnowledgeDocument,
} from '../../types/document'

type DocumentAction =
  | 'saving'
  | 'replacing'
  | 'deleting'
  | 'downloading'
  | null

type DocumentDetailsProps = {
  document: KnowledgeDocument | null
  categories: DocumentCategory[]
  canManageDocuments: boolean
  actionInProgress: DocumentAction
  hasPendingIndexing: boolean
  isLoading: boolean
  error: string | null
  onDownload: (document: KnowledgeDocument) => void
  onUpdate: (
    document: KnowledgeDocument,
    data: DocumentUpdatePayload,
  ) => Promise<boolean>
  onReplace: (document: KnowledgeDocument, file: File) => Promise<boolean>
  onDelete: (document: KnowledgeDocument) => void
}

export function DocumentDetails({
  document,
  categories,
  canManageDocuments,
  actionInProgress,
  hasPendingIndexing,
  isLoading,
  error,
  onDownload,
  onUpdate,
  onReplace,
  onDelete,
}: DocumentDetailsProps) {
  return (
    <aside
      className="admin-card document-detail-card"
      aria-labelledby="document-detail-title"
    >
      <h2 id="document-detail-title">Dettaglio documento</h2>
      {isLoading ? (
        <p className="admin-empty" role="status">
          Caricamento dettaglio...
        </p>
      ) : error ? (
        <p className="admin-feedback error" role="alert">
          {error}
        </p>
      ) : document ? (
        <DocumentDetailPanel
          key={document.id}
          document={document}
          categories={categories}
          canManageDocuments={canManageDocuments}
          actionInProgress={actionInProgress}
          hasPendingIndexing={hasPendingIndexing}
          onDownload={() => onDownload(document)}
          onUpdate={(data) => onUpdate(document, data)}
          onReplace={(file) => onReplace(document, file)}
          onDelete={() => onDelete(document)}
        />
      ) : (
        <p className="admin-empty">
          Seleziona un documento dall’archivio per consultarne i metadati.
        </p>
      )}
    </aside>
  )
}
