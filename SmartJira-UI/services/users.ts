import { useAPI } from '@/composables/useAPI'

export type UserMe = {
  id: number
  username: string
  email: string
}

export type User = {
  id: number
  username: string
  email: string
  users_admin: boolean
}

export type UsersQuery =
  | {
      user_id: number
      email?: never
    }
  | {
      email: string
      user_id?: never
    }

export async function listUsers(): Promise<User[]> {
  const api = useAPI()
  const res = await api.get('/users')
  return res.data as User[]
}

export async function getUserByQuery(params?: UsersQuery): Promise<User[]> {
  const api = useAPI()
  const res = await api.get('/users', {
    params,
  })
  return res.data as User[]
}

export async function createUserAdmin(payload: {
  username?: string
  email?: string
  password?: string
  users_admin?: boolean
}) {
  const api = useAPI()
  const res = await api.post('/users/admin', payload)
  return res.data
}

export async function registerUser(payload: {
  username?: string
  email?: string
  password?: string
}) {
  const api = useAPI()
  const res = await api.post('/users', payload)
  return res.data
}

export async function updateUserByEmail(
  email: string,
  payload: {
    username?: string
    email?: string
    users_admin?: boolean
  },
) {
  const api = useAPI()
  const res = await api.patch(`/users/${encodeURIComponent(email)}`, payload)
  return res.data
}

export async function deleteUserByEmail(email: string) {
  const api = useAPI()
  const res = await api.delete('/users', {
    params: { email },
  })
  return res.data
}

export async function resetUserPassword(userId: number, newPassword: string) {
  const api = useAPI()
  const res = await api.post(`/users/${userId}/reset-password`, {
    new_password: newPassword,
  })
  return res.data
}

export async function requestPasswordReset(email: string) {
  const api = useAPI()
  const res = await api.post('/users/request-password-reset', {
    email: email.trim(),
  })
  return res.data
}

export async function confirmPasswordReset(token: string, newPassword: string) {
  const api = useAPI()
  const res = await api.post('/users/reset-password', {
    token: token.trim().toUpperCase(),
    new_password: newPassword,
  })
  return res.data
}

export async function resetUsername(newUsername: string) {
  const api = useAPI()
  const res = await api.post('/users/reset-username', {
    new_username: newUsername,
  })
  return res.data
}

export async function getMe(): Promise<UserMe> {
  const api = useAPI()
  const res = await api.get('/users/me')
  return res.data as UserMe
}
