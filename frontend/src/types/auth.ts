export type UserRole =
  | 'user'
  | 'administrator'
  | 'content_manager'
  | 'moderator'

export type AuthUser = {
  id: string
  email: string
  display_name: string
  role: UserRole
  is_active: boolean
  created_at: string
}

export type LoginResponse = {
  access_token: string
  token_type: 'bearer'
  user: AuthUser
}

export type UserProfileUpdate = {
  display_name: string
}

export type UserPasswordChange = {
  current_password: string
  new_password: string
}
