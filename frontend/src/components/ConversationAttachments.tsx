import { type ChangeEvent } from 'react'
import type { ChatAttachment } from '../types/chat'

type ConversationAttachmentsProps = {
  attachments: ChatAttachment[]
  error: string | null
  isLoading: boolean
  isUploading: boolean
  onDelete: (documentId: string) => Promise<boolean>
  onUpload: (files: File[]) => Promise<boolean>
}

const ACCEPTED_FILES = '.pdf,.docx,.xlsx,.txt'

function processingLabel(status: ChatAttachment['processing_status']): string {
  switch (status) {
    case 'uploaded':
      return 'Caricato'
    case 'processing':
      return 'In elaborazione'
    case 'ready':
      return 'Disponibile'
    case 'error':
      return 'Errore'
  }
}

export function ConversationAttachments({
  attachments,
  error,
  isLoading,
  isUploading,
  onDelete,
  onUpload,
}: ConversationAttachmentsProps) {
  async function handleFilesSelected(event: ChangeEvent<HTMLInputElement>) {
    const input = event.currentTarget
    const files = Array.from(input.files ?? [])
    input.value = ''
    if (files.length) await onUpload(files)
  }

  return (
    <section
      className="conversation-attachments"
      aria-labelledby="conversation-attachments-title"
    >
      <div className="conversation-attachments-heading">
        <div>
          <h2 id="conversation-attachments-title">Allegati di questa chat</h2>
          <p>
            I file sono privati di questa conversazione e vengono indicizzati
            per le risposte con fonti. Formati accettati: PDF, DOCX, XLSX e TXT.
            Limite predefinito: 1 MiB e 8.000 caratteri estratti per file.
            Per riassumere un allegato, il modello locale riceve tutto il testo;
            analizza un documento alla volta se i file sono più di uno.
          </p>
        </div>
        <label
          className={`secondary-button attachment-upload-button${isUploading || isLoading ? ' disabled' : ''}`}
        >
          {isUploading ? 'Caricamento...' : 'Allega file'}
          <input
            aria-label="Allega file alla conversazione"
            type="file"
            accept={ACCEPTED_FILES}
            multiple
            disabled={isUploading || isLoading}
            onChange={(event) => void handleFilesSelected(event)}
          />
        </label>
      </div>

      {error && (
        <p className="admin-feedback error" role="alert">
          {error}
        </p>
      )}
      {isLoading ? (
        <p className="documents-inline-status" role="status">
          Caricamento allegati...
        </p>
      ) : attachments.length === 0 ? (
        <p className="conversation-attachments-empty">
          Nessun allegato: puoi aggiungere un documento qui e chiedere alla
          chat di cercare le informazioni al suo interno.
        </p>
      ) : (
        <ul className="conversation-attachment-list">
          {attachments.map((attachment) => (
            <li key={attachment.id}>
              <div>
                <strong>
                  {attachment.original_name ?? 'File senza nome'}
                </strong>
                <span
                  className={`document-status ${attachment.processing_status}`}
                >
                  {processingLabel(attachment.processing_status)}
                </span>
                {attachment.error_detail && (
                  <small>{attachment.error_detail}</small>
                )}
              </div>
              <button
                className="secondary-button danger-button"
                type="button"
                disabled={isUploading}
                aria-label={`Rimuovi ${attachment.original_name ?? 'allegato'}`}
                onClick={() => void onDelete(attachment.id)}
              >
                Rimuovi
              </button>
            </li>
          ))}
        </ul>
      )}
    </section>
  )
}
