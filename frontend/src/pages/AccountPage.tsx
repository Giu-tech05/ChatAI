import { useState, type FormEvent } from 'react'
import {
  changeCurrentUserPassword,
  updateCurrentUser,
} from '../services/authApi'
import type { AuthUser } from '../types/auth'
import { getErrorMessage } from '../utils/errors'

type AccountPageProps = {
  user: AuthUser
  onUserUpdated: (user: AuthUser) => void
}

export function AccountPage({ user, onUserUpdated }: AccountPageProps) {
  const [displayName, setDisplayName] = useState(user.display_name)
  const [isSavingProfile, setIsSavingProfile] = useState(false)
  const [profileError, setProfileError] = useState<string | null>(null)
  const [profileNotice, setProfileNotice] = useState<string | null>(null)
  const [currentPassword, setCurrentPassword] = useState('')
  const [newPassword, setNewPassword] = useState('')
  const [confirmPassword, setConfirmPassword] = useState('')
  const [isSavingPassword, setIsSavingPassword] = useState(false)
  const [passwordError, setPasswordError] = useState<string | null>(null)
  const [passwordNotice, setPasswordNotice] = useState<string | null>(null)

  async function saveProfile(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setIsSavingProfile(true)
    setProfileError(null)
    setProfileNotice(null)
    try {
      const updatedUser = await updateCurrentUser({
        display_name: displayName.trim(),
      })
      setDisplayName(updatedUser.display_name)
      onUserUpdated(updatedUser)
      setProfileNotice('Nome visualizzato aggiornato.')
    } catch (requestError) {
      setProfileError(getErrorMessage(requestError))
    } finally {
      setIsSavingProfile(false)
    }
  }

  async function savePassword(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setPasswordError(null)
    setPasswordNotice(null)
    if (newPassword !== confirmPassword) {
      setPasswordError('Le nuove password non coincidono.')
      return
    }

    setIsSavingPassword(true)
    try {
      await changeCurrentUserPassword({
        current_password: currentPassword,
        new_password: newPassword,
      })
      setCurrentPassword('')
      setNewPassword('')
      setConfirmPassword('')
      setPasswordNotice('Password aggiornata correttamente.')
    } catch (requestError) {
      setPasswordError(getErrorMessage(requestError))
    } finally {
      setIsSavingPassword(false)
    }
  }

  return (
    <section className="admin-page account-page" aria-labelledby="account-title">
      <header className="admin-page-heading">
        <div>
          <p className="eyebrow">PROFILO PERSONALE</p>
          <h1 id="account-title">Il mio account</h1>
          <p>Visualizza i tuoi dati e aggiorna le credenziali.</p>
        </div>
      </header>

      <div className="admin-grid account-grid">
        <section className="admin-card" aria-labelledby="account-profile-title">
          <h2 id="account-profile-title">Dati account</h2>
          <div className="account-email">
            <span>Email</span>
            <strong>{user.email}</strong>
          </div>
          <form className="admin-form" onSubmit={(event) => void saveProfile(event)}>
            {profileError && (
              <p className="admin-feedback error" role="alert">
                {profileError}
              </p>
            )}
            {profileNotice && (
              <p className="admin-feedback success" role="status">
                {profileNotice}
              </p>
            )}
            <label>
              Nome visualizzato
              <input
                type="text"
                name="display-name"
                autoComplete="name"
                maxLength={120}
                required
                value={displayName}
                disabled={isSavingProfile}
                onChange={(event) => {
                  setDisplayName(event.target.value)
                  setProfileError(null)
                  setProfileNotice(null)
                }}
              />
            </label>
            <button
              className="primary-button"
              type="submit"
              disabled={
                isSavingProfile ||
                !displayName.trim() ||
                displayName.trim() === user.display_name
              }
            >
              {isSavingProfile ? 'Salvataggio...' : 'Salva nome'}
            </button>
          </form>
        </section>

        <section className="admin-card" aria-labelledby="account-password-title">
          <h2 id="account-password-title">Modifica password</h2>
          <p className="admin-hint">
            Per sicurezza, inserisci la password attuale. La nuova password
            deve contenere almeno 12 caratteri.
          </p>
          <form
            className="admin-form"
            onSubmit={(event) => void savePassword(event)}
          >
            {passwordError && (
              <p className="admin-feedback error" role="alert">
                {passwordError}
              </p>
            )}
            {passwordNotice && (
              <p className="admin-feedback success" role="status">
                {passwordNotice}
              </p>
            )}
            <label>
              Password attuale
              <input
                type="password"
                name="current-password"
                autoComplete="current-password"
                maxLength={128}
                required
                value={currentPassword}
                disabled={isSavingPassword}
                onChange={(event) => {
                  setCurrentPassword(event.target.value)
                  setPasswordError(null)
                  setPasswordNotice(null)
                }}
              />
            </label>
            <label>
              Nuova password
              <input
                type="password"
                name="new-password"
                autoComplete="new-password"
                minLength={12}
                maxLength={128}
                required
                value={newPassword}
                disabled={isSavingPassword}
                onChange={(event) => {
                  setNewPassword(event.target.value)
                  setPasswordError(null)
                  setPasswordNotice(null)
                }}
              />
            </label>
            <label>
              Conferma nuova password
              <input
                type="password"
                name="confirm-password"
                autoComplete="new-password"
                minLength={12}
                maxLength={128}
                required
                value={confirmPassword}
                disabled={isSavingPassword}
                onChange={(event) => {
                  setConfirmPassword(event.target.value)
                  setPasswordError(null)
                  setPasswordNotice(null)
                }}
              />
            </label>
            <button
              className="primary-button"
              type="submit"
              disabled={
                isSavingPassword ||
                !currentPassword ||
                newPassword.length < 12 ||
                !confirmPassword
              }
            >
              {isSavingPassword ? 'Aggiornamento...' : 'Aggiorna password'}
            </button>
          </form>
        </section>
      </div>
    </section>
  )
}
