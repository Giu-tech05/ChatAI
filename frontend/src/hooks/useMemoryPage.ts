import { useEffect, useState, type FormEvent } from 'react'
import {
  acceptMemorySuggestion,
  createUserMemory,
  deleteUserMemory,
  listUserMemories,
  suggestConversationMemories,
  updateUserMemory,
} from '../services/memoryApi'
import type {
  MemorySuggestion,
  UserMemory,
} from '../types/memory'
import { getErrorMessage } from '../utils/errors'
import {
  createEmptyMemoryDraft,
  toDateInputValue,
  toMemoryPayload,
  type MemoryDraft,
} from '../utils/memory'

type PendingSuggestion = {
  conversationId: string
  suggestion: MemorySuggestion
}

export function useMemoryPage(conversationId: string | null) {
  const [memories, setMemories] = useState<UserMemory[]>([])
  const [suggestions, setSuggestions] = useState<MemorySuggestion[]>([])
  const [suggestionConversationId, setSuggestionConversationId] = useState<
    string | null
  >(null)
  const [draft, setDraft] = useState<MemoryDraft>(createEmptyMemoryDraft)
  const [editingMemoryId, setEditingMemoryId] = useState<string | null>(null)
  const [pendingSuggestion, setPendingSuggestion] =
    useState<PendingSuggestion | null>(null)
  const [isLoading, setIsLoading] = useState(true)
  const [isSuggesting, setIsSuggesting] = useState(false)
  const [isSaving, setIsSaving] = useState(false)
  const [deletingMemoryId, setDeletingMemoryId] = useState<string | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [notice, setNotice] = useState<string | null>(null)

  useEffect(() => {
    let isCurrent = true
    listUserMemories()
      .then((result) => {
        if (isCurrent) setMemories(result)
      })
      .catch((loadError: unknown) => {
        if (isCurrent) setError(getErrorMessage(loadError))
      })
      .finally(() => {
        if (isCurrent) setIsLoading(false)
      })
    return () => {
      isCurrent = false
    }
  }, [])

  async function handleSuggest() {
    if (!conversationId) return

    setIsSuggesting(true)
    setError(null)
    setNotice(null)
    try {
      const result = await suggestConversationMemories(conversationId)
      setSuggestions(result)
      setSuggestionConversationId(conversationId)
      setPendingSuggestion(null)
      setNotice(
        result.length
          ? 'Controlla le proposte: nessuna viene salvata senza la tua conferma.'
          : 'Non sono emerse memorie durevoli da proporre.',
      )
    } catch (suggestionError) {
      setError(getErrorMessage(suggestionError))
    } finally {
      setIsSuggesting(false)
    }
  }

  function reviewSuggestion(suggestion: MemorySuggestion) {
    setEditingMemoryId(null)
    setPendingSuggestion({
      conversationId: suggestionConversationId ?? conversationId ?? '',
      suggestion,
    })
    setDraft({
      category: suggestion.category,
      title: suggestion.title,
      content: suggestion.content,
      validFrom: toDateInputValue(new Date()),
      expiresAt: toDateInputValue(
        new Date(Date.now() + 90 * 24 * 60 * 60 * 1000),
      ),
    })
    setError(null)
    setNotice(null)
  }

  function editMemory(memory: UserMemory) {
    setEditingMemoryId(memory.id)
    setPendingSuggestion(null)
    setDraft({
      category: memory.category,
      title: memory.title,
      content: memory.content,
      validFrom: toDateInputValue(memory.valid_from),
      expiresAt: toDateInputValue(memory.expires_at),
    })
    setError(null)
    setNotice(null)
  }

  function resetEditor() {
    setDraft(createEmptyMemoryDraft())
    setEditingMemoryId(null)
    setPendingSuggestion(null)
  }

  async function handleSave(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const payload = toMemoryPayload(draft)
    setIsSaving(true)
    setError(null)
    setNotice(null)
    try {
      let saved: UserMemory
      if (editingMemoryId) {
        saved = await updateUserMemory(editingMemoryId, payload)
        setMemories((current) =>
          current.map((memory) => (memory.id === saved.id ? saved : memory)),
        )
        setNotice('Memoria aggiornata.')
      } else if (pendingSuggestion) {
        if (!pendingSuggestion.conversationId) {
          throw new Error('La conversazione di origine non è più disponibile.')
        }
        saved = await acceptMemorySuggestion(
          pendingSuggestion.conversationId,
          pendingSuggestion.suggestion,
          payload,
        )
        setMemories((current) => [saved, ...current])
        setSuggestions((current) =>
          current.filter(
            (suggestion) =>
              suggestion.source_message_id !==
                pendingSuggestion.suggestion.source_message_id ||
              suggestion.title !== pendingSuggestion.suggestion.title ||
              suggestion.content !== pendingSuggestion.suggestion.content,
          ),
        )
        setNotice('Memoria salvata e attiva secondo le date impostate.')
      } else {
        saved = await createUserMemory(payload)
        setMemories((current) => [saved, ...current])
        setNotice('Memoria creata.')
      }
      resetEditor()
    } catch (saveError) {
      setError(getErrorMessage(saveError))
    } finally {
      setIsSaving(false)
    }
  }

  async function handleDelete(memory: UserMemory) {
    if (!window.confirm(`Eliminare la memoria "${memory.title}"?`)) return

    setDeletingMemoryId(memory.id)
    setError(null)
    setNotice(null)
    try {
      await deleteUserMemory(memory.id)
      setMemories((current) =>
        current.filter((item) => item.id !== memory.id),
      )
      if (editingMemoryId === memory.id) resetEditor()
      setNotice('Memoria eliminata.')
    } catch (deleteError) {
      setError(getErrorMessage(deleteError))
    } finally {
      setDeletingMemoryId(null)
    }
  }

  return {
    memories,
    suggestions,
    suggestionConversationId,
    draft,
    setDraft,
    editingMemoryId,
    pendingSuggestion,
    isLoading,
    isSuggesting,
    isSaving,
    deletingMemoryId,
    error,
    notice,
    handleSuggest,
    reviewSuggestion,
    editMemory,
    resetEditor,
    handleSave,
    handleDelete,
  }
}
