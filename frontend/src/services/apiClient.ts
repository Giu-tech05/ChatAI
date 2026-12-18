const apiBaseUrl = (
  import.meta.env.VITE_API_BASE_URL ?? 'http://localhost:8000/api/v1'
).replace(/\/+$/, '')

export const SESSION_UNAUTHORIZED_EVENT = 'chatai:unauthorized'

function notifyUnauthorized(token: string | null): void {
  window.dispatchEvent(
    new CustomEvent(SESSION_UNAUTHORIZED_EVENT, { detail: { token } }),
  )
}

async function getResponseErrorMessage(response: Response): Promise<string> {
  let message = `La richiesta non è riuscita (${response.status}).`
  try {
    const body: {
      detail?: unknown
      message?: unknown
      request_id?: unknown
    } = await response.json()
    if (typeof body.message === 'string') {
      message = body.message
    } else if (typeof body.detail === 'string') {
      message = body.detail
    }
    if (typeof body.request_id === 'string') {
      message += ` (ID richiesta: ${body.request_id})`
    }
  } catch {
    if (response.statusText) {
      message = response.statusText
    }
  }
  return message
}

async function request<T>(
  path: string,
  options: RequestInit = {},
): Promise<T> {
  const headers = new Headers(options.headers)
  const isFormData = options.body instanceof FormData
  if (options.body && !isFormData && !headers.has('Content-Type')) {
    headers.set('Content-Type', 'application/json')
  }
  const token = window.sessionStorage.getItem('chatai_access_token')
  if (token) {
    headers.set('Authorization', `Bearer ${token}`)
  }
  const response = await fetch(`${apiBaseUrl}${path}`, {
    ...options,
    headers,
  })

  if (!response.ok) {
    if (response.status === 401) {
      notifyUnauthorized(token)
    }
    throw new Error(await getResponseErrorMessage(response))
  }

  if (response.status === 204) {
    return undefined as T
  }
  return response.json() as Promise<T>
}

export function apiRequest<T>(
  path: string,
  options?: RequestInit,
): Promise<T> {
  return request<T>(path, options)
}

export async function authenticatedApiRequest<T>(
  path: string,
  options?: RequestInit,
): Promise<T> {
  if (!window.sessionStorage.getItem('chatai_access_token')) {
    notifyUnauthorized(null)
    throw new Error('Sessione non valida. Effettua nuovamente l’accesso.')
  }
  return await request<T>(path, options)
}

export async function authenticatedApiBlob(path: string): Promise<Blob> {
  const token = window.sessionStorage.getItem('chatai_access_token')
  if (!token) {
    notifyUnauthorized(null)
    throw new Error('Sessione non valida. Effettua nuovamente l’accesso.')
  }

  const response = await fetch(`${apiBaseUrl}${path}`, {
    headers: { Authorization: `Bearer ${token}` },
  })
  if (!response.ok) {
    if (response.status === 401) {
      notifyUnauthorized(token)
    }
    throw new Error(await getResponseErrorMessage(response))
  }
  return response.blob()
}
