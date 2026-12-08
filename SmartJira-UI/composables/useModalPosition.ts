import { computed, ref, watch, type CSSProperties, type Ref } from 'vue'

// Open centered using the dialog's default layout, then anchor before expansion.
export const useModalPosition = (
  open: Ref<boolean>,
  dialogCard: Readonly<Ref<{ $el: HTMLElement } | null>>,
) => {
  const dialogTop = ref<number | null>(null)
  const dialogContentStyle = computed<CSSProperties>(() =>
    dialogTop.value === null
      ? {}
      : {
          top: `${dialogTop.value}px`,
          marginTop: '0',
          maxHeight: `calc(100% - ${dialogTop.value}px - 24px)`,
        },
  )

  const anchorDialog = () => {
    if (dialogCard.value && dialogTop.value === null) {
      // Capture the centered position before the content changes height.
      dialogTop.value = dialogCard.value.$el.getBoundingClientRect().top
    }
  }

  watch(open, (isOpen) => {
    if (!isOpen) dialogTop.value = null
  })

  return { dialogContentStyle, anchorDialog }
}
