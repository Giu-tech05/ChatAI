import type {
  MemoryCategory,
  MemoryDraftPayload,
  UserMemory,
} from '../types/memory'

export type MemoryDraft = {
  category: MemoryCategory
  title: string
  content: string
  validFrom: string
  expiresAt: string
}

export const MEMORY_CATEGORIES: { value: MemoryCategory; label: string }[] = [
  { value: 'preference', label: 'Preferenza' },
  { value: 'project', label: 'Progetto' },
  { value: 'decision', label: 'Decisione' },
  { value: 'fact', label: 'Informazione' },
]

export function toDateInputValue(value: Date | string): string {
  if (typeof value === 'string') return value.slice(0, 10)
  const year = value.getFullYear()
  const month = String(value.getMonth() + 1).padStart(2, '0')
  const day = String(value.getDate()).padStart(2, '0')
  return `${year}-${month}-${day}`
}

export function createEmptyMemoryDraft(): MemoryDraft {
  const now = new Date()
  const expiration = new Date(now)
  expiration.setDate(expiration.getDate() + 90)
  return {
    category: 'preference',
    title: '',
    content: '',
    validFrom: toDateInputValue(now),
    expiresAt: toDateInputValue(expiration),
  }
}

export function toMemoryPayload(draft: MemoryDraft): MemoryDraftPayload {
  return {
    category: draft.category,
    title: draft.title.trim(),
    content: draft.content.trim(),
    valid_from: new Date(`${draft.validFrom}T00:00:00.000Z`).toISOString(),
    expires_at: new Date(`${draft.expiresAt}T00:00:00.000Z`).toISOString(),
  }
}

export function isMemoryCurrent(memory: UserMemory): boolean {
  const now = Date.now()
  return (
    Date.parse(memory.valid_from) <= now && Date.parse(memory.expires_at) > now
  )
}

export function memoryCategoryLabel(category: MemoryCategory): string {
  return MEMORY_CATEGORIES.find((item) => item.value === category)?.label ?? category
}

export function formatMemoryDate(value: string): string {
  return new Date(value).toLocaleDateString('it-IT')
}
