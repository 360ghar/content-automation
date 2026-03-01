export interface Identifiable {
  id: string
}

export function upsertById<T extends Identifiable>(items: T[], nextItem: T): T[] {
  const index = items.findIndex((item) => item.id === nextItem.id)
  if (index === -1) {
    return [nextItem, ...items]
  }

  const next = [...items]
  next[index] = nextItem
  return next
}

export function removeById<T extends Identifiable>(items: T[], id: string): T[] {
  return items.filter((item) => item.id !== id)
}

export function mergeById<T extends Identifiable>(base: T[], incoming: T[]): T[] {
  if (incoming.length === 0) return base

  const incomingMap = new Map(incoming.map((item) => [item.id, item]))
  const merged = base.map((item) => incomingMap.get(item.id) || item)
  const existingIds = new Set(base.map((item) => item.id))

  for (const item of incoming) {
    if (!existingIds.has(item.id)) {
      merged.push(item)
    }
  }

  return merged
}
