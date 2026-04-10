import { createClient } from '@supabase/supabase-js'

const viteEnv = import.meta.env ?? {}
const supabaseUrl = viteEnv.VITE_SUPABASE_URL
const supabaseAnonKey = viteEnv.VITE_SUPABASE_ANON_KEY

type SupabaseClient = ReturnType<typeof createClient>

function createFallbackSupabaseClient(): SupabaseClient {
  const missingEnvError = () => new Error('Missing VITE_SUPABASE_URL or VITE_SUPABASE_ANON_KEY')

  return {
    auth: {
      signInWithPassword: async () => ({
        data: { user: null, session: null },
        error: missingEnvError(),
      }),
      signUp: async () => ({
        data: { user: null, session: null },
        error: missingEnvError(),
      }),
      signOut: async () => ({ error: null }),
      resetPasswordForEmail: async () => ({ data: {}, error: missingEnvError() }),
      updateUser: async () => ({ data: { user: null }, error: missingEnvError() }),
      resend: async () => ({ data: {}, error: missingEnvError() }),
      getSession: async () => ({ data: { session: null }, error: null }),
      refreshSession: async () => ({
        data: { session: null, user: null },
        error: missingEnvError(),
      }),
      onAuthStateChange: () => ({
        data: {
          subscription: {
            unsubscribe() {},
          },
        },
      }),
    },
  } as unknown as SupabaseClient
}

const isNodeRuntime =
  typeof process !== 'undefined' && typeof process.versions?.node === 'string'

if ((!supabaseUrl || !supabaseAnonKey) && !isNodeRuntime) {
  throw new Error('Missing VITE_SUPABASE_URL or VITE_SUPABASE_ANON_KEY')
}

export const supabase: SupabaseClient =
  supabaseUrl && supabaseAnonKey
    ? createClient(supabaseUrl, supabaseAnonKey)
    : createFallbackSupabaseClient()
