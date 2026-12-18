import { authenticatedApiBlob, authenticatedApiRequest } from './apiClient'
import type {
  DocumentCategory,
  DocumentCategoryCreatePayload,
  DocumentCategoryUpdatePayload,
  DocumentFilters,
  DocumentListResponse,
  DocumentUpdatePayload,
  KnowledgeDocument,
} from '../types/document'

export function listDocuments(
  filters: DocumentFilters,
  offset: number,
  limit: number,
): Promise<DocumentListResponse> {
  const query = new URLSearchParams({
    offset: String(offset),
    limit: String(limit),
  })
  if (filters.search) query.set('search', filters.search)
  if (filters.categoryId) query.set('category_id', filters.categoryId)
  if (filters.mimeType) query.set('mime_type', filters.mimeType)
  if (filters.processingStatus) {
    query.set('processing_status', filters.processingStatus)
  }
  return authenticatedApiRequest<DocumentListResponse>(
    `/documents?${query.toString()}`,
  )
}

export function listDocumentCategories(): Promise<DocumentCategory[]> {
  return authenticatedApiRequest<DocumentCategory[]>('/categories')
}

export function createDocumentCategory(
  data: DocumentCategoryCreatePayload,
): Promise<DocumentCategory> {
  return authenticatedApiRequest<DocumentCategory>('/categories', {
    method: 'POST',
    body: JSON.stringify(data),
  })
}

export function updateDocumentCategory(
  categoryId: string,
  data: DocumentCategoryUpdatePayload,
): Promise<DocumentCategory> {
  return authenticatedApiRequest<DocumentCategory>(
    `/categories/${encodeURIComponent(categoryId)}`,
    {
      method: 'PATCH',
      body: JSON.stringify(data),
    },
  )
}

export function deleteDocumentCategory(categoryId: string): Promise<void> {
  return authenticatedApiRequest<void>(
    `/categories/${encodeURIComponent(categoryId)}`,
    { method: 'DELETE' },
  )
}

export function getDocument(documentId: string): Promise<KnowledgeDocument> {
  return authenticatedApiRequest<KnowledgeDocument>(
    `/documents/${encodeURIComponent(documentId)}`,
  )
}

export function uploadDocument(formData: FormData): Promise<KnowledgeDocument> {
  return authenticatedApiRequest<KnowledgeDocument>('/documents', {
    method: 'POST',
    body: formData,
  })
}

export function updateDocument(
  documentId: string,
  data: DocumentUpdatePayload,
): Promise<KnowledgeDocument> {
  return authenticatedApiRequest<KnowledgeDocument>(
    `/documents/${encodeURIComponent(documentId)}`,
    {
      method: 'PATCH',
      body: JSON.stringify(data),
    },
  )
}

export function downloadDocument(documentId: string): Promise<Blob> {
  return authenticatedApiBlob(
    `/documents/${encodeURIComponent(documentId)}/content`,
  )
}

export function replaceDocumentFile(
  documentId: string,
  file: File,
): Promise<KnowledgeDocument> {
  const formData = new FormData()
  formData.append('file', file)
  return authenticatedApiRequest<KnowledgeDocument>(
    `/documents/${encodeURIComponent(documentId)}/file`,
    {
      method: 'PUT',
      body: formData,
    },
  )
}

export function deleteDocument(documentId: string): Promise<void> {
  return authenticatedApiRequest<void>(
    `/documents/${encodeURIComponent(documentId)}`,
    { method: 'DELETE' },
  )
}
