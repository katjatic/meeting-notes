import '@testing-library/jest-dom/vitest'
import { cleanup } from '@testing-library/react'
import { afterEach, vi } from 'vitest'

// Vitest has no globals here, so Testing Library cannot register its cleanup by itself.
// restoreAllMocks puts back what a test replaced with vi.spyOn (for example the clipboard),
// so a failure set up in one test cannot leak into the next.
afterEach(() => {
  cleanup()
  vi.restoreAllMocks()
  localStorage.clear()
})
