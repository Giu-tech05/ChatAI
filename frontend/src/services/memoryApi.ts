import type {
  MemoryDraftPayload,
  MemorySuggestion,
  UserMemory,
} from '../types/memory'
import { authenticatedApiRequest } from './apiClient'

export function listUserMemories(): Promise<UserMemory[]> {
  return authenticatedApiRequest<UserMemory[]>('/memories')
}

export function createUserMemory(
  payload: MemoryDraftPayload,
): Promise<UserMemory> {
  return authenticatedApiRequest<UserMemory>('/memories', {
    method: 'POST',
    body: JSON.stringify(payload),
  })
}

export function acceptMemorySuggestion(
  conversationId: string,
  suggestion: MemorySuggestion,
  payload: MemoryDraftPayload,
): Promise<UserMemory> {
  return authenticatedApiRequest<UserMemory>('/memories/from-suggestion', {
    method: 'POST',
    body: JSON.stringify({
      ...payload,
      conversation_id: conversationId,
      source_message_id: suggestion.source_message_id,
    }),
  })
}

export function updateUserMemory(
  memoryId: string,
  payload: MemoryDraftPayload,
): Promise<UserMemory> {
  return authenticatedApiRequest<UserMemory>(
    `/memories/${encodeURIComponent(memoryId)}`,
    {
      method: 'PATCH',
      body: JSON.stringify(payload),
    },
  )
}

export function deleteUserMemory(memoryId: string): Promise<void> {
  return authenticatedApiRequest<void>(
    `/memories/${encodeURIComponent(memoryId)}`,
    { method: 'DELETE' },
  )
}

export function suggestConversationMemories(
  conversationId: string,
): Promise<MemorySuggestion[]> {
  return authenticatedApiRequest<MemorySuggestion[]>(
    `/conversations/${encodeURIComponent(conversationId)}/memory-suggestions`,
    { method: 'POST' },
  )
}
