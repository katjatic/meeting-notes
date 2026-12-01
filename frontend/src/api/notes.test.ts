import { afterEach, describe, expect, it, vi } from 'vitest'
import { deleteActionItem } from './notes'

afterEach(() => {
  vi.unstubAllGlobals()
})

describe('deleteActionItem', () => {
  it('sends DELETE to the item and returns nothing', async () => {
    const fetchMock = vi.fn(() => Promise.resolve(new Response(null, { status: 204 })))
    vi.stubGlobal('fetch', fetchMock)

    await expect(deleteActionItem(7)).resolves.toBeUndefined()

    expect(fetchMock).toHaveBeenCalledWith('/action-items/7', expect.objectContaining({ method: 'DELETE' }))
  })

  it('passes on the message of the server when the item does not exist', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn(() =>
        Promise.resolve(
          new Response(JSON.stringify({ detail: 'Action item 7 not found' }), {
            status: 404,
            headers: { 'Content-Type': 'application/json' },
          }),
        ),
      ),
    )

    await expect(deleteActionItem(7)).rejects.toMatchObject({
      message: 'Action item 7 not found',
      status: 404,
    })
  })
})
