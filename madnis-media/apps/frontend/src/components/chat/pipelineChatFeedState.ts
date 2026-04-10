interface PipelineChatScrollEntry {
  id: string
  content: string
  isStreaming: boolean
  timestamp: string
}

export function buildPipelineChatScrollKey(entries: PipelineChatScrollEntry[]): string {
  return entries
    .map(
      (entry) =>
        `${entry.id}:${entry.content.length}:${entry.isStreaming ? 1 : 0}:${entry.timestamp}`
    )
    .join('|')
}
