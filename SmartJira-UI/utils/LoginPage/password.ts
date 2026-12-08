export const passwordValidationMessage =
  'Invalid password used. Please ensure required password parameters are met.'

export const isPasswordValid = (value: string) => {
  if (!value) return false
  if (value.length < 8 || value.length > 72) return false
  if (!/[a-z]/.test(value)) return false
  if (!/[A-Z]/.test(value)) return false
  if (!/[!@#$%^&*(),.?":{}|<>]/.test(value)) return false
  return true
}
