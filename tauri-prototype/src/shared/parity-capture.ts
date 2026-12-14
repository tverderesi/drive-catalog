import { invoke } from '@tauri-apps/api/core'

// Used only by the dedicated fixture capture build. No writer or data is exposed.
export function markNativeFrameWhenReady() {
  const observation = new MutationObserver(() => {
    const covers = document.querySelector('[data-catalog-populated]')
    if (!covers) return
    observation.disconnect()
    const artwork = Array.from(covers.querySelectorAll('img'), image => image.decode())
    void Promise.all([document.fonts.ready, ...artwork]).then(() => {
      requestAnimationFrame(() => requestAnimationFrame(() => {
        void invoke('parity_visual_ready')
      }))
    })
  })
  observation.observe(document.getElementById('root')!, { childList: true, subtree: true })
}
