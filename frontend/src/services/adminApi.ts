import type { AuthUser, UserRole } from '../types/auth'
import type { ChatMessage, Conversation } from '../types/chat'
import { authenticatedApiRequest as request } from './apiClient'

export async function listUsers(): Promise<AuthUser[]> {
  const users: AuthUser[] = []
  let offset = 0
  let page: AuthUser[]
  do {
    page = await request<AuthUser[]>(`/admin/users?offset=${offset}&limit=200`)
    users.push(...page)
    offset += page.length
  } while (page.length === 200)
  return users
}

export function createUser(
  email: string,
  displayName: string,
  password: string,
): Promise<AuthUser> {
  return request<AuthUser>('/admin/users', {
    method: 'POST',
    body: JSON.stringify({
      email,
      display_name: displayName,
      password,
    }),
  })
}

export function updateUser(
  userId: string,
  changes: { role?: UserRole; is_active?: boolean },
): Promise<AuthUser> {
  return request<AuthUser>(`/admin/users/${encodeURIComponent(userId)}`, {
    method: 'PATCH',
    body: JSON.stringify(changes),
  })
}

export function listAllConversations(): Promise<Conversation[]> {
  return request<Conversation[]>('/conversations?include_archived=true')
}

export function listConversationMessages(
  conversationId: string,
): Promise<ChatMessage[]> {
  return request<ChatMessage[]>(
    `/conversations/${encodeURIComponent(conversationId)}/messages`,
  )
}

export function transferConversation(
  conversationId: string,
  ownerUserId: string,
): Promise<Conversation> {
  return request<Conversation>(
    `/admin/conversations/${encodeURIComponent(conversationId)}/owner`,
    {
      method: 'PATCH',
      body: JSON.stringify({ owner_user_id: ownerUserId }),
    },
  )
}
