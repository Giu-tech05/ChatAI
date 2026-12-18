import type {
  ChatMessage,
  ChatAttachment,
  ChatSourceFilters,
  Conversation,
  SendMessageResult,
} from '../types/chat'
import { authenticatedApiRequest, apiRequest } from './apiClient'

export function listConversations(): Promise<Conversation[]> {
  return apiRequest<Conversation[]>('/conversations')
}

export function createConversation(title: string): Promise<Conversation> {
  return apiRequest<Conversation>('/conversations', {
    method: 'POST',
    body: JSON.stringify({ title }),
  })
}

export function listMessages(
  conversationId: string,
): Promise<ChatMessage[]> {
  return apiRequest<ChatMessage[]>(
    `/conversations/${encodeURIComponent(conversationId)}/messages`,
  )
}

export function listChatAttachments(
  conversationId: string,
): Promise<ChatAttachment[]> {
  return authenticatedApiRequest<ChatAttachment[]>(
    `/conversations/${encodeURIComponent(conversationId)}/attachments`,
  )
}

export function uploadChatAttachment(
  conversationId: string,
  file: File,
): Promise<ChatAttachment> {
  const formData = new FormData()
  formData.append('file', file)
  return authenticatedApiRequest<ChatAttachment>(
    `/conversations/${encodeURIComponent(conversationId)}/attachments`,
    {
      method: 'POST',
      body: formData,
    },
  )
}

export function deleteChatAttachment(
  conversationId: string,
  documentId: string,
): Promise<void> {
  return authenticatedApiRequest<void>(
    `/conversations/${encodeURIComponent(conversationId)}/attachments/${encodeURIComponent(documentId)}`,
    { method: 'DELETE' },
  )
}

export function sendMessage(
  conversationId: string,
  content: string,
  sourceFilters: ChatSourceFilters,
): Promise<SendMessageResult> {
  const body: {
    content: string
    document_ids?: string[]
    category_ids?: string[]
  } = { content }
  if (sourceFilters.documentIds.length) {
    body.document_ids = sourceFilters.documentIds
  }
  if (sourceFilters.categoryIds.length) {
    body.category_ids = sourceFilters.categoryIds
  }

  return apiRequest<SendMessageResult>(
    `/conversations/${encodeURIComponent(conversationId)}/messages`,
    {
      method: 'POST',
      body: JSON.stringify(body),
    },
  )
}
