import type { Memory, MemoryService, SourceMessage } from './memory'

const demoPrefix = 'sprint-zero-v2-demo:'

function sample(): Memory[] {
  return [
    { id: '2', text: 'El equipo trabaja en un proyecto de reciclaje.', reason: 'Información durable nueva.', valid_from: '2026-11-27T15:00:00Z', valid_to: null, source_message: { id: '2', content: 'Estamos trabajando en un proyecto de reciclaje.', created_at: '2026-11-27T15:00:00Z' }, closed_by_message: null, close_reason: null, superseded_by: null },
    { id: '3', text: 'El presupuesto del proyecto es de 12 millones.', reason: 'Reemplaza la cifra anterior.', valid_from: '2026-11-28T15:00:00Z', valid_to: null, source_message: { id: '3', content: 'El presupuesto subió a 12 millones.', created_at: '2026-11-28T15:00:00Z' }, closed_by_message: null, close_reason: null, superseded_by: null },
    { id: '1', text: 'El presupuesto del proyecto es de 10 millones.', reason: 'Información durable nueva.', valid_from: '2026-11-26T15:00:00Z', valid_to: '2026-11-28T15:00:00Z', source_message: { id: '1', content: 'El presupuesto es de 10 millones.', created_at: '2026-11-26T15:00:00Z' }, closed_by_message: { id: '3', content: 'El presupuesto subió a 12 millones.', created_at: '2026-11-28T15:00:00Z' }, close_reason: 'La cifra cambió.', superseded_by: '3' },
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
    throw new Error('El mensaje de origen no coincide con el contrato provisional.')
  }
  return { id: parseId(value.id), content: value.content, created_at: value.created_at }
}

function parseMemory(value: unknown): Memory {
  if (!record(value) || typeof value.text !== 'string' || typeof value.reason !== 'string' ||
    typeof value.valid_from !== 'string' || Number.isNaN(Date.parse(value.valid_from)) ||
    !(value.valid_to === null || (typeof value.valid_to === 'string' && !Number.isNaN(Date.parse(value.valid_to)))) ||
    !(value.close_reason === null || typeof value.close_reason === 'string')) {
    throw new Error('La respuesta de memorias no coincide con el contrato provisional.')
  }
  return {
    id: parseId(value.id), text: value.text, reason: value.reason, valid_from: value.valid_from, valid_to: value.valid_to,
    source_message: parseSource(value.source_message), closed_by_message: parseSource(value.closed_by_message),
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
    return parsed.map(parseMemory)
  },
  async chat(request) {
    return {
      response: request.memory
        ? 'Demostración visual: no hay un agente conectado. Este mensaje no crea ni modifica recuerdos.'
        : 'Demostración visual: no hay un agente sin memoria conectado. No se generó una respuesta real.',
      warnings: ['Las respuestas son ilustrativas y no constituyen una comparación real.'],
    }
  },
  async reset(userId) {
    localStorage.setItem(demoPrefix + encodeURIComponent(userId), JSON.stringify([]))
  },
}

export function createApiService(baseUrl: string): MemoryService {
  const base = baseUrl.replace(/\/+$/, '')
  async function request(path: string, init?: RequestInit): Promise<unknown> {
    const response = await fetch(`${base}${path}`, init)
    if (!response.ok) throw new Error(`El servicio respondió con error ${response.status}.`)
    if (response.status === 204) return null
    const content = await response.text()
    if (!content) return null
    try { return JSON.parse(content) as unknown } catch { throw new Error('El servicio devolvió JSON inválido.') }
  }
  return {
    async list(userId) {
      const data = await request(`/memories?user_id=${encodeURIComponent(userId)}`)
      if (!record(data) || !Array.isArray(data.memories)) {
        throw new Error('La respuesta de memorias no coincide con el contrato provisional.')
      }
      return data.memories.map(parseMemory)
    },
    async chat(input) {
      const data = await request('/chat', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(input) })
      if (!record(data) || typeof data.response !== 'string' || (data.warnings !== undefined && (!Array.isArray(data.warnings) || !data.warnings.every((warning: unknown) => typeof warning === 'string')))) {
        throw new Error('La respuesta del chat no coincide con el contrato provisional.')
      }
      return { response: data.response, warnings: data.warnings === undefined ? [] : data.warnings as string[] }
    },
    async reset(userId) {
      await request(`/memories?user_id=${encodeURIComponent(userId)}`, { method: 'DELETE' })
    },
  }
}

const configuredUrl = import.meta.env?.VITE_API_BASE_URL?.trim()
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
