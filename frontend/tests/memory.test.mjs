import { beforeEach, afterEach, test } from 'node:test'
import assert from 'node:assert/strict'
import { isCurrent } from '../src/memory.ts'
import { demoService, createApiService, createHealthCheck } from '../src/services.ts'

const storage = new Map()
const originalFetch = globalThis.fetch
globalThis.localStorage = {
  getItem(key) { return storage.get(key) ?? null },
  setItem(key, value) { storage.set(key, value) },
}
beforeEach(() => storage.clear())
afterEach(() => { globalThis.fetch = originalFetch })

test('demo distinguishes current memories, history, source and replacement', async () => {
  const memories = await demoService.list('demo')
  assert.equal(memories.filter(isCurrent).length, 2)
  const old = memories.find((memory) => !isCurrent(memory))
  assert.equal(old.superseded_by, '3')
  assert.equal(old.source_message.content, 'El presupuesto es de 10 millones.')
  assert.equal(old.closed_by_message.id, '3')
})

test('reset clears only the selected user and remains empty on later reads', async () => {
  await demoService.list('ana')
  await demoService.list('luis')
  await demoService.reset('ana')
  assert.deepEqual(await demoService.list('ana'), [])
  assert.equal((await demoService.list('luis')).length, 3)
})

test('existing demo records with numeric IDs remain readable', async () => {
  const [sample] = await demoService.list('original')
  const legacy = { ...sample, id: 2, source_message: { ...sample.source_message, id: 2 } }
  storage.set('sprint-zero-v2-demo:legacy', JSON.stringify([legacy]))
  const [result] = await demoService.list('legacy')
  assert.equal(result.id, '2')
  assert.equal(result.source_message.id, '2')
})

test('demo chat makes no claim to create memories', async () => {
  const before = await demoService.list('ana')
  const result = await demoService.chat({ user_id: 'ana', session_id: 's', message: 'Me mudé', memory: true })
  assert.match(result.response, /no hay un agente conectado/i)
  assert.deepEqual(await demoService.list('ana'), before)
})

test('API adapter sends isolated chat modes and reports errors without fallback', async () => {
  const requests = []
  globalThis.fetch = async (url, init) => {
    requests.push({ url, init })
    return new Response(JSON.stringify({ response: 'Respuesta', warnings: ['No se pudo guardar'] }), { status: 200 })
  }
  const service = createApiService('http://localhost:8000/')
  const result = await service.chat({ user_id: 'ana', session_id: 'sesion', message: 'Hola', memory: false })
  assert.equal(requests[0].url, 'http://localhost:8000/chat')
  assert.deepEqual(JSON.parse(requests[0].init.body), { user_id: 'ana', session_id: 'sesion', message: 'Hola', memory: false })
  assert.deepEqual(result.warnings, ['No se pudo guardar'])
  globalThis.fetch = async () => new Response('Error', { status: 503 })
  await assert.rejects(() => service.list('ana'), /503/)
})

test('API memory and reset include the user identifier and reject malformed data', async () => {
  const requests = []
  globalThis.fetch = async (url, init) => {
    requests.push({ url, init })
    return new Response(JSON.stringify({ memories: [] }), { status: 200 })
  }
  const service = createApiService('http://localhost:8000')
  assert.deepEqual(await service.list('ana & luis'), [])
  await service.reset('ana & luis')
  assert.equal(requests[0].url, 'http://localhost:8000/memories?user_id=ana%20%26%20luis')
  assert.equal(requests[1].init.method, 'DELETE')
  globalThis.fetch = async () => new Response(JSON.stringify({ memories: [{ text: 'incompleto' }] }), { status: 200 })
  await assert.rejects(() => service.list('ana'), /contrato provisional/)
})

test('BIGINT identifiers are preserved as strings and unsafe numeric IDs are rejected', async () => {
  const memory = { id: '9007199254740993', text: 'Dato', reason: 'Nuevo', valid_from: '2026-01-01T10:00:00Z', valid_to: null, source_message: { id: 2, content: 'Origen', created_at: '2026-01-01T10:00:00Z' }, closed_by_message: null, close_reason: null, superseded_by: 3 }
  globalThis.fetch = async () => new Response(JSON.stringify({ memories: [memory] }), { status: 200 })
  const service = createApiService('/api')
  const [result] = await service.list('ana')
  assert.equal(result.id, '9007199254740993')
  assert.equal(result.source_message.id, '2')
  assert.equal(result.superseded_by, '3')
  memory.id = 9007199254740992
  await assert.rejects(() => service.list('ana'), /rango seguro/)
})

test('health endpoint checks only the advertised FastAPI status', async () => {
  let url
  globalThis.fetch = async (target) => { url = target; return new Response(JSON.stringify({ status: 'ok' }), { status: 200 }) }
  await createHealthCheck('/api')()
  assert.equal(url, '/api/health')
  globalThis.fetch = async () => new Response(JSON.stringify({ status: 'degraded' }), { status: 200 })
  await assert.rejects(() => createHealthCheck('/api')(), /inesperada/)
})
