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

  // Keep items from base that exist in incoming (updated), and add new items from incoming.
  // Remove items from base that are not in incoming (deleted from server).
  const merged: T[] = []
  for (const item of base) {
    const updated = incomingMap.get(item.id)
    if (updated) {
      merged.push(updated)
    }
    // Items in base but not in incoming are dropped (deleted on server)
  }

  // Add items that are in incoming but not in base (new items)
  const existingIds = new Set(base.map((item) => item.id))
  for (const item of incoming) {
    if (!existingIds.has(item.id)) {
      merged.push(item)
    }
  }

  return merged
}
