import { useAdminUsersPage } from '../hooks/useAdminUsersPage'
import { USER_ROLES } from '../utils/userRoles'

export function AdminUsersPage() {
  const {
    users,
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
  } = useAdminUsersPage()
  return (
    <section className="admin-page" aria-labelledby="admin-title">
      <header className="admin-page-heading">
        <div>
          <p className="eyebrow">AMMINISTRAZIONE</p>
          <h1 id="admin-title">Utenti e conversazioni</h1>
          <p>Gestisci gli account e consulta lo storico associato.</p>
        </div>
        <span className="admin-count">{users.length} utenti</span>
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

      <div className="admin-grid">
        <section className="admin-card">
          <h2>Aggiungi utente</h2>
          <form className="admin-form" onSubmit={(event) => void handleCreateUser(event)}>
            <label>
              Nome visualizzato
              <input
                required
                maxLength={120}
                value={displayName}
                onChange={(event) => setDisplayName(event.target.value)}
              />
            </label>
            <label>
              Email
              <input
                type="email"
                required
                autoComplete="email"
                value={email}
                onChange={(event) => setEmail(event.target.value)}
              />
            </label>
            <label>
              Password iniziale
              <input
                type="password"
                required
                minLength={12}
                maxLength={128}
                autoComplete="new-password"
                value={password}
                onChange={(event) => setPassword(event.target.value)}
              />
            </label>
            <p className="admin-hint">
              L’account viene creato con ruolo Utente. Comunica la password
              iniziale in modo sicuro.
            </p>
            <button className="primary-button" disabled={isCreating}>
              {isCreating ? 'Creazione...' : 'Crea account'}
            </button>
          </form>
        </section>

        <section className="admin-card admin-user-card">
          <div className="admin-section-heading">
            <h2>Utenti registrati</h2>
            <label className="admin-filter">
              Conversazioni
              <select
                value={conversationScope}
                onChange={(event) => {
                  setConversationScope(event.target.value)
                  selectConversation('')
                }}
              >
                <option value="selected">Utente selezionato</option>
                <option value="unassigned">Senza proprietario</option>
                <option value="all">Tutte</option>
              </select>
            </label>
          </div>
          {isLoading ? (
            <p className="admin-empty">Caricamento utenti...</p>
          ) : users.length === 0 ? (
            <p className="admin-empty">Non ci sono ancora utenti.</p>
          ) : (
            <div className="admin-user-list">
              {users.map((user) => (
                <article
                  className={`admin-user-row${user.id === selectedUserId ? ' selected' : ''}`}
                  key={user.id}
                >
                  <button
                    className="admin-user-select"
                    type="button"
                    onClick={() => {
                      setSelectedUserId(user.id)
                      setConversationScope('selected')
                      selectConversation('')
                    }}
                  >
                    <strong>{user.display_name}</strong>
                    <span>{user.email}</span>
                  </button>
                  <select
                    aria-label={`Ruolo di ${user.email}`}
                    value={user.role}
                    disabled={savingUserId === user.id}
                    onChange={(event) => {
                      const role = USER_ROLES.find(
                        (candidate) => candidate === event.target.value,
                      )
                      if (role) {
                        void handleRoleChange(user.id, role)
                      }
                    }}
                  >
                    {USER_ROLES.map((role) => (
                      <option key={role} value={role}>
                        {role.replace('_', ' ')}
                      </option>
                    ))}
                  </select>
                  <button
                    className="admin-status-button"
                    type="button"
                    disabled={savingUserId === user.id}
                    onClick={() => void handleActiveChange(user)}
                  >
                    {user.is_active ? 'Disattiva' : 'Riattiva'}
                  </button>
                </article>
              ))}
            </div>
          )}
        </section>
      </div>

      <div className="admin-grid admin-history-grid">
        <section className="admin-card">
          <div className="admin-section-heading">
            <h2>
              {conversationScope === 'unassigned'
                ? 'Conversazioni senza proprietario'
                : conversationScope === 'all'
                  ? 'Tutte le conversazioni'
                  : `Conversazioni di ${selectedUser?.display_name ?? 'utente'}`}
            </h2>
            <span>{filteredConversations.length}</span>
          </div>
          {filteredConversations.length === 0 ? (
            <p className="admin-empty">Nessuna conversazione da mostrare.</p>
          ) : (
            <div className="admin-conversation-list">
              {filteredConversations.map((conversation) => (
                <button
                  className={`admin-conversation-row${conversation.id === selectedConversationId ? ' selected' : ''}`}
                  key={conversation.id}
                  type="button"
                  onClick={() => selectConversation(conversation.id)}
                >
                  <strong>{conversation.title}</strong>
                  <span>
                    {users.find((user) => user.id === conversation.owner_user_id)
                      ?.email ?? 'Senza proprietario'}
                  </span>
                </button>
              ))}
            </div>
          )}
        </section>

        <section className="admin-card admin-history-card">
          <div className="admin-section-heading">
            <h2>{selectedConversation?.title ?? 'Cronologia messaggi'}</h2>
            {selectedConversation &&
              selectedUserId &&
              selectedUser?.is_active &&
              selectedConversation.owner_user_id !== selectedUserId && (
                <button
                  className="secondary-button"
                  type="button"
                  disabled={isTransferring}
                  onClick={() => void handleTransferConversation()}
                >
                  {isTransferring
                    ? 'Assegnazione...'
                    : `Assegna a ${selectedUser?.display_name ?? 'utente'}`}
                </button>
              )}
          </div>
          {!selectedConversation ? (
            <p className="admin-empty">Seleziona una conversazione per leggerla.</p>
          ) : isLoadingMessages ? (
            <p className="admin-empty">Caricamento messaggi...</p>
          ) : messages.length === 0 ? (
            <p className="admin-empty">La conversazione non contiene messaggi.</p>
          ) : (
            <ol className="admin-message-list">
              {messages.map((message) => (
                <li className={`admin-message ${message.role}`} key={message.id}>
                  <div>
                    <strong>
                      {message.role === 'assistant' ? 'ChatAI' : 'Utente'}
                    </strong>
                    <time>
                      {new Date(message.created_at).toLocaleString('it-IT', {
                        dateStyle: 'short',
                        timeStyle: 'short',
                      })}
                    </time>
                  </div>
                  <p>{message.content}</p>
                </li>
              ))}
            </ol>
          )}
        </section>
      </div>
    </section>
  )
}
