import { useState, type FormEvent } from 'react'
import { login, register } from '../services/authApi'
import type { LoginResponse } from '../types/auth'

type AuthPageProps = {
  notice?: string | null
  onAuthenticated: (result: LoginResponse) => void
}

export function AuthPage({ notice, onAuthenticated }: AuthPageProps) {
  const [isRegistering, setIsRegistering] = useState(false)
  const [email, setEmail] = useState('')
  const [displayName, setDisplayName] = useState('')
  const [password, setPassword] = useState('')
  const [error, setError] = useState<string | null>(null)
  const [isSubmitting, setIsSubmitting] = useState(false)

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setIsSubmitting(true)
    setError(null)
    try {
      if (isRegistering) {
        await register(email, displayName, password)
      }
      const result = await login(email, password)
      onAuthenticated(result)
    } catch (requestError) {
      setError(
        requestError instanceof Error
          ? requestError.message
          : 'Impossibile completare l’accesso.',
      )
    } finally {
      setIsSubmitting(false)
    }
  }

  function toggleMode() {
    setIsRegistering((current) => !current)
    setError(null)
  }

  return (
    <main className="auth-page">
      <section className="auth-card" aria-labelledby="auth-title">
        <div className="brand-mark" aria-hidden="true">
          C
        </div>
        <p className="eyebrow">CHAT CON AI</p>
        <h1 id="auth-title">
          {isRegistering ? 'Crea il tuo account' : 'Bentornato'}
        </h1>
        <p className="auth-copy">
          {isRegistering
            ? 'Registrati per salvare e consultare le tue conversazioni.'
            : 'Accedi per continuare le tue conversazioni.'}
        </p>
        <form className="auth-form" onSubmit={(event) => void handleSubmit(event)}>
          <label>
            Email
            <input
              autoComplete="email"
              type="email"
              required
              value={email}
              onChange={(event) => setEmail(event.target.value)}
            />
          </label>
          {isRegistering && (
            <label>
              Nome visualizzato
              <input
                autoComplete="name"
                required
                maxLength={120}
                value={displayName}
                onChange={(event) => setDisplayName(event.target.value)}
              />
            </label>
          )}
          <label>
            Password
            <input
              autoComplete={isRegistering ? 'new-password' : 'current-password'}
              type="password"
              minLength={isRegistering ? 12 : 1}
              maxLength={128}
              required
              value={password}
              onChange={(event) => setPassword(event.target.value)}
            />
          </label>
          {isRegistering && (
            <p className="auth-hint">Usa almeno 12 caratteri.</p>
          )}
          {notice && (
            <p className="auth-error" role="alert">
              {notice}
            </p>
          )}
          {error && (
            <p className="auth-error" role="alert">
              {error}
            </p>
          )}
          <button className="primary-button auth-submit" disabled={isSubmitting}>
            {isSubmitting
              ? 'Attendi...'
              : isRegistering
                ? 'Crea account'
                : 'Accedi'}
          </button>
        </form>
        <button className="auth-toggle" type="button" onClick={toggleMode}>
          {isRegistering
            ? 'Hai già un account? Accedi'
            : 'Non hai un account? Registrati'}
        </button>
      </section>
    </main>
  )
}
