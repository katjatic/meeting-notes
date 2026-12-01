import { afterEach, describe, expect, it, vi } from 'vitest'
import { ApiError, request } from './client'

function stubFetch(response: Response | Error) {
  const fetchMock = vi.fn(() =>
    response instanceof Error ? Promise.reject(response) : Promise.resolve(response),
  )
  vi.stubGlobal('fetch', fetchMock)
  return fetchMock
}

function jsonResponse(body: unknown, status = 200) {
  return new Response(JSON.stringify(body), {
    status,
    headers: { 'Content-Type': 'application/json' },
  })
}

afterEach(() => {
  vi.unstubAllGlobals()
})

describe('request', () => {
  it('returns the parsed JSON of a successful response', async () => {
    stubFetch(jsonResponse([{ id: 1 }]))

    await expect(request('/notes')).resolves.toEqual([{ id: 1 }])
  })

  it('returns nothing for a response without a body (204)', async () => {
    stubFetch(new Response(null, { status: 204 }))

    await expect(request('/action-items/1', { method: 'DELETE' })).resolves.toBeUndefined()
  })

  it('sends the body with a JSON content type', async () => {
    const fetchMock = stubFetch(jsonResponse({}))

    await request('/notes/extract', { method: 'POST', body: '{"text":"x"}' })

    expect(fetchMock).toHaveBeenCalledWith('/notes/extract', {
      method: 'POST',
      body: '{"text":"x"}',
      headers: { 'Content-Type': 'application/json' },
    })
  })

  it.each([422, 502, 504, 500])('uses the message of the server for status %i', async (status) => {
    stubFetch(jsonResponse({ detail: 'The language model is unavailable.' }, status))

    await expect(request('/notes')).rejects.toMatchObject({
      name: 'ApiError',
      message: 'The language model is unavailable.',
      status,
    })
  })

  it('falls back to a generic message when the error body is not JSON', async () => {
    stubFetch(new Response('<html>Bad gateway</html>', { status: 502 }))

    await expect(request('/notes')).rejects.toMatchObject({
      message: 'Something went wrong. Please try again.',
      status: 502,
    })
  })

  it('falls back to a generic message when the detail is missing or empty', async () => {
    stubFetch(jsonResponse({ detail: '' }, 500))

    await expect(request('/notes')).rejects.toMatchObject({
      message: 'Something went wrong. Please try again.',
    })
  })

  it('explains that the backend is not reachable when the network fails', async () => {
    stubFetch(new TypeError('Failed to fetch'))

    const error = await request('/notes').catch((caught: unknown) => caught)

    expect(error).toBeInstanceOf(ApiError)
    expect(error).toMatchObject({ status: null })
    expect((error as ApiError).message).toMatch(/cannot reach the server/i)
  })
})
