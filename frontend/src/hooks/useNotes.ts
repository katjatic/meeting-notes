import { useCallback, useEffect, useState } from 'react'
import { ApiError } from '../api/client'
import { deleteActionItem, listNotes, setActionItemDone } from '../api/notes'
import type { ActionItem, Note } from '../types/notes'

function describe(error: unknown): string {
  return error instanceof ApiError ? error.message : 'Something went wrong. Please try again.'
}

type LoadResult = { notes: Note[]; error: null } | { notes: null; error: string }

async function fetchNotes(): Promise<LoadResult> {
  try {
    return { notes: await listNotes(), error: null }
  } catch (error) {
    return { notes: null, error: describe(error) }
  }
}

export function useNotes() {
  const [notes, setNotes] = useState<Note[]>([])
  const [isLoading, setIsLoading] = useState(true)
  const [loadError, setLoadError] = useState<string | null>(null)

  function applyResult(result: LoadResult) {
    if (result.notes) setNotes(result.notes)
    setLoadError(result.error)
    setIsLoading(false)
  }

  useEffect(() => {
    // `cancelled` stops an answer that arrives after the component is gone (and the first of
    // the two runs in React's strict mode) from touching the state.
    let cancelled = false
    void fetchNotes().then((result) => {
      if (!cancelled) applyResult(result)
    })
    return () => {
      cancelled = true
    }
  }, [])

  const reload = useCallback(async () => {
    setIsLoading(true)
    setLoadError(null)
    applyResult(await fetchNotes())
  }, [])

  // The newest note goes first, like in the list from the server.
  const addNote = useCallback((note: Note) => {
    setNotes((current) => [note, ...current])
  }, [])

  // Throws an ApiError when the server refuses; the list stays as it was.
  const toggleDone = useCallback(async (item: ActionItem) => {
    const updated = await setActionItemDone(item.id, !item.done)
    setNotes((current) =>
      current.map((note) => ({
        ...note,
        action_items: note.action_items.map((existing) =>
          existing.id === updated.id ? updated : existing,
        ),
      })),
    )
  }, [])

  // Throws an ApiError when the server refuses; the list stays as it was. The note with its
  // original text stays on the server even when its last task is deleted.
  const deleteItem = useCallback(async (item: ActionItem) => {
    await deleteActionItem(item.id)
    setNotes((current) =>
      current.map((note) => ({
        ...note,
        action_items: note.action_items.filter((existing) => existing.id !== item.id),
      })),
    )
  }, [])

  return { notes, isLoading, loadError, reload, addNote, toggleDone, deleteItem }
}
