export function getFilenameFromDisposition(
  disposition: unknown,
  fallback: string,
) {
  if (typeof disposition !== 'string') return fallback
  const match = /filename\*=UTF-8''([^;]+)|filename=\"?([^\";]+)\"?/i.exec(
    disposition,
  )
  const filename = match?.[1] || match?.[2] || ''
  try {
    return decodeURIComponent(filename) || fallback
  } catch {
    return filename || fallback
  }
}

export function triggerDownload(blob: Blob, filename: string) {
  const url = window.URL.createObjectURL(blob)
  const link = document.createElement('a')
  link.href = url
  link.download = filename
  document.body.appendChild(link)
  try {
    link.click()
  } finally {
    link.remove()
    window.setTimeout(() => window.URL.revokeObjectURL(url), 1000)
  }
}
