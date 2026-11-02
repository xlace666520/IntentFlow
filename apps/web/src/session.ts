// Keep unfinished work in this browser tab; never store project credentials.
export function readSession<T>(key: string): T | null {
  try { return JSON.parse(sessionStorage.getItem(`intentflow:${key}`) || 'null') }
  catch { return null }
}
export function writeSession(key: string, value: unknown): boolean {
  try { sessionStorage.setItem(`intentflow:${key}`, JSON.stringify(value)); return true }
  catch { return false }
}
export function removeSession(key: string) {
  try { sessionStorage.removeItem(`intentflow:${key}`) } catch { /* Storage may be disabled. */ }
}

export function removeProjectSession(projectId: string) {
  try {
    const keys = Object.keys(sessionStorage)
    for (const key of keys) {
      if (key.startsWith('intentflow:') && key.split(':').includes(projectId)) {
        sessionStorage.removeItem(key)
      }
    }
    if (readSession<{projectId: string}>('location')?.projectId === projectId) removeSession('location')
  } catch { /* Storage may be disabled. */ }
}
