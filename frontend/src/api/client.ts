import type { ErrorResponse } from '../types/notes'

// Messages shown for statuses where the server gives no useful text.
const GENERIC_ERROR_MESSAGE = 'Something went wrong. Please try again.'
const UNREACHABLE_MESSAGE = 'Cannot reach the server. Is the backend running?'

export class ApiError extends Error {
  readonly status: number | null

  constructor(message: string, status: number | null) {
    super(message)
    this.name = 'ApiError'
    this.status = status
  }
}

// The backend always answers errors with {"detail": "<readable message>"}.
async function readErrorMessage(response: Response): Promise<string> {
  try {
    const body = (await response.json()) as Partial<ErrorResponse>
    if (typeof body.detail === 'string' && body.detail.length > 0) {
      return body.detail
    }
  } catch {
    // The body was not JSON (for example an error page of a proxy): use the generic message.
  }
  return GENERIC_ERROR_MESSAGE
}

export async function request<T>(path: string, init?: RequestInit): Promise<T> {
  let response: Response
  try {
    response = await fetch(path, {
      ...init,
      headers: { 'Content-Type': 'application/json', ...init?.headers },
    })
  } catch {
    throw new ApiError(UNREACHABLE_MESSAGE, null)
  }

  if (!response.ok) {
    throw new ApiError(await readErrorMessage(response), response.status)
  }
  // 204 No Content (a successful delete) has no body to read.
  if (response.status === 204) return undefined as T
  return (await response.json()) as T
}
