/** The grid preview of an image attachment: the server's small copy (?thumb=1), never the full
 *  file, so a message with ten large photos does not download them all to show the cards. The
 *  viewer and Download keep the full URL. Files over 32 MB get no preview (the server reads the
 *  whole file to make the copy). */
export function attachmentPreviewSrc(url: string, a: { type: string; size: number }): string | null {
  if (!a.type.startsWith('image/') || a.size >= 32 * 1024 * 1024) return null
  return `${url}?thumb=1`
}
