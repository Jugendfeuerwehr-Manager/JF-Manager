import { onBeforeUnmount, ref, type Ref } from 'vue'

interface DetectedBarcode { rawValue: string }
interface BarcodeDetectorLike { detect(source: HTMLVideoElement): Promise<DetectedBarcode[]> }
type BarcodeDetectorConstructor = (new (options?: { formats?: string[] }) => BarcodeDetectorLike) & {
  getSupportedFormats?: () => Promise<string[]>
}

const FORMATS = ['qr_code', 'ean_13', 'ean_8', 'code_128', 'code_39', 'upc_a', 'upc_e', 'data_matrix']
const REPEAT_AFTER_MS = 1500

/** The browser's own detector, if it reads the codes we print (Chrome/Edge on Android and desktop). */
async function nativeDetector(): Promise<BarcodeDetectorLike | null> {
  const Native = (globalThis as unknown as { BarcodeDetector?: BarcodeDetectorConstructor }).BarcodeDetector
  if (!Native) return null
  try {
    const formats = (await Native.getSupportedFormats?.()) ?? FORMATS
    const usable = FORMATS.filter(format => formats.includes(format))
    return usable.includes('qr_code') ? new Native({ formats: usable }) : null
  } catch {
    return null
  }
}

/**
 * ZXing compiled to WebAssembly for browsers without a detector (Safari on iPhone
 * and iPad). Loaded only when needed; the .wasm file comes from our own server
 * because the Content-Security-Policy allows no CDN.
 */
async function wasmDetector(): Promise<BarcodeDetectorLike> {
  const [{ BarcodeDetector, prepareZXingModule }, { default: wasmUrl }] = await Promise.all([
    import('barcode-detector/ponyfill'),
    import('zxing-wasm/reader/zxing_reader.wasm?url'),
  ])
  prepareZXingModule({
    overrides: {
      locateFile: (path: string, prefix: string) => (path.endsWith('.wasm') ? wasmUrl : prefix + path),
    },
  })
  return new BarcodeDetector({ formats: FORMATS as never[] }) as unknown as BarcodeDetectorLike
}

export const hasCamera = () => typeof navigator !== 'undefined' && Boolean(navigator.mediaDevices?.getUserMedia)

/**
 * Camera scanning: the browser's BarcodeDetector where it exists, otherwise the
 * bundled WebAssembly reader, so iPhones scan as well. Without a camera the
 * screen falls back to typing or a hardware scanner that types like a keyboard.
 */
export function useBarcodeScanner(video: Ref<HTMLVideoElement | null>, onCode: (code: string) => void) {
  const supported = ref(hasCamera())
  const active = ref(false)
  const error = ref<string | null>(null)
  let stream: MediaStream | null = null
  let timer: ReturnType<typeof setTimeout> | undefined
  let detector: BarcodeDetectorLike | null = null
  let lastCode = ''
  let lastAt = 0

  async function loadDetector() {
    if (detector) return detector
    detector = (await nativeDetector()) ?? (await wasmDetector())
    return detector
  }

  async function start() {
    if (!supported.value || active.value) return
    error.value = null
    try {
      // Camera first: on iOS the permission prompt has to follow the tap directly.
      stream = await navigator.mediaDevices.getUserMedia({ video: { facingMode: { ideal: 'environment' } }, audio: false })
      if (!video.value) return stop()
      video.value.srcObject = stream
      await video.value.play()
      const reader = await loadDetector()
      // Closed while the reader was still loading.
      if (!stream) return
      active.value = true
      const tick = async () => {
        if (!active.value || !video.value) return
        try {
          if (video.value.readyState >= 2) {
            const [hit] = await reader.detect(video.value)
            const now = Date.now()
            if (hit?.rawValue && (hit.rawValue !== lastCode || now - lastAt > REPEAT_AFTER_MS)) {
              lastCode = hit.rawValue
              lastAt = now
              navigator.vibrate?.(40)
              onCode(hit.rawValue)
            }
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
