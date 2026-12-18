import { useEffect, useState, type FormEvent } from 'react'
import {
  createUser,
  listAllConversations,
  listConversationMessages,
  listUsers,
  transferConversation,
  updateUser,
} from '../services/adminApi'
import type { AuthUser, UserRole } from '../types/auth'
import type { ChatMessage, Conversation } from '../types/chat'
import { getErrorMessage } from '../utils/errors'

export function useAdminUsersPage() {
  const [users, setUsers] = useState<AuthUser[]>([])
  const [conversations, setConversations] = useState<Conversation[]>([])
  const [selectedUserId, setSelectedUserId] = useState('')
  const [conversationScope, setConversationScope] = useState('selected')
  const [selectedConversationId, setSelectedConversationId] = useState('')
  const [messages, setMessages] = useState<ChatMessage[]>([])
  const [email, setEmail] = useState('')
  const [displayName, setDisplayName] = useState('')
  const [password, setPassword] = useState('')
  const [isLoading, setIsLoading] = useState(true)
  const [isCreating, setIsCreating] = useState(false)
  const [isLoadingMessages, setIsLoadingMessages] = useState(false)
  const [savingUserId, setSavingUserId] = useState<string | null>(null)
  const [isTransferring, setIsTransferring] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [notice, setNotice] = useState<string | null>(null)

  useEffect(() => {
    let isCurrent = true
    Promise.all([listUsers(), listAllConversations()])
      .then(([loadedUsers, loadedConversations]) => {
        if (isCurrent) {
          setUsers(loadedUsers)
          setConversations(loadedConversations)
          setSelectedUserId(loadedUsers[0]?.id ?? '')
        }
      })
      .catch((loadError: unknown) => {
        if (isCurrent) setError(getErrorMessage(loadError))
      })
      .finally(() => {
        if (isCurrent) setIsLoading(false)
      })
    return () => {
      isCurrent = false
    }
  }, [])

  useEffect(() => {
    if (!selectedConversationId) return

    let isCurrent = true
    listConversationMessages(selectedConversationId)
      .then((result) => {
        if (isCurrent) setMessages(result)
      })
      .catch((loadError: unknown) => {
        if (isCurrent) setError(getErrorMessage(loadError))
      })
      .finally(() => {
        if (isCurrent) setIsLoadingMessages(false)
      })
    return () => {
      isCurrent = false
    }
  }, [selectedConversationId])

  const selectedUser = users.find((user) => user.id === selectedUserId)
  const filteredConversations = conversations.filter((conversation) => {
    if (conversationScope === 'all') return true
    if (conversationScope === 'unassigned') {
      return conversation.owner_user_id === null
    }
    return conversation.owner_user_id === selectedUserId
  })
  const selectedConversation = conversations.find(
    (conversation) => conversation.id === selectedConversationId,
  )

  function selectConversation(conversationId: string) {
    if (conversationId && conversationId === selectedConversationId) return
    setSelectedConversationId(conversationId)
    setMessages([])
    setIsLoadingMessages(Boolean(conversationId))
  }

  async function handleCreateUser(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setIsCreating(true)
    setError(null)
    setNotice(null)
    try {
      const newUser = await createUser(email, displayName, password)
      setUsers((current) => [...current, newUser])
      setSelectedUserId(newUser.id)
      setConversationScope('selected')
      selectConversation('')
      setEmail('')
      setDisplayName('')
      setPassword('')
      setNotice(`Account creato per ${newUser.email}.`)
    } catch (createError) {
      setError(getErrorMessage(createError))
    } finally {
      setIsCreating(false)
    }
  }

  async function handleRoleChange(userId: string, role: UserRole) {
    setSavingUserId(userId)
    setError(null)
    try {
      const updated = await updateUser(userId, { role })
      setUsers((current) =>
        current.map((user) => (user.id === updated.id ? updated : user)),
      )
    } catch (updateError) {
      setError(getErrorMessage(updateError))
    } finally {
      setSavingUserId(null)
    }
  }

  async function handleActiveChange(user: AuthUser) {
    setSavingUserId(user.id)
    setError(null)
    try {
      const updated = await updateUser(user.id, {
        is_active: !user.is_active,
      })
      setUsers((current) =>
        current.map((item) => (item.id === updated.id ? updated : item)),
      )
    } catch (updateError) {
      setError(getErrorMessage(updateError))
    } finally {
      setSavingUserId(null)
    }
  }

  async function handleTransferConversation() {
    if (!selectedConversation || !selectedUserId) return

    setIsTransferring(true)
    setError(null)
    try {
      const transferred = await transferConversation(
        selectedConversation.id,
        selectedUserId,
      )
      setConversations((current) =>
        current.map((conversation) =>
          conversation.id === transferred.id ? transferred : conversation,
        ),
      )
      setConversationScope('selected')
      setNotice(`Conversazione assegnata a ${selectedUser?.email ?? 'utente'}.`)
    } catch (transferError) {
      setError(getErrorMessage(transferError))
    } finally {
      setIsTransferring(false)
    }
  }

  return {
    users,
    conversations,
    selectedUserId,
    setSelectedUserId,
    conversationScope,
    setConversationScope,
    selectedConversationId,
    messages,
    email,
    setEmail,
    displayName,
    setDisplayName,
    password,
    setPassword,
    isLoading,
    isCreating,
    isLoadingMessages,
    savingUserId,
    isTransferring,
    error,
    notice,
    selectedUser,
    filteredConversations,
    selectedConversation,
    selectConversation,
    handleCreateUser,
    handleRoleChange,
    handleActiveChange,
    handleTransferConversation,
  }
}
