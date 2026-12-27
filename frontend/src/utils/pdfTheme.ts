/**
 * Organisation branding and download for generated PDFs, as the app shows it: the colour
 * currently applied, the organisation logo, or the product mark when there is none.
 */
import type { TDocumentDefinitions } from 'pdfmake/interfaces'
import { currentBrandColor } from '@/theme/applyBrand'
import { BRAND_MARK_SVG } from '@/theme/brandMark'
import type { PublicBranding } from '@/types/settings'
import { downloadBlob } from '@/utils/downloadBlob'
import { mediaBlob } from '@/utils/privateMedia'

/** PNG/JPEG data URL or SVG markup. */
export type PdfLogo = { image: string } | { svg: string }

export interface PdfTheme {
  /** Base colour (#rrggbb) as chosen in the settings; print shades are derived from it. */
  brandColor: string
  orgName: string
  logo: PdfLogo | null
}

/**
 * Loads an image as a data URL pdfmake can embed. pdfmake only reads PNG and
 * JPEG, so other formats (SVG logos, WebP photos) are redrawn as PNG.
 */
export async function loadPdfImage(src: string): Promise<string | null> {
  try {
    const blob = await mediaBlob(src)
    if (blob.type === 'image/png' || blob.type === 'image/jpeg') {
      return await new Promise((resolve) => {
        const reader = new FileReader()
        reader.onload = () => resolve(reader.result as string)
        reader.onerror = () => resolve(null)
        reader.readAsDataURL(blob)
      })
    }
    const url = URL.createObjectURL(blob)
    try {
      const img = new Image()
      img.src = url
      await img.decode()
      // Upscale small vector logos so they stay sharp in print.
      const scale = Math.max(1, 400 / (img.naturalWidth || 400))
      const canvas = document.createElement('canvas')
      canvas.width = Math.round((img.naturalWidth || 400) * scale)
      canvas.height = Math.round((img.naturalHeight || 400) * scale)
      canvas.getContext('2d')?.drawImage(img, 0, 0, canvas.width, canvas.height)
      return canvas.toDataURL('image/png')
    } finally {
      URL.revokeObjectURL(url)
    }
  } catch {
    return null
  }
}

export async function loadPdfTheme(branding: PublicBranding | null): Promise<PdfTheme> {
  const logo = branding?.logo_url ? await loadPdfImage(branding.logo_url) : null
  return {
    brandColor: currentBrandColor(),
    orgName: branding?.title ?? '',
    logo: logo ? { image: logo } : { svg: BRAND_MARK_SVG },
  }
}

/** pdfmake and its fonts are large, so they load only when somebody asks for a file. */
export async function createPdfBlob(definition: TDocumentDefinitions): Promise<Blob> {
  const [{ default: pdfMake }, { default: pdfFonts }] = await Promise.all([
    import('pdfmake/build/pdfmake'),
    import('pdfmake/build/vfs_fonts'),
  ])
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  const pdfMakeTyped = pdfMake as any
  pdfMakeTyped.addVirtualFileSystem(pdfFonts)
  return (await pdfMakeTyped.createPdf(definition).getBlob()) as Blob
}

export async function downloadPdfDocument(definition: TDocumentDefinitions, filename: string): Promise<void> {
  downloadBlob(await createPdfBlob(definition), filename)
}
