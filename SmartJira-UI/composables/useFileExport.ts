import { ref, type Ref } from 'vue'
import { getApiErrorMessage } from '~/utils/Universal/api-errors'
import {
  getFilenameFromDisposition,
  triggerDownload,
} from '~/utils/Universal/file-download'

export type ExportType = 'csv' | 'txt' | 'pdf'
type ExportResponse = {
  data: BlobPart
  headers: Record<string, unknown>
}

export function useFileExport(options: {
  request: (type: ExportType) => Promise<ExportResponse | null>
  filename: (type: ExportType) => string
  error?: Ref<string>
  validate?: () => string | undefined
}) {
  const exportLoading = ref({ csv: false, txt: false, pdf: false })
  const error = options.error ?? ref('')

  async function runExport(type: ExportType) {
    if (exportLoading.value[type]) return
    const validationError = options.validate?.()
    if (validationError) {
      error.value = validationError
      return
    }
    exportLoading.value[type] = true
    error.value = ''
    try {
      const response = await options.request(type)
      if (!response) return
      const filename = getFilenameFromDisposition(
        response.headers['content-disposition'],
        options.filename(type),
      )
      const contentType = response.headers['content-type']
      const blob =
        response.data instanceof Blob
          ? response.data
          : new Blob([response.data], {
              type:
                typeof contentType === 'string'
                  ? contentType
                  : 'application/octet-stream',
            })
      triggerDownload(blob, filename)
    } catch (err: unknown) {
      error.value = getApiErrorMessage(
        err,
        `Unable to export ${type.toUpperCase()}.`,
      )
    } finally {
      exportLoading.value[type] = false
    }
  }

  return { exportLoading, error, runExport }
}
