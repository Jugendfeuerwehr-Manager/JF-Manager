import { onBeforeUnmount, ref, type Ref } from 'vue'

interface DetectedBarcode { rawValue: string }
interface BarcodeDetectorLike { detect(source: HTMLVideoElement): Promise<DetectedBarcode[]> }
type BarcodeDetectorConstructor = new (options?: { formats?: string[] }) => BarcodeDetectorLike

const FORMATS = ['qr_code', 'ean_13', 'ean_8', 'code_128', 'code_39', 'upc_a', 'upc_e', 'data_matrix']
const REPEAT_AFTER_MS = 1500

/**
 * Camera scanning with the browser's own BarcodeDetector (Chrome/Edge on Android
 * and desktop). Where it is missing (e.g. Safari), `supported` stays false and
 * the screen falls back to typing or a hardware scanner that types like a keyboard.
 */
export function useBarcodeScanner(video: Ref<HTMLVideoElement | null>, onCode: (code: string) => void) {
  const Detector = (globalThis as unknown as { BarcodeDetector?: BarcodeDetectorConstructor }).BarcodeDetector
  const supported = ref(Boolean(Detector) && Boolean(navigator.mediaDevices?.getUserMedia))
  const active = ref(false)
  const error = ref<string | null>(null)
  let stream: MediaStream | null = null
  let timer: ReturnType<typeof setTimeout> | undefined
  let lastCode = ''
  let lastAt = 0

  async function start() {
    if (!supported.value || !Detector || active.value) return
    error.value = null
    try {
      stream = await navigator.mediaDevices.getUserMedia({ video: { facingMode: 'environment' }, audio: false })
      if (!video.value) return stop()
      video.value.srcObject = stream
      await video.value.play()
      active.value = true
      const detector = new Detector({ formats: FORMATS })
      const tick = async () => {
        if (!active.value || !video.value) return
        try {
          const [hit] = await detector.detect(video.value)
          const now = Date.now()
          if (hit?.rawValue && (hit.rawValue !== lastCode || now - lastAt > REPEAT_AFTER_MS)) {
            lastCode = hit.rawValue
            lastAt = now
            navigator.vibrate?.(40)
            onCode(hit.rawValue)
          }
        } catch {
          // A single failed frame is not an error worth showing.
        }
        timer = setTimeout(tick, 250)
      }
      void tick()
    } catch {
      error.value = 'Die Kamera ist nicht verfügbar. Bitte den Zugriff erlauben oder den Code eintippen.'
      stop()
    }
  }

  function stop() {
    active.value = false
    clearTimeout(timer)
    stream?.getTracks().forEach(track => track.stop())
    stream = null
    if (video.value) video.value.srcObject = null
  }

  async function setTorch(on: boolean) {
    const track = stream?.getVideoTracks()[0]
    try {
      await track?.applyConstraints({ advanced: [{ torch: on } as MediaTrackConstraintSet] })
    } catch {
      error.value = 'Die Taschenlampe wird von diesem Gerät nicht unterstützt.'
    }
  }

  onBeforeUnmount(stop)
  return { supported, active, error, start, stop, setTorch }
}
