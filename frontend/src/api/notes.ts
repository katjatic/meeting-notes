import type { ActionItem, ExtractRequest, Note } from '../types/notes'
import { request } from './client'

export function extractNotes(body: ExtractRequest): Promise<Note> {
  return request<Note>('/notes/extract', { method: 'POST', body: JSON.stringify(body) })
}

export function listNotes(): Promise<Note[]> {
  return request<Note[]>('/notes')
}

export function deleteActionItem(itemId: number): Promise<void> {
  return request<void>(`/action-items/${itemId}`, { method: 'DELETE' })
}

export function setActionItemDone(itemId: number, done: boolean): Promise<ActionItem> {
  return request<ActionItem>(`/action-items/${itemId}`, {
    method: 'PATCH',
    body: JSON.stringify({ done }),
  })
}
