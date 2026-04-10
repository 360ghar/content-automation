export type BadgeVariant = 'default' | 'success' | 'warning' | 'error' | 'info'

const STATUS_TO_VARIANT: Record<string, BadgeVariant> = {
  completed: 'success',
  complete: 'success',
  passed: 'success',
  approved: 'success',
  active: 'success',
  paid: 'success',
  generating: 'info',
  in_progress: 'info',
  running: 'info',
  processing: 'info',
  pending: 'info',
  trialing: 'info',
  checkpoint: 'warning',
  paused: 'warning',
  pending_approval: 'warning',
  past_due: 'warning',
  regenerating: 'warning',
  failed: 'error',
  rejected: 'error',
  cancelled: 'error',
  void: 'error',
}

export function statusVariant(status: string | undefined | null): BadgeVariant {
  return STATUS_TO_VARIANT[status || ''] || 'default'
}
