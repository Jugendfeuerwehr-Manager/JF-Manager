/** Base64 data URL (as canvas and FileReader return it) as a file for an upload. */
export function dataUrlToBlob(dataUrl: string): Blob {
  const [head = '', content = ''] = dataUrl.split(',')
  const bytes = Uint8Array.from(atob(content), (char) => char.charCodeAt(0))
  return new Blob([bytes], { type: head.slice('data:'.length).split(';')[0] })
}
