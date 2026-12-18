export type ProcessingStatus =
  | 'uploaded'
  | 'processing'
  | 'ready'
  | 'error'

export type DocumentCategory = {
  id: string
  name: string
  description: string | null
  created_at: string
  updated_at: string
}

export type DocumentCategoryCreatePayload = {
  name: string
  description: string | null
}

export type DocumentCategoryUpdatePayload = DocumentCategoryCreatePayload

export type KnowledgeDocument = {
  id: string
  original_name: string | null
  mime_type: string | null
  size_bytes: number | null
  content_hash: string | null
  title: string
  description: string | null
  document_author: string | null
  document_date: string | null
  tags: string[]
  status: 'active' | 'revoked'
  processing_status: ProcessingStatus
  error_detail: string | null
  created_by_user_id: string
  created_at: string
  updated_at: string
  categories: DocumentCategory[]
}

export type DocumentUpdatePayload = {
  title: string
  description: string | null
  document_author: string | null
  document_date: string | null
  tags: string[]
  category_ids: string[]
}

export type DocumentListResponse = {
  items: KnowledgeDocument[]
  total: number
  offset: number
  limit: number
}

export type DocumentFilters = {
  search: string
  categoryId: string
  mimeType: string
  processingStatus: ProcessingStatus | ''
}
