import type {
  DocumentFilters,
  ProcessingStatus,
} from '../types/document'

export const DOCUMENT_PAGE_SIZE = 20

export const PROCESSING_STATUS_LABELS: Record<ProcessingStatus, string> = {
  uploaded: 'Caricato',
  processing: 'In elaborazione',
  ready: 'Disponibile',
  error: 'Errore',
}

export const INITIAL_DOCUMENT_FILTERS: DocumentFilters = {
  search: '',
  categoryId: '',
  mimeType: '',
  processingStatus: '',
}

export function processingStatusLabel(status: ProcessingStatus): string {
  return PROCESSING_STATUS_LABELS[status]
}

export function mimeTypeLabel(mimeType: string | null): string {
  const labels: Record<string, string> = {
    'application/pdf': 'PDF',
    'application/vnd.openxmlformats-officedocument.wordprocessingml.document':
      'DOCX',
    'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet':
      'XLSX',
    'text/plain': 'TXT',
  }
  return mimeType ? (labels[mimeType] ?? mimeType) : '—'
}

export function isProcessingStatus(value: string): value is ProcessingStatus {
  return value in PROCESSING_STATUS_LABELS
}
