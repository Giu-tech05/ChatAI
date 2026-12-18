import { useEffect, useState } from 'react'
import {
  createConversation as createConversationRequest,
  deleteChatAttachment as deleteChatAttachmentRequest,
  listChatAttachments,
  listConversations,
  listMessages,
  sendMessage as sendMessageRequest,
  uploadChatAttachment,
} from '../services/chatApi'
import type {
  ChatAttachment,
  ChatMessage,
  ChatSourceFilters,
  Conversation,
} from '../types/chat'

type MessageState = {
  conversationId: string | null
  messages: ChatMessage[]
}

type AttachmentState = {
  conversationId: string | null
  attachments: ChatAttachment[]
  error: string | null
}

function getErrorMessage(error: unknown, fallback: string): string {
  return error instanceof Error ? error.message : fallback
}

export function useChat() {
  const [conversations, setConversations] = useState<Conversation[]>([])
  const [activeConversationId, setActiveConversationId] = useState<string | null>(
    null,
  )
  const [messageState, setMessageState] = useState<MessageState>({
    conversationId: null,
    messages: [],
  })
  const [error, setError] = useState<string | null>(null)
  const [apiReady, setApiReady] = useState(false)
  const [isLoadingConversations, setIsLoadingConversations] = useState(true)
  const [conversationRefreshKey, setConversationRefreshKey] = useState(0)
  const [isCreating, setIsCreating] = useState(false)
  const [isSending, setIsSending] = useState(false)
  const [attachmentState, setAttachmentState] = useState<AttachmentState>({
    conversationId: null,
    attachments: [],
    error: null,
  })
  const [attachmentRefreshKey, setAttachmentRefreshKey] = useState(0)
  const [isUploadingAttachments, setIsUploadingAttachments] = useState(false)
  const [sourceFilters, setSourceFilters] = useState<ChatSourceFilters>({
    documentIds: [],
    categoryIds: [],
  })

  useEffect(() => {
    let isCurrent = true
    listConversations()
      .then((result) => {
        if (isCurrent) {
          setConversations(result)
          setApiReady(true)
          setActiveConversationId((current) =>
            current && result.some((conversation) => conversation.id === current)
              ? current
              : (result[0]?.id ?? null),
          )
        }
      })
      .catch((requestError: unknown) => {
        if (isCurrent) {
          setApiReady(false)
          setError(
            getErrorMessage(
              requestError,
              'Impossibile raggiungere il backend.',
            ),
          )
        }
      })
      .finally(() => {
        if (isCurrent) {
          setIsLoadingConversations(false)
        }
      })

    return () => {
      isCurrent = false
    }
  }, [conversationRefreshKey])

  useEffect(() => {
    if (!activeConversationId) return

    const conversationId = activeConversationId
    let isCurrent = true
    let timeoutId: number | undefined
    async function refreshAttachments() {
      try {
        const result = await listChatAttachments(conversationId)
        if (!isCurrent) return
        setAttachmentState({
          conversationId,
          attachments: result,
          error: null,
        })
        if (
          result.some(
            (attachment) =>
              attachment.processing_status === 'uploaded' ||
              attachment.processing_status === 'processing',
          )
        ) {
          timeoutId = window.setTimeout(() => {
            void refreshAttachments()
          }, 2000)
        }
      } catch (requestError) {
        if (isCurrent) {
          setAttachmentState((current) => ({
            conversationId,
            attachments:
              current.conversationId === conversationId
                ? current.attachments
                : [],
            error: getErrorMessage(
              requestError,
              'Impossibile caricare gli allegati della chat.',
            ),
          }))
        }
      }
    }

    void refreshAttachments()

    listMessages(conversationId)
      .then((result) => {
        if (isCurrent) {
          setMessageState({
            conversationId,
            messages: result,
          })
        }
      })
      .catch((requestError: unknown) => {
        if (isCurrent) {
          setMessageState({
            conversationId,
            messages: [],
          })
          setError(
            getErrorMessage(
              requestError,
              'Impossibile caricare i messaggi.',
            ),
          )
        }
      })

    return () => {
      isCurrent = false
      if (timeoutId !== undefined) window.clearTimeout(timeoutId)
    }
  }, [activeConversationId, attachmentRefreshKey])

  const activeConversation = conversations.find(
    (conversation) => conversation.id === activeConversationId,
  )
  const messages =
    messageState.conversationId === activeConversationId
      ? messageState.messages
      : []
  const isLoadingMessages =
    activeConversationId !== null &&
    messageState.conversationId !== activeConversationId
  const attachments =
    attachmentState.conversationId === activeConversationId
      ? attachmentState.attachments
      : []
  const attachmentError =
    attachmentState.conversationId === activeConversationId
      ? attachmentState.error
      : null
  const isLoadingAttachments =
    activeConversationId !== null &&
    attachmentState.conversationId !== activeConversationId

  async function createConversation(): Promise<boolean> {
    setIsCreating(true)
    setError(null)
    try {
      const conversation = await createConversationRequest(
        'Nuova conversazione',
      )
      setConversations((current) => [conversation, ...current])
      setActiveConversationId(conversation.id)
      return true
    } catch (requestError) {
      setError(
        getErrorMessage(
          requestError,
          'Impossibile creare la conversazione.',
        ),
      )
      return false
    } finally {
      setIsCreating(false)
    }
  }

  async function sendMessage(content: string): Promise<boolean> {
    const text = content.trim()
    const conversationId = activeConversationId
    if (!text || !conversationId || isSending) {
      return false
    }

    setIsSending(true)
    setError(null)
    try {
      const message = await sendMessageRequest(
        conversationId,
        text,
        sourceFilters,
      )
      const isActive = activeConversationId === conversationId
      if (isActive) {
        setMessageState((current) =>
          current.conversationId === conversationId
            ? {
                ...current,
                messages: [
                  ...current.messages,
                  message.user_message,
                  message.assistant_message,
                ],
              }
            : current,
        )
      }
      setConversationRefreshKey((current) => current + 1)
      return isActive
    } catch (requestError) {
      setError(
        getErrorMessage(
          requestError,
          'Impossibile inviare il messaggio.',
        ),
      )
      return false
    } finally {
      setIsSending(false)
    }
  }

  async function uploadAttachments(files: File[]): Promise<boolean> {
    const conversationId = activeConversationId
    if (
      !conversationId ||
      files.length === 0 ||
      isUploadingAttachments
    ) {
      return false
    }

    setIsUploadingAttachments(true)
    setAttachmentState((current) => ({
      conversationId,
      attachments:
        current.conversationId === conversationId ? current.attachments : [],
      error: null,
    }))
    let uploadedAll = true
    let uploadError: string | null = null
    try {
      for (const file of files) {
        await uploadChatAttachment(conversationId, file)
      }
    } catch (requestError) {
      uploadedAll = false
      uploadError = getErrorMessage(
        requestError,
        'Impossibile caricare uno o più allegati.',
      )
    }

    try {
      setAttachmentState({
        conversationId,
        attachments: await listChatAttachments(conversationId),
        error: uploadError,
      })
    } catch (requestError) {
      uploadedAll = false
      setAttachmentState((current) => ({
        conversationId,
        attachments:
          current.conversationId === conversationId ? current.attachments : [],
        error: getErrorMessage(
          requestError,
          'Impossibile aggiornare l’elenco degli allegati.',
        ),
      }))
    } finally {
      setIsUploadingAttachments(false)
    }
    setAttachmentRefreshKey((current) => current + 1)
    return uploadedAll
  }

  async function deleteAttachment(documentId: string): Promise<boolean> {
    const conversationId = activeConversationId
    if (!conversationId) return false

    setAttachmentState((current) => ({
      conversationId,
      attachments:
        current.conversationId === conversationId ? current.attachments : [],
      error: null,
    }))
    try {
      await deleteChatAttachmentRequest(conversationId, documentId)
      setAttachmentState((current) => ({
        conversationId,
        attachments:
          current.conversationId === conversationId
            ? current.attachments.filter(
                (attachment) => attachment.id !== documentId,
              )
            : current.attachments,
        error: null,
      }))
      return true
    } catch (requestError) {
      setAttachmentState((current) => ({
        conversationId,
        attachments:
          current.conversationId === conversationId ? current.attachments : [],
        error: getErrorMessage(
          requestError,
          'Impossibile rimuovere l’allegato.',
        ),
      }))
      return false
    }
  }

  function selectConversation(conversationId: string) {
    setActiveConversationId(conversationId)
    setError(null)
  }

  function retry() {
    setError(null)
    setIsLoadingConversations(true)
    setConversationRefreshKey((current) => current + 1)
  }

  return {
    activeConversation,
    activeConversationId,
    attachmentError,
    attachments,
    apiReady,
    conversations,
    createConversation,
    error,
    isCreating,
    isLoadingConversations,
    isLoadingAttachments,
    isLoadingMessages,
    isSending,
    isUploadingAttachments,
    messages,
    retry,
    deleteAttachment,
    selectConversation,
    setSourceFilters,
    sourceFilters,
    sendMessage,
    uploadAttachments,
  }
}
