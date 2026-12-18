import { useState } from 'react'
import {
  ChatHeader,
  ChatSidebar,
  ConversationAttachments,
  ErrorBanner,
  MessageComposer,
  MessageList,
  SourceFilterPanel,
  WelcomeScreen,
} from '../components'
import { useChat } from '../hooks/useChat'
import type { AuthUser } from '../types/auth'
import { AccountPage } from './AccountPage'
import { AdminUsersPage } from './AdminUsersPage'
import { DocumentsPage } from './DocumentsPage'
import { MemoryPage } from './MemoryPage'

type ChatPageProps = {
  user: AuthUser
  onLogout: () => void
  onUserUpdated: (user: AuthUser) => void
}

export function ChatPage({
  user,
  onLogout,
  onUserUpdated,
}: ChatPageProps) {
  const [isSidebarOpen, setIsSidebarOpen] = useState(false)
  const [isAdminPageOpen, setIsAdminPageOpen] = useState(false)
  const [isMemoryPageOpen, setIsMemoryPageOpen] = useState(false)
  const [isDocumentsPageOpen, setIsDocumentsPageOpen] = useState(false)
  const [isAccountPageOpen, setIsAccountPageOpen] = useState(false)
  const [draft, setDraft] = useState('')
  const chat = useChat()
  const isWaitingForAttachments =
    chat.isLoadingAttachments ||
    chat.isUploadingAttachments ||
    chat.attachments.some(
      (attachment) =>
        attachment.processing_status === 'uploaded' ||
        attachment.processing_status === 'processing',
    )

  async function handleCreateConversation() {
    if (await chat.createConversation()) {
      setIsSidebarOpen(false)
      setIsAdminPageOpen(false)
      setIsMemoryPageOpen(false)
      setIsDocumentsPageOpen(false)
      setIsAccountPageOpen(false)
      setDraft('')
    }
  }

  async function handleSendMessage(content: string): Promise<boolean> {
    const sent = await chat.sendMessage(content)
    if (sent) setDraft('')
    return sent
  }

  function handleSelectConversation(conversationId: string) {
    chat.selectConversation(conversationId)
    setIsSidebarOpen(false)
    setIsDocumentsPageOpen(false)
    setIsAccountPageOpen(false)
  }

  return (
    <div className={`app-shell${isSidebarOpen ? ' sidebar-open' : ''}`}>
      <ChatSidebar
        activeConversationId={chat.activeConversationId}
        apiReady={chat.apiReady}
        conversations={chat.conversations}
        isCreating={chat.isCreating}
        isLoadingConversations={chat.isLoadingConversations}
        isOpen={isSidebarOpen}
        onClose={() => setIsSidebarOpen(false)}
        onCreate={() => void handleCreateConversation()}
        onSelect={handleSelectConversation}
      />

      <main className="main-panel">
        <ChatHeader
          accountPanelOpen={isAccountPageOpen}
          adminPanelOpen={isAdminPageOpen}
          apiReady={chat.apiReady}
          isAdministrator={user.role === 'administrator'}
          memoryPanelOpen={isMemoryPageOpen}
          onToggleAdmin={() => {
            setIsMemoryPageOpen(false)
            setIsDocumentsPageOpen(false)
            setIsAccountPageOpen(false)
            setIsAdminPageOpen((open) => !open)
          }}
          onToggleMemory={() => {
            setIsAdminPageOpen(false)
            setIsDocumentsPageOpen(false)
            setIsAccountPageOpen(false)
            setIsMemoryPageOpen((open) => !open)
          }}
          documentsPanelOpen={isDocumentsPageOpen}
          onToggleDocuments={() => {
            setIsAdminPageOpen(false)
            setIsMemoryPageOpen(false)
            setIsAccountPageOpen(false)
            setIsDocumentsPageOpen((open) => !open)
          }}
          onToggleAccount={() => {
            setIsAdminPageOpen(false)
            setIsMemoryPageOpen(false)
            setIsDocumentsPageOpen(false)
            setIsAccountPageOpen((open) => !open)
          }}
          onLogout={onLogout}
          onToggleSidebar={() => setIsSidebarOpen((open) => !open)}
          sidebarOpen={isSidebarOpen}
          title={
            isMemoryPageOpen
              ? 'Memorie'
              : isAdminPageOpen
                ? 'Gestione utenti'
                : isDocumentsPageOpen
                  ? 'Documenti'
                  : isAccountPageOpen
                    ? 'Il mio account'
                  : chat.activeConversation?.title ?? 'Conversazioni'
          }
          userName={user.display_name}
        />

        {isDocumentsPageOpen ? (
          <DocumentsPage
            canManageDocuments={
              user.role === 'content_manager' ||
              user.role === 'administrator'
            }
          />
        ) : isMemoryPageOpen ? (
          <MemoryPage
            conversationId={
              chat.activeConversation?.owner_user_id === user.id
                ? chat.activeConversation.id
                : null
            }
            onReturnToChat={() => setIsMemoryPageOpen(false)}
          />
        ) : isAccountPageOpen ? (
          <AccountPage user={user} onUserUpdated={onUserUpdated} />
        ) : isAdminPageOpen && user.role === 'administrator' ? (
          <AdminUsersPage />
        ) : (
          <>
            {chat.error && (
              <ErrorBanner message={chat.error} onRetry={chat.retry} />
            )}
            {chat.activeConversation ? (
              <>
                <div className="chat-scroll-area">
                  <ConversationAttachments
                    attachments={chat.attachments}
                    error={chat.attachmentError}
                    isLoading={chat.isLoadingAttachments}
                    isUploading={chat.isUploadingAttachments}
                    onDelete={chat.deleteAttachment}
                    onUpload={chat.uploadAttachments}
                  />
                  <SourceFilterPanel
                    filters={chat.sourceFilters}
                    onChange={chat.setSourceFilters}
                  />
                  <MessageList
                    attachments={chat.attachments}
                    isLoading={chat.isLoadingMessages}
                    messages={chat.messages}
                  />
                </div>
                <MessageComposer
                  draft={draft}
                  isLoading={
                    chat.isLoadingMessages || isWaitingForAttachments
                  }
                  isWaitingForAttachments={isWaitingForAttachments}
                  isSending={chat.isSending}
                  onChange={setDraft}
                  onSend={handleSendMessage}
                />
              </>
            ) : (
              <WelcomeScreen
                isCreating={chat.isCreating}
                onCreate={() => void handleCreateConversation()}
              />
            )}
          </>
        )}
      </main>
    </div>
  )
}
