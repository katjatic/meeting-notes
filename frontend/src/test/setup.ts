import '@testing-library/jest-dom/vitest'
import { cleanup } from '@testing-library/react'
import { afterEach } from 'vitest'

// Vitest has no globals here, so Testing Library cannot register its cleanup by itself.
afterEach(() => {
  cleanup()
  localStorage.clear()
})
