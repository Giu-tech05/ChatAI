import { useRef, useState, type FormEvent } from 'react'
import type {
  DocumentCategory,
  DocumentUpdatePayload,
  KnowledgeDocument,
} from '../../types/document'
import { DocumentMetadataForm } from './DocumentMetadataForm'
import { mimeTypeLabel } from '../../utils/documents'

type DocumentAction =
  | 'saving'
  | 'replacing'
  | 'deleting'
  | 'downloading'
  | null

type DocumentDetailPanelProps = {
  document: KnowledgeDocument
  categories: DocumentCategory[]
  canManageDocuments: boolean
  actionInProgress: DocumentAction
  hasPendingIndexing: boolean
  onDownload: () => void
  onUpdate: (data: DocumentUpdatePayload) => Promise<boolean>
  onReplace: (file: File) => Promise<boolean>
  onDelete: () => void
}

function formatBytes(size: number | null): string {
  if (size === null) return '—'
  if (size < 1024) return `${size} B`
  if (size < 1024 * 1024) return `${(size / 1024).toFixed(1)} KB`
  return `${(size / (1024 * 1024)).toFixed(1)} MB`
}

function formatDate(value: string | null): string {
  if (!value) return '—'
  const date = new Date(value)
  return Number.isNaN(date.getTime()) ? value : date.toLocaleDateString('it-IT')
}

export function DocumentDetailPanel({
  document,
  categories,
  canManageDocuments,
  actionInProgress,
  hasPendingIndexing,
  onDownload,
  onUpdate,
  onReplace,
  onDelete,
}: DocumentDetailPanelProps) {
  const [isEditing, setIsEditing] = useState(false)
  const [replacementFile, setReplacementFile] = useState<File | null>(null)
  const replacementInput = useRef<HTMLInputElement>(null)
  const isBusy = actionInProgress !== null
  const isActive = document.status === 'active'
  const isProcessing =
    document.processing_status === 'uploaded' ||
    document.processing_status === 'processing'
  const canManage = canManageDocuments && isActive

  async function submitReplacement(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (!replacementFile) return
    const confirmed = window.confirm(
      `Sostituire il file originale di "${document.title}"? Il nuovo file verrà reindicizzato.`,
    )
    if (!confirmed) return
    if (await onReplace(replacementFile)) {
      setReplacementFile(null)
      if (replacementInput.current) replacementInput.current.value = ''
    }
  }

  function confirmDelete() {
    const confirmed = window.confirm(
      `Eliminare definitivamente "${document.title}" e il relativo file? Questa operazione non può essere annullata.`,
    )
    if (confirmed) onDelete()
  }

  return (
    <div className="document-detail">
      <div className="document-detail-heading">
        <h3>{document.title}</h3>
        <span className={`document-status ${document.processing_status}`}>
          {document.processing_status === 'uploaded'
            ? 'Caricato'
            : document.processing_status === 'processing'
              ? 'In elaborazione'
              : document.processing_status === 'ready'
                ? 'Disponibile'
                : 'Errore'}
        </span>
      </div>

      <div className="document-management-actions">
        <button
          className="secondary-button"
          type="button"
          disabled={isBusy}
          onClick={onDownload}
        >
          {actionInProgress === 'downloading'
            ? 'Preparazione download...'
            : 'Scarica originale'}
        </button>
        {canManage && (
          <>
            <button
              className="secondary-button"
              type="button"
              disabled={isBusy}
              onClick={() => setIsEditing((current) => !current)}
            >
              {isEditing ? 'Annulla modifica' : 'Modifica metadati'}
            </button>
            <button
              className="secondary-button"
              type="submit"
              form="document-replacement-form"
              disabled={
                isBusy || isProcessing || hasPendingIndexing || !replacementFile
              }
            >
              {actionInProgress === 'replacing'
                ? 'Sostituzione...'
                : 'Sostituisci file'}
            </button>
          </>
        )}
        {canManageDocuments && (
          <button
            className="secondary-button danger-button"
            type="button"
            disabled={isBusy || isProcessing}
            onClick={confirmDelete}
          >
            {actionInProgress === 'deleting'
              ? 'Eliminazione...'
              : 'Elimina documento'}
          </button>
        )}
      </div>

      {isProcessing && canManage && (
        <p className="documents-inline-status" role="status">
          Sostituzione del file ed eliminazione saranno disponibili al termine
          dell’indicizzazione.
        </p>
      )}
      {hasPendingIndexing && !isProcessing && canManage && (
        <p className="documents-inline-status" role="status">
          Attendi la conclusione dell’altra indicizzazione prima di sostituire
          un file.
        </p>
      )}
      {canManage && (
        <form
          id="document-replacement-form"
          className="document-replacement-form"
          onSubmit={(event) => void submitReplacement(event)}
        >
          <label>
            Nuovo file
            <input
              type="file"
              accept=".pdf,.docx,.xlsx,.txt"
              ref={replacementInput}
              required
              disabled={isBusy || isProcessing || hasPendingIndexing}
              onChange={(event) =>
                setReplacementFile(event.target.files?.[0] ?? null)
              }
            />
          </label>
          {replacementFile && (
            <span className="documents-inline-status">
              Selezionato: {replacementFile.name}
            </span>
          )}
        </form>
      )}

      {isEditing && canManage && (
        <DocumentMetadataForm
          document={document}
          categories={categories}
          isBusy={isBusy}
          isSaving={actionInProgress === 'saving'}
          onCancel={() => setIsEditing(false)}
          onSubmit={async (data) => {
            const updated = await onUpdate(data)
            if (updated) setIsEditing(false)
            return updated
          }}
        />
      )}

      {document.error_detail && (
        <p className="admin-feedback error" role="alert">
          {document.error_detail}
        </p>
      )}
      <dl>
        <div>
          <dt>Nome file</dt>
          <dd>{document.original_name ?? '—'}</dd>
        </div>
        <div>
          <dt>Tipo e dimensione</dt>
          <dd>
            {mimeTypeLabel(document.mime_type)} ·{' '}
            {formatBytes(document.size_bytes)}
          </dd>
        </div>
        <div>
          <dt>Autore del documento</dt>
          <dd>{document.document_author ?? '—'}</dd>
        </div>
        <div>
          <dt>Data del documento</dt>
          <dd>{formatDate(document.document_date)}</dd>
        </div>
        <div>
          <dt>Descrizione</dt>
          <dd>{document.description ?? '—'}</dd>
        </div>
        <div>
          <dt>Categorie</dt>
          <dd>
            {document.categories.length
              ? document.categories.map((category) => category.name).join(', ')
              : '—'}
          </dd>
        </div>
        <div>
          <dt>Tag</dt>
          <dd>{document.tags.length ? document.tags.join(', ') : '—'}</dd>
        </div>
        <div>
          <dt>Caricato</dt>
          <dd>{formatDate(document.created_at)}</dd>
        </div>
        <div>
          <dt>Identificativo caricatore</dt>
          <dd className="document-hash">{document.created_by_user_id}</dd>
        </div>
        <div>
          <dt>Ultimo aggiornamento</dt>
          <dd>{formatDate(document.updated_at)}</dd>
        </div>
        <div>
          <dt>Hash del contenuto</dt>
          <dd className="document-hash">{document.content_hash ?? '—'}</dd>
        </div>
        <div>
          <dt>Stato archivio</dt>
          <dd>{document.status === 'active' ? 'Attivo' : 'Revocato'}</dd>
        </div>
      </dl>
    </div>
  )
}
