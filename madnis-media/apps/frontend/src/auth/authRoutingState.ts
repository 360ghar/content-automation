interface SessionTokenLike {
  access_token?: unknown
}

interface AuthBootstrapInput {
  hasToken: boolean
  isLoading: boolean
  isResolved: boolean
}

interface VerificationEmailInput {
  pendingVerificationEmail: string | null | undefined
  routeStateEmail: unknown
}

function normalizeEmail(value: unknown): string {
  if (typeof value !== 'string') {
    return ''
  }
  return value.trim()
}

export function hasSessionToken(session: SessionTokenLike | null | undefined): boolean {
  return typeof session?.access_token === 'string' && session.access_token.length > 0
}

export function shouldShowAuthBootstrapLoader({
  hasToken,
  isLoading,
  isResolved,
}: AuthBootstrapInput): boolean {
  if (!hasToken) {
    return false
  }
  return isLoading || !isResolved
}

export function resolveVerificationEmail({
  pendingVerificationEmail,
  routeStateEmail,
}: VerificationEmailInput): string {
  const pendingEmail = normalizeEmail(pendingVerificationEmail)
  if (pendingEmail) {
    return pendingEmail
  }

  return normalizeEmail(routeStateEmail)
}
