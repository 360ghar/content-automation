export const DISPLAYED_TIME_UPDATE_INTERVAL_MS = 250

export interface DisplayedTimeUpdate {
  lastCommittedAtMs: number
  nowMs: number
  previousTimeSeconds: number
  nextTimeSeconds: number
  durationSeconds: number
}

export function shouldCommitDisplayedTimeUpdate({
  lastCommittedAtMs,
  nowMs,
  previousTimeSeconds,
  nextTimeSeconds,
  durationSeconds,
}: DisplayedTimeUpdate): boolean {
  if (durationSeconds > 0 && nextTimeSeconds >= durationSeconds) {
    return true
  }

  if (Math.abs(nextTimeSeconds - previousTimeSeconds) >= 1) {
    return true
  }

  return (nowMs - lastCommittedAtMs) >= DISPLAYED_TIME_UPDATE_INTERVAL_MS
}

export function getVideoProgressPercent(
  currentTimeSeconds: number,
  durationSeconds: number
): number {
  if (durationSeconds <= 0) {
    return 0
  }

  return Math.min(100, Math.max(0, (currentTimeSeconds / durationSeconds) * 100))
}
