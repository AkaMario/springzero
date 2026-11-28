import type { Memory, MemoryService, SourceMessage } from './memory'

const demoPrefix = 'sprint-zero-v2-demo:'

function sample(): Memory[] {
  return [
    { id: '2', text: 'El equipo trabaja en un proyecto de reciclaje.', reason: 'Información durable nueva.', valid_from: '2026-11-27T15:00:00Z', valid_to: null, source_message: { content: 'Estamos trabajando en un proyecto de reciclaje.', created_at: '2026-11-27T15:00:00Z' }, closed_by_message: null, close_reason: null, superseded_by: null },
    { id: '3', text: 'El presupuesto del proyecto es de 12 millones.', reason: 'Reemplaza la cifra anterior.', valid_from: '2026-11-28T15:00:00Z', valid_to: null, source_message: { content: 'El presupuesto subió a 12 millones.', created_at: '2026-11-28T15:00:00Z' }, closed_by_message: null, close_reason: null, superseded_by: null },
    { id: '1', text: 'El presupuesto del proyecto es de 10 millones.', reason: 'Información durable nueva.', valid_from: '2026-11-26T15:00:00Z', valid_to: '2026-11-28T15:00:00Z', source_message: { content: 'El presupuesto es de 10 millones.', created_at: '2026-11-26T15:00:00Z' }, closed_by_message: { content: 'El presupuesto subió a 12 millones.', created_at: '2026-11-28T15:00:00Z' }, close_reason: 'La cifra cambió.', superseded_by: '3' },
  ]
}

function record(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null && !Array.isArray(value)
}

function parseId(value: unknown): string {
  if (typeof value === 'string' && /^(0|[1-9]\d*)$/.test(value)) return value
  if (typeof value === 'number' && Number.isSafeInteger(value) && value >= 0) return String(value)
  throw new Error('Identificador inválido o fuera del rango seguro; el backend debe enviar BIGINT como texto.')
}

function parseSource(value: unknown): SourceMessage | null {
  if (value === null) return null
  if (!record(value) || typeof value.content !== 'string' || typeof value.created_at !== 'string' || Number.isNaN(Date.parse(value.created_at))) {
    throw new Error('El mensaje de origen o cierre no tiene un formato válido.')
  }
  return { content: value.content, created_at: value.created_at }
}

function parseMemory(value: unknown, format: 'demo' | 'api'): Memory {
  if (!record(value) || typeof value.text !== 'string' || typeof value.reason !== 'string' ||
    typeof value.valid_from !== 'string' || Number.isNaN(Date.parse(value.valid_from)) ||
    !(value.valid_to === null || (typeof value.valid_to === 'string' && !Number.isNaN(Date.parse(value.valid_to)))) ||
    !(value.close_reason === null || typeof value.close_reason === 'string')) {
    throw new Error('La respuesta de memorias no coincide con el contrato.')
  }
  const source = parseSource(format === 'api' ? value.source : value.source_message)
  if (format === 'api' && source === null) throw new Error('La memoria no incluye el mensaje de origen requerido.')
  return {
    id: parseId(value.id), text: value.text, reason: value.reason, valid_from: value.valid_from, valid_to: value.valid_to,
    source_message: source, closed_by_message: parseSource(format === 'api' ? value.closed_by : value.closed_by_message),
    close_reason: value.close_reason, superseded_by: value.superseded_by === null ? null : parseId(value.superseded_by),
  }
}

export const demoService: MemoryService = {
  async list(userId) {
    const key = demoPrefix + encodeURIComponent(userId)
    const raw = localStorage.getItem(key)
    if (raw === null) {
      const memories = sample()
      localStorage.setItem(key, JSON.stringify(memories))
      return memories
    }
    const parsed: unknown = JSON.parse(raw)
    if (!Array.isArray(parsed)) throw new Error('Los datos demo guardados no tienen un formato válido.')
    return parsed.map((memory) => parseMemory(memory, 'demo'))
  },
  async chat(request) {
    return {
      response: request.memory
        ? 'Demostración visual: no hay un agente conectado. Este mensaje no crea ni modifica recuerdos.'
        : 'Demostración visual: no hay un agente sin memoria conectado. No se generó una respuesta real.',
      warnings: ['La respuesta es ilustrativa y no proviene de un agente real.'],
    }
  },
  async chatPhoto() {
    return {
      response: 'Demostración visual: sin backend no se registran ni reconocen personas.',
      warnings: ['Conecta el backend para usar fotos en el chat.'],
    }
  },
  async reset(userId) {
    localStorage.setItem(demoPrefix + encodeURIComponent(userId), JSON.stringify([]))
  },
}

async function errorDetail(response: Response): Promise<string> {
  let detail = ''
  try {
    const body: unknown = await response.json()
    if (record(body) && typeof body.detail === 'string') detail = ` ${body.detail}`
  } catch { /* sin cuerpo JSON */ }
  return `El servicio respondió con error ${response.status}.${detail}`
}

export function createApiService(baseUrl: string): MemoryService {
  const base = baseUrl.replace(/\/+$/, '')
  async function request(path: string, init?: RequestInit, expectedStatus?: number): Promise<unknown> {
    const response = await fetch(`${base}${path}`, init)
    if (!response.ok) throw new Error(await errorDetail(response))
    if (expectedStatus !== undefined && response.status !== expectedStatus) throw new Error(`El servicio respondió con estado ${response.status}; se esperaba ${expectedStatus}.`)
    if (response.status === 204) return null
    const content = await response.text()
    if (!content) return null
    try { return JSON.parse(content) as unknown } catch { throw new Error('El servicio devolvió JSON inválido.') }
  }
  return {
    async list(userId) {
      const data = await request(`/memories?user_id=${encodeURIComponent(userId)}`)
      if (!Array.isArray(data)) {
        throw new Error('La respuesta de memorias no coincide con el contrato.')
      }
      return data.map((memory) => parseMemory(memory, 'api'))
    },
    async chat(input) {
      const data = await request('/chat', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(input) })
      if (!record(data) || typeof data.reply !== 'string') {
        throw new Error('La respuesta del chat no coincide con el contrato.')
      }
      return { response: data.reply, warnings: [] }
    },
    async chatPhoto(input, image) {
      const form = new FormData()
      form.append('user_id', input.user_id)
      form.append('session_id', input.session_id)
      form.append('message', input.message)
      form.append('memory', String(input.memory))
      form.append('image', image)
      const data = await request('/chat/photo', { method: 'POST', body: form })
      if (!record(data) || typeof data.reply !== 'string') throw new Error('La respuesta del chat con foto no coincide con el contrato.')
      return { response: data.reply, warnings: [] }
    },
    async reset(userId) {
      await request(`/memories?user_id=${encodeURIComponent(userId)}`, { method: 'DELETE' }, 204)
    },
  }
}

export const configuredUrl = import.meta.env?.VITE_API_BASE_URL?.trim()
export const isDemo = !configuredUrl
export const memoryService = configuredUrl ? createApiService(configuredUrl) : demoService

export function createHealthCheck(baseUrl: string) {
  const base = baseUrl.replace(/\/+$/, '')
  return async () => {
    const response = await fetch(`${base}/health`, { signal: AbortSignal.timeout(5000) })
    if (!response.ok) throw new Error(`El servicio de salud respondió con error ${response.status}.`)
    const data: unknown = await response.json()
    if (!record(data) || data.status !== 'ok') throw new Error('El servicio de salud devolvió una respuesta inesperada.')
  }
}

export const checkHealth = configuredUrl ? createHealthCheck(configuredUrl) : null
