export interface SourceMessage {
  content: string
  created_at: string
}

export interface Memory {
  id: string
  text: string
  reason: string
  valid_from: string
  valid_to: string | null
  source_message: SourceMessage | null
  closed_by_message: SourceMessage | null
  close_reason: string | null
  superseded_by: string | null
}

export interface ChatRequest {
  user_id: string
  session_id: string
  message: string
  memory: boolean
}

export interface ChatResponse {
  response: string
  warnings: string[]
}

export interface MemoryService {
  list(userId: string): Promise<Memory[]>
  chat(request: ChatRequest): Promise<ChatResponse>
  /** Turno de chat con foto: «soy Mario» la registra; «¿quién soy?» la reconoce. */
  chatPhoto(request: ChatRequest, image: File): Promise<ChatResponse>
  reset(userId: string): Promise<void>
}

export function isCurrent(memory: Memory): boolean {
  return memory.valid_to === null
}
