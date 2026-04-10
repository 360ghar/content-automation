export interface ApiResponse<T = unknown> {
  success: boolean
  data?: T
  error?: ApiError
  meta?: ApiMeta
}

export interface ApiError {
  code: string
  message: string
  details?: Record<string, unknown> | Array<Record<string, unknown>>
  statusCode: number
  requestId?: string
}

export interface ApiMeta {
  page?: number
  limit?: number
  total?: number
  totalPages?: number
  hasMore?: boolean
}

export interface PaginatedResponse<T> {
  items: T[]
  pagination: PaginationInfo
}

export interface PaginationInfo {
  page: number
  limit: number
  total: number
  totalPages: number
  hasMore: boolean
}

export interface ApiListParams {
  page?: number
  limit?: number
  sort?: string
  order?: 'asc' | 'desc'
  search?: string
}

export interface ApiErrorDetail {
  field: string
  message: string
  code: string
}

export interface ValidationErrorResponse {
  success: false
  error: {
    code: 'VALIDATION_ERROR'
    message: string
    details: ApiErrorDetail[]
    statusCode: 400
  }
}

export interface AuthResponse {
  user: import('./models').User
  session: import('./models').Session
}

export interface ProjectResponse {
  project: import('./models').Project
}

export interface ProjectsListResponse {
  projects: import('./models').Project[]
  pagination: PaginationInfo
}

export interface PipelineStatusResponse {
  pipeline: import('./models').Pipeline
  shots: import('./models').Shot[]
  assets: import('./models').Asset[]
  cost: number
  estimatedTime: number
}

export interface ChatStreamResponse {
  type: 'content' | 'message' | 'idea_document' | 'confidence_scores' | 'error' | 'done'
  content?: string
  document?: import('./models').IdeaDocument
  scores?: import('./models').ConfidenceScores
  message?: import('./models').ChatMessage
}

export interface UploadResponse {
  url: string
  thumbnail_url?: string
  metadata: Record<string, unknown>
}

export interface HealthCheckResponse {
  status: 'ok' | 'error'
  version: string
  uptime: number
  timestamp: string
}
