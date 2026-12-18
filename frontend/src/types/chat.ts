export type Conversation = {
  id: string
  owner_user_id: string | null
  title: string
  created_at: string
  updated_at: string
  archived_at: string | null
}

export type ChatMessage = {
  id: string
  conversation_id: string
  role: 'user' | 'assistant'
  content: string
  citations: SourceCitation[]
  created_at: string
}

export type ChatAttachment = {
  id: string
  original_name: string | null
  mime_type: string | null
  size_bytes: number | null
  processing_status: 'uploaded' | 'processing' | 'ready' | 'error'
  error_detail: string | null
  created_at: string
}

export type SourceCitation = {
  source_id: string
  title: string
  excerpt: string
  url: string | null
  location: string | null
}

export type ChatSourceFilters = {
  documentIds: string[]
  categoryIds: string[]
}

export type SendMessageResult = {
  user_message: ChatMessage
  assistant_message: ChatMessage
}
