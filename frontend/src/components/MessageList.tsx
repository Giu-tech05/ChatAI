import { useState } from 'react'
import { downloadDocument, getDocument } from '../services/documentsApi'
import { authenticatedApiBlob } from '../services/apiClient'
import type { ChatAttachment, ChatMessage } from '../types/chat'

type MessageListProps = {
  attachments: ChatAttachment[]
  isLoading: boolean
  messages: ChatMessage[]
}

export function MessageList({
  attachments,
  isLoading,
  messages,
}: MessageListProps) {
  return (
    <section className="messages-area" aria-label="Messaggi">
      {isLoading ? (
        <div className="loading-state">Caricamento messaggi...</div>
      ) : messages.length === 0 ? (
        <div className="empty-chat">
          <div className="empty-chat-mark" aria-hidden="true">
            ✳
          </div>
          <h1>La conversazione è pronta</h1>
          <p>
            Scrivi una domanda o un messaggio per iniziare la conversazione.
          </p>
        </div>
      ) : (
        <div className="message-thread">
          {messages.map((message) => (
            <article
              className={`message-row ${message.role}`}
              key={message.id}
            >
              {message.role === 'assistant' && (
                <span className="assistant-avatar" aria-hidden="true">
                  C
                </span>
              )}
              <div className="message-content">
                <div className="message-meta">
                  <strong>{message.role === 'assistant' ? 'ChatAI' : 'Tu'}</strong>
                  <time dateTime={message.created_at}>
                    {new Date(message.created_at).toLocaleString('it-IT', {
                      dateStyle: 'short',
                      timeStyle: 'short',
                    })}
                  </time>
                </div>
                <p className="message-bubble">{message.content}</p>
                {message.role === 'assistant' &&
                  message.citations.length > 0 && (
                    <section
                      className="message-citations"
                      aria-label="Fonti citate"
                    >
                      <h3>Fonti</h3>
                      {message.citations.map((citation, index) => (
                        <CitationCard
                          key={`${citation.source_id}-${citation.location ?? index}`}
                          attachments={attachments}
                          citation={citation}
                          conversationId={message.conversation_id}
                        />
                      ))}
                    </section>
                  )}
              </div>
              {message.role === 'user' && (
                <span className="user-avatar" aria-hidden="true">
                  G
                </span>
              )}
            </article>
          ))}
        </div>
      )}
    </section>
  )
}

function CitationCard({
  attachments,
  citation,
  conversationId,
}: {
  attachments: ChatAttachment[]
  citation: ChatMessage['citations'][number]
  conversationId: string
}) {
  const [isDownloading, setIsDownloading] = useState(false)
  const [error, setError] = useState<string | null>(null)

  async function downloadSource() {
    setIsDownloading(true)
    setError(null)
    try {
      const attachment = attachments.find(
        (item) => item.id === citation.source_id,
      )
      const isChatAttachment = citation.url?.includes('/attachments/') ?? false
      const file = isChatAttachment
        ? await authenticatedApiBlob(
            `/conversations/${encodeURIComponent(conversationId)}/attachments/${encodeURIComponent(citation.source_id)}/content`,
          )
        : await downloadDocument(citation.source_id)
      const source = isChatAttachment
        ? null
        : await getDocument(citation.source_id)
      const objectUrl = URL.createObjectURL(file)
      const link = window.document.createElement('a')
      link.href = objectUrl
      link.download =
        attachment?.original_name ?? source?.original_name ?? citation.title
      link.click()
      window.setTimeout(() => URL.revokeObjectURL(objectUrl), 1000)
    } catch (requestError) {
      setError(
        requestError instanceof Error
          ? requestError.message
          : 'Impossibile scaricare la fonte.',
      )
    } finally {
      setIsDownloading(false)
    }
  }

  return (
    <article className="message-citation">
      <div className="message-citation-heading">
        <strong>{citation.title}</strong>
        {citation.location && <span>{citation.location}</span>}
      </div>
      <p>{citation.excerpt}</p>
      <button
        className="secondary-button"
        type="button"
        disabled={isDownloading}
        onClick={() => void downloadSource()}
      >
        {isDownloading ? 'Download...' : 'Scarica fonte'}
      </button>
      {error && (
        <p className="admin-feedback error" role="alert">
          {error}
        </p>
      )}
    </article>
  )
}
