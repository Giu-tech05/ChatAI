import { useMemoryPage } from '../hooks/useMemoryPage'
import {
  formatMemoryDate,
  isMemoryCurrent,
  MEMORY_CATEGORIES,
  memoryCategoryLabel,
} from '../utils/memory'

export function MemoryPage({
  conversationId,
  onReturnToChat,
}: {
  conversationId: string | null
  onReturnToChat: () => void
}) {
  const {
    memories,
    suggestions,
    suggestionConversationId,
    draft,
    setDraft,
    editingMemoryId,
    pendingSuggestion,
    isLoading,
    isSuggesting,
    isSaving,
    deletingMemoryId,
    error,
    notice,
    handleSuggest,
    reviewSuggestion,
    editMemory,
    resetEditor,
    handleSave,
    handleDelete,
  } = useMemoryPage(conversationId)
  const visibleSuggestions =
    suggestionConversationId === conversationId ? suggestions : []
  return (
    <section className="admin-page memory-page" aria-labelledby="memory-title">
      <header className="admin-page-heading">
        <div>
          <p className="eyebrow">MEMORIA PERSONALE</p>
          <h1 id="memory-title">Le tue memorie</h1>
          <p>
            Sono note personali, non la cronologia: quelle attive vengono
            aggiunte automaticamente ai messaggi delle tue conversazioni.
            Restano private e puoi modificarle o eliminarle in qualsiasi
            momento.
          </p>
        </div>
        <span className="admin-count">{memories.length} memorie</span>
      </header>

      {error && (
        <p className="admin-feedback error" role="alert">
          {error}
        </p>
      )}
      {notice && (
        <p className="admin-feedback success" role="status">
          {notice}
        </p>
      )}

      <div className="admin-grid memory-grid">
        <section className="admin-card">
          <h2>
            {editingMemoryId
              ? 'Modifica memoria'
              : pendingSuggestion
                ? 'Verifica il suggerimento'
                : 'Aggiungi una memoria'}
          </h2>
          <p className="admin-hint">
            Le proposte AI non vengono salvate automaticamente: le rivedi e le
            confermi tu. La scadenza predefinita è di 90 giorni e puoi
            modificarla.
          </p>
          <form
            className="admin-form"
            onSubmit={(event) => void handleSave(event)}
          >
            <label>
              Categoria
              <select
                required
                value={draft.category}
                onChange={(event) => {
                  const category = MEMORY_CATEGORIES.find(
                    (item) => item.value === event.target.value,
                  )
                  if (category) {
                    setDraft((current) => ({
                      ...current,
                      category: category.value,
                    }))
                  }
                }}
              >
                {MEMORY_CATEGORIES.map((category) => (
                  <option key={category.value} value={category.value}>
                    {category.label}
                  </option>
                ))}
              </select>
            </label>
            <label>
              Titolo
              <input
                required
                maxLength={160}
                value={draft.title}
                onChange={(event) =>
                  setDraft((current) => ({
                    ...current,
                    title: event.target.value,
                  }))
                }
              />
            </label>
            <label>
              Contenuto
              <textarea
                required
                maxLength={1200}
                rows={4}
                value={draft.content}
                onChange={(event) =>
                  setDraft((current) => ({
                    ...current,
                    content: event.target.value,
                  }))
                }
              />
            </label>
            <div className="memory-date-fields">
              <label>
                Valida dal
                <input
                  type="date"
                  required
                  value={draft.validFrom}
                  onChange={(event) =>
                    setDraft((current) => ({
                      ...current,
                      validFrom: event.target.value,
                    }))
                  }
                />
              </label>
              <label>
                Scade il
                <input
                  type="date"
                  required
                  value={draft.expiresAt}
                  onChange={(event) =>
                    setDraft((current) => ({
                      ...current,
                      expiresAt: event.target.value,
                    }))
                  }
                />
              </label>
            </div>
            <div className="memory-form-actions">
              <button
                className="primary-button"
                type="submit"
                disabled={isSaving}
              >
                {isSaving
                  ? 'Salvataggio...'
                  : pendingSuggestion
                    ? 'Conferma e salva'
                    : editingMemoryId
                      ? 'Aggiorna memoria'
                      : 'Crea memoria'}
              </button>
              {(editingMemoryId || pendingSuggestion) && (
                <button
                  className="secondary-button"
                  type="button"
                  onClick={resetEditor}
                >
                  Annulla
                </button>
              )}
            </div>
          </form>
        </section>

        <section className="admin-card">
          <div className="admin-section-heading">
            <h2>Memorie salvate</h2>
            <span>{memories.length}</span>
          </div>
          {isLoading ? (
            <p className="admin-empty">Caricamento memorie...</p>
          ) : memories.length === 0 ? (
            <p className="admin-empty">
              Non hai ancora memorie. Puoi crearne una oppure chiedere
              all’AI di proporle dalla conversazione aperta.
            </p>
          ) : (
            <div className="memory-list">
              {memories.map((memory) => {
                const current = isMemoryCurrent(memory)
                return (
                  <article className="memory-entry" key={memory.id}>
                    <div className="memory-entry-heading">
                      <div>
                        <span className="memory-category">
                          {memoryCategoryLabel(memory.category)}
                        </span>
                        <h3>{memory.title}</h3>
                      </div>
                      <span
                        className={`memory-status${current ? ' current' : ''}`}
                      >
                        {current ? 'Attiva' : 'Non attiva'}
                      </span>
                    </div>
                    <p className="memory-content">{memory.content}</p>
                    <p className="memory-provenance">
                      Origine:{' '}
                      {memory.source_type === 'ai_suggestion'
                        ? `suggerimento AI — ${memory.source_conversation_title ?? 'conversazione'}`
                        : 'inserita da te'}
                      {memory.source_message_id &&
                        ` (messaggio ${memory.source_message_id.slice(0, 8)})`}
                    </p>
                    <p className="memory-validity">
                      Valida dal {formatMemoryDate(memory.valid_from)} al{' '}
                      {formatMemoryDate(memory.expires_at)}
                    </p>
                    <div className="memory-entry-actions">
                      <button
                        className="secondary-button"
                        type="button"
                        onClick={() => editMemory(memory)}
                      >
                        Modifica
                      </button>
                      <button
                        className="secondary-button danger-button"
                        type="button"
                        disabled={deletingMemoryId === memory.id}
                        onClick={() => void handleDelete(memory)}
                      >
                        {deletingMemoryId === memory.id
                          ? 'Eliminazione...'
                          : 'Elimina'}
                      </button>
                    </div>
                  </article>
                )
              })}
            </div>
          )}
        </section>
      </div>

      <section className="admin-card memory-suggestions">
        <div className="admin-section-heading">
          <div>
            <h2>Suggerimenti dall’AI</h2>
            <p className="admin-hint">
              L’AI analizza i messaggi utente della chat corrente; sei tu a
              rivedere e confermare ogni proposta.
            </p>
          </div>
          <button
            className="secondary-button"
            type="button"
            disabled={Boolean(conversationId) && isSuggesting}
            onClick={() => {
              if (conversationId) {
                void handleSuggest()
              } else {
                onReturnToChat()
              }
            }}
          >
            {isSuggesting
              ? 'Analisi...'
              : conversationId
                ? 'Analizza conversazione'
                : 'Apri una conversazione'}
          </button>
        </div>
        {visibleSuggestions.length > 0 ? (
          <div className="memory-suggestion-list">
            {visibleSuggestions.map((suggestion, index) => (
              <article
                className="memory-suggestion"
                key={`${suggestion.source_message_id}-${index}`}
              >
                <span className="memory-category">
                  {memoryCategoryLabel(suggestion.category)}
                </span>
                <h3>{suggestion.title}</h3>
                <p>{suggestion.content}</p>
                <blockquote>{suggestion.source_excerpt}</blockquote>
                <button
                  className="primary-button"
                  type="button"
                  onClick={() => reviewSuggestion(suggestion)}
                >
                  Rivedi e conferma
                </button>
              </article>
            ))}
          </div>
        ) : (
          <p className="admin-empty">
            {conversationId
              ? 'Avvia l’analisi per ricevere eventuali proposte.'
              : 'Seleziona prima una tua conversazione.'}
          </p>
        )}
      </section>
    </section>
  )
}
