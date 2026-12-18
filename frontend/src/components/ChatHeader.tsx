type ChatHeaderProps = {
  accountPanelOpen: boolean
  adminPanelOpen: boolean
  apiReady: boolean
  documentsPanelOpen: boolean
  isAdministrator: boolean
  memoryPanelOpen: boolean
  onToggleDocuments: () => void
  onToggleAccount: () => void
  onToggleAdmin: () => void
  onToggleMemory: () => void
  onLogout: () => void
  onToggleSidebar: () => void
  title: string
  sidebarOpen: boolean
  userName: string
}

export function ChatHeader({
  accountPanelOpen,
  adminPanelOpen,
  apiReady,
  documentsPanelOpen,
  isAdministrator,
  memoryPanelOpen,
  onToggleDocuments,
  onToggleAccount,
  onToggleAdmin,
  onToggleMemory,
  onLogout,
  onToggleSidebar,
  title,
  sidebarOpen,
  userName,
}: ChatHeaderProps) {
  return (
    <header className="topbar">
      <button
        className="menu-button"
        type="button"
        aria-label="Apri menu conversazioni"
        aria-expanded={sidebarOpen}
        onClick={onToggleSidebar}
      >
        <span />
        <span />
        <span />
      </button>
      <div className="topbar-context">
        <span className="eyebrow">IL TUO SPAZIO DI LAVORO</span>
        <span className="topbar-title">{title}</span>
      </div>
      <div className="topbar-status">
        <span className={`connection-dot${apiReady ? ' connected' : ''}`} />
        <span>{apiReady ? 'Online' : 'Offline'}</span>
      </div>
      <span className="topbar-user">{userName}</span>
      <button
        className="admin-toggle-button account-toggle-button"
        type="button"
        aria-pressed={accountPanelOpen}
        aria-label="Apri il mio account"
        title="Il mio account"
        onClick={onToggleAccount}
      >
        Account
      </button>
      {isAdministrator && (
        <button
          className="admin-toggle-button"
          type="button"
          aria-pressed={adminPanelOpen}
          onClick={onToggleAdmin}
        >
          {adminPanelOpen ? 'Torna alla chat' : 'Gestione utenti'}
        </button>
      )}
      <button
        className="admin-toggle-button documents-toggle-button"
        type="button"
        aria-pressed={documentsPanelOpen}
        onClick={onToggleDocuments}
      >
        {documentsPanelOpen ? 'Torna alla chat' : 'Documenti'}
      </button>
      <button
        className="admin-toggle-button memory-toggle-button"
        type="button"
        aria-pressed={memoryPanelOpen}
        onClick={onToggleMemory}
      >
        {memoryPanelOpen ? 'Torna alla chat' : 'Memorie'}
      </button>
      <button className="logout-button" type="button" onClick={onLogout}>
        Esci
      </button>
    </header>
  )
}
