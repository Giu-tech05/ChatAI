import { type FormEvent, type KeyboardEvent } from 'react'

type MessageComposerProps = {
  draft: string
  isLoading: boolean
  isSending: boolean
  isWaitingForAttachments: boolean
  onChange: (draft: string) => void
  onSend: (content: string) => Promise<boolean>
}

export function MessageComposer({
  draft,
  isLoading,
  isSending,
  isWaitingForAttachments,
  onChange,
  onSend,
}: MessageComposerProps) {
  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    await onSend(draft)
  }

  function handleKeyDown(event: KeyboardEvent<HTMLTextAreaElement>) {
    if (event.key === 'Enter' && !event.shiftKey) {
      event.preventDefault()
      event.currentTarget.form?.requestSubmit()
    }
  }

  return (
    <div className="composer-wrap">
      <form className="composer" onSubmit={(event) => void handleSubmit(event)}>
        <textarea
          aria-label="Scrivi un messaggio"
          placeholder={
            isWaitingForAttachments
              ? 'Attendi l’indicizzazione degli allegati...'
              : 'Scrivi un messaggio...'
          }
          value={draft}
          rows={1}
          maxLength={10000}
          onChange={(event) => onChange(event.target.value)}
          onKeyDown={handleKeyDown}
          disabled={isSending || isLoading}
        />
        <button
          className="send-button"
          type="submit"
          aria-label="Invia messaggio"
          disabled={!draft.trim() || isSending || isLoading}
        >
          {isSending ? '...' : '↑'}
        </button>
      </form>
      <p className="composer-note">
        {isWaitingForAttachments
          ? 'Attendi che gli allegati siano disponibili prima di inviare la domanda.'
          : 'Evita di condividere dati sensibili. Le risposte sono generate dal provider AI configurato.'}
      </p>
    </div>
  )
}
