import type { Conversation } from '../types/chat'

type ChatSidebarProps = {
  activeConversationId: string | null
  apiReady: boolean
  conversations: Conversation[]
  isCreating: boolean
  isLoadingConversations: boolean
  isOpen: boolean
  onClose: () => void
  onCreate: () => void
  onSelect: (conversationId: string) => void
}

export function ChatSidebar({
  activeConversationId,
  apiReady,
  conversations,
  isCreating,
  isLoadingConversations,
  isOpen,
  onClose,
  onCreate,
  onSelect,
}: ChatSidebarProps) {
  return (
    <>
      {isOpen && (
        <button
          className="mobile-backdrop"
          type="button"
          aria-label="Chiudi menu"
          onClick={onClose}
        />
      )}

      <aside className="sidebar">
        <a className="brand" href="/" aria-label="ChatAI, pagina iniziale">
          <span className="brand-mark">C</span>
          <span>
            <strong>chatai</strong>
            <small>workspace</small>
          </span>
        </a>

        <button
          className="new-chat-button"
          type="button"
          onClick={onCreate}
          disabled={isCreating}
        >
          <span aria-hidden="true">＋</span>
          {isCreating ? 'Creazione...' : 'Nuova conversazione'}
        </button>

        <div className="sidebar-section-heading">
          <span>Le tue conversazioni</span>
          <span className="conversation-count">{conversations.length}</span>
        </div>

        <nav className="conversation-list" aria-label="Conversazioni">
          {isLoadingConversations && conversations.length === 0 ? (
            <p className="sidebar-empty">Caricamento...</p>
          ) : conversations.length === 0 ? (
            <p className="sidebar-empty">Le tue nuove chat appariranno qui.</p>
          ) : (
            conversations.map((conversation) => (
              <button
                className={`conversation-link${conversation.id === activeConversationId ? ' active' : ''}`}
                key={conversation.id}
                type="button"
                aria-current={
                  conversation.id === activeConversationId ? 'page' : undefined
                }
                onClick={() => onSelect(conversation.id)}
              >
                <span className="conversation-icon" aria-hidden="true">
                  ◌
                </span>
                <span className="conversation-title">{conversation.title}</span>
              </button>
            ))
          )}
        </nav>

        <div className="sidebar-footer">
          <span className={`connection-dot${apiReady ? ' connected' : ''}`} />
          <span>{apiReady ? 'Backend collegato' : 'Backend non collegato'}</span>
        </div>
      </aside>
    </>
  )
}
