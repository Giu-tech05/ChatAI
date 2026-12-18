export type MemoryCategory = 'preference' | 'project' | 'decision' | 'fact'

export type MemorySource = 'manual' | 'ai_suggestion'

export type UserMemory = {
  id: string
  owner_user_id: string
  category: MemoryCategory
  title: string
  content: string
  source_type: MemorySource
  source_conversation_id: string | null
  source_conversation_title: string | null
  source_message_id: string | null
  valid_from: string
  expires_at: string
  created_at: string
  updated_at: string
}

export type MemoryDraftPayload = {
  category: MemoryCategory
  title: string
  content: string
  valid_from: string
  expires_at: string
}

export type MemorySuggestion = {
  category: MemoryCategory
  title: string
  content: string
  source_message_id: string
  source_excerpt: string
}
