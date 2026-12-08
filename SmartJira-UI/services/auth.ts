import { useAPI } from '@/composables/useAPI'

export type LoginResponse = {
  access_token: string
  refresh_token: string
  token_type: 'bearer' | string
}

export async function refreshSession(
  refreshToken: string,
): Promise<LoginResponse> {
  const api = useAPI()
  const res = await api.post('/users/refresh', { refresh_token: refreshToken })
  return res.data as LoginResponse
}

export async function loginUser(
  identifier: string,
  password: string,
): Promise<LoginResponse> {
  const api = useAPI()
  const form = new URLSearchParams()
  form.append('username', identifier)
  form.append('password', password)

  const res = await api.post('/users/login', form, {
    headers: {
      'Content-Type': 'application/x-www-form-urlencoded',
    },
  })
  return res.data as LoginResponse
}
