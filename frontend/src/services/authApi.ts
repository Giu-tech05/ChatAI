import { authenticatedApiRequest } from './apiClient'
import type {
  AuthUser,
  LoginResponse,
  UserPasswordChange,
  UserProfileUpdate,
} from '../types/auth'

const apiBaseUrl = (
  import.meta.env.VITE_API_BASE_URL ?? 'http://localhost:8000/api/v1'
).replace(/\/+$/, '')

async function request<T>(path: string, body?: unknown): Promise<T> {
  const response = await fetch(`${apiBaseUrl}${path}`, {
    method: body === undefined ? 'GET' : 'POST',
    headers: body === undefined ? {} : { 'Content-Type': 'application/json' },
    body: body === undefined ? undefined : JSON.stringify(body),
  })
  if (!response.ok) {
    let message = `La richiesta non è riuscita (${response.status}).`
    try {
      const result: { detail?: unknown } = await response.json()
      if (typeof result.detail === 'string') {
        message = result.detail
      }
    } catch {
      if (response.statusText) {
        message = response.statusText
      }
    }
    throw new Error(message)
  }
  return response.json() as Promise<T>
}

export function register(
  email: string,
  displayName: string,
  password: string,
): Promise<AuthUser> {
  return request<AuthUser>('/auth/register', {
    email,
    display_name: displayName,
    password,
  })
}

export function login(email: string, password: string): Promise<LoginResponse> {
  return request<LoginResponse>('/auth/login', { email, password })
}

export function getCurrentUser(token: string): Promise<AuthUser> {
  return fetch(`${apiBaseUrl}/auth/me`, {
    headers: { Authorization: `Bearer ${token}` },
  }).then(async (response) => {
    if (!response.ok) {
      throw new Error('Sessione non valida o scaduta.')
    }
    return (await response.json()) as AuthUser
  })
}

export function updateCurrentUser(
  data: UserProfileUpdate,
): Promise<AuthUser> {
  return authenticatedApiRequest<AuthUser>('/auth/me', {
    method: 'PATCH',
    body: JSON.stringify(data),
  })
}

export function changeCurrentUserPassword(
  data: UserPasswordChange,
): Promise<void> {
  return authenticatedApiRequest<void>('/auth/me/password', {
    method: 'PUT',
    body: JSON.stringify(data),
  })
}
