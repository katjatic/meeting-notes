// Returns true if the text was copied. The clipboard API only exists in secure contexts
// (https or localhost) and the browser may refuse, so the caller must handle false.
export async function copyText(text: string): Promise<boolean> {
  try {
    await navigator.clipboard.writeText(text)
    return true
  } catch {
    return false
  }
}
