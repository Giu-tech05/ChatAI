import { useEffect, useState } from 'react'
import { getCurrentUser } from './services/authApi'
import { SESSION_UNAUTHORIZED_EVENT } from './services/apiClient'
import type { AuthUser, LoginResponse } from './types/auth'
import { AuthPage, ChatPage, SessionLoadingPage } from './pages'

function App() {
  const [user, setUser] = useState<AuthUser | null>(null)
  const [authNotice, setAuthNotice] = useState<string | null>(null)
  const [isCheckingSession, setIsCheckingSession] = useState(() =>
    Boolean(window.sessionStorage.getItem('chatai_access_token')),
  )

  useEffect(() => {
    function handleUnauthorized(event: Event) {
      const rejectedToken = (
        event as CustomEvent<{ token: string | null }>
      ).detail?.token
      if (
        window.sessionStorage.getItem('chatai_access_token') !== rejectedToken
      ) {
        return
      }

      window.sessionStorage.removeItem('chatai_access_token')
      setUser(null)
      setAuthNotice(
        'La sessione è scaduta o non è valida. Accedi nuovamente per continuare.',
      )
    }

    window.addEventListener(SESSION_UNAUTHORIZED_EVENT, handleUnauthorized)
    return () =>
      window.removeEventListener(SESSION_UNAUTHORIZED_EVENT, handleUnauthorized)
  }, [])

  useEffect(() => {
    let isCurrent = true
    const token = window.sessionStorage.getItem('chatai_access_token')
    if (!token) {
      return
    }

    getCurrentUser(token)
      .then((currentUser) => {
        if (isCurrent) setUser(currentUser)
      })
      .catch(() => {
        window.sessionStorage.removeItem('chatai_access_token')
        if (isCurrent) {
          setAuthNotice(
            'La sessione è scaduta o non è valida. Accedi nuovamente per continuare.',
          )
        }
      })
      .finally(() => {
        if (isCurrent) setIsCheckingSession(false)
      })

    return () => {
      isCurrent = false
    }
  }, [])

  function handleAuthenticated(result: LoginResponse) {
    window.sessionStorage.setItem('chatai_access_token', result.access_token)
    setAuthNotice(null)
    setUser(result.user)
  }

  function handleLogout() {
    window.sessionStorage.removeItem('chatai_access_token')
    setAuthNotice(null)
    setUser(null)
  }

  function handleUserUpdated(updatedUser: AuthUser) {
    setUser(updatedUser)
  }

  if (isCheckingSession) return <SessionLoadingPage />
  if (!user) {
    return (
      <AuthPage
        notice={authNotice}
        onAuthenticated={handleAuthenticated}
      />
    )
  }
  return (
    <ChatPage
      user={user}
      onLogout={handleLogout}
      onUserUpdated={handleUserUpdated}
    />
  )
}

export default App
