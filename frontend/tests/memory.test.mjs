import { beforeEach, afterEach, test } from 'node:test'
import assert from 'node:assert/strict'
import { isCurrent } from '../src/memory.ts'
import { layoutMemories } from '../src/graphLayout.ts'
import { demoService, createApiService, createHealthCheck } from '../src/services.ts'
import { createFaceService } from '../src/faces.ts'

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
  assert.equal(old.closed_by_message.content, 'El presupuesto subió a 12 millones.')
})

test('memory graph shows only recorded replacements, including missing targets', async () => {
  const memories = await demoService.list('graph')
  const missing = { ...memories[0], id: '99', superseded_by: '100' }
  const graph = layoutMemories([...memories, missing])
  assert.equal(graph.nodes.length, 4)
  assert.deepEqual(graph.edges.map(({ from, to }) => [from.memory.id, to.memory.id]), [['1', '3']])
  assert.equal(graph.missingLinks, 1)
  assert.equal(graph.nodes.find((node) => node.memory.id === '1').y, graph.nodes.find((node) => node.memory.id === '3').y)
  assert.notEqual(graph.nodes.find((node) => node.memory.id === '2').x, graph.nodes.find((node) => node.memory.id === '3').x)
  assert.deepEqual(layoutMemories([]).edges, [])
})

test('memory graph wraps long chains without dropping their links', async () => {
  const [sample] = await demoService.list('long-chain')
  const chain = Array.from({ length: 10 }, (_, index) => ({
    ...sample, id: String(index), valid_from: `2026-01-${String(index + 1).padStart(2, '0')}T00:00:00Z`,
    superseded_by: index < 9 ? String(index + 1) : null,
  }))
  const graph = layoutMemories(chain)
  assert.equal(graph.width, 740)
  assert.equal(graph.nodes.length, 10)
  assert.equal(graph.edges.length, 9)
  assert.ok(graph.edges.some(({ from, to }) => from.y !== to.y))
})

test('memory graph handles replacement cycles without losing nodes', async () => {
  const memories = await demoService.list('cycle')
  const graph = layoutMemories([
    { ...memories[0], id: 'a', superseded_by: 'b' },
    { ...memories[1], id: 'b', superseded_by: 'a' },
  ])
  assert.equal(graph.nodes.length, 2)
  assert.equal(graph.edges.length, 2)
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
  assert.equal(result.source_message.content, sample.source_message.content)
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
    return new Response(JSON.stringify({ reply: 'Respuesta. No se pudo guardar.' }), { status: 200 })
  }
  const service = createApiService('http://localhost:8000/')
  const result = await service.chat({ user_id: 'ana', session_id: 'sesion', message: 'Hola', memory: false })
  assert.equal(requests[0].url, 'http://localhost:8000/chat')
  assert.deepEqual(JSON.parse(requests[0].init.body), { user_id: 'ana', session_id: 'sesion', message: 'Hola', memory: false })
  assert.equal(result.response, 'Respuesta. No se pudo guardar.')
  assert.deepEqual(result.warnings, [])
  globalThis.fetch = async () => new Response(JSON.stringify({ response: 'formato antiguo' }), { status: 200 })
  await assert.rejects(() => service.chat({ user_id: 'ana', session_id: 'sesion', message: 'Hola', memory: false }), /contrato/)
  globalThis.fetch = async () => new Response('Error', { status: 503 })
  await assert.rejects(() => service.list('ana'), /503/)
})

test('API memory and reset include the user identifier and reject malformed data', async () => {
  const requests = []
  globalThis.fetch = async (url, init) => {
    requests.push({ url, init })
    return init?.method === 'DELETE' ? new Response(null, { status: 204 }) : new Response(JSON.stringify([]), { status: 200 })
  }
  const service = createApiService('http://localhost:8000')
  assert.deepEqual(await service.list('ana & luis'), [])
  await service.reset('ana & luis')
  assert.equal(requests[0].url, 'http://localhost:8000/memories?user_id=ana%20%26%20luis')
  assert.equal(requests[1].init.method, 'DELETE')
  globalThis.fetch = async () => new Response(JSON.stringify([{ text: 'incompleto' }]), { status: 200 })
  await assert.rejects(() => service.list('ana'), /contrato/)
  globalThis.fetch = async () => new Response(JSON.stringify({ memories: [] }), { status: 200 })
  await assert.rejects(() => service.list('ana'), /contrato/)
  globalThis.fetch = async () => new Response(null, { status: 200 })
  await assert.rejects(() => service.reset('ana'), /se esperaba 204/)
})

test('BIGINT identifiers are preserved as strings and unsafe numeric IDs are rejected', async () => {
  const memory = { id: '9007199254740993', text: 'Dato', reason: 'Nuevo', valid_from: '2026-01-01T10:00:00Z', valid_to: null, source: { content: 'Origen', created_at: '2026-01-01T10:00:00Z' }, closed_by: { content: 'Cierre', created_at: '2026-01-02T10:00:00Z' }, close_reason: null, superseded_by: 3 }
  globalThis.fetch = async () => new Response(JSON.stringify([memory]), { status: 200 })
  const service = createApiService('/api')
  const [result] = await service.list('ana')
  assert.equal(result.id, '9007199254740993')
  assert.equal(result.source_message.content, 'Origen')
  assert.equal(result.closed_by_message.content, 'Cierre')
  assert.equal(result.superseded_by, '3')
  memory.source = null
  await assert.rejects(() => service.list('ana'), /origen requerido/)
  memory.source = { content: 'Origen', created_at: '2026-01-01T10:00:00Z' }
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

test('face service sends the image and user as multipart to the backend', async () => {
  const requests = []
  globalThis.fetch = async (url, init) => {
    requests.push({ url, init })
    return new Response(JSON.stringify(url.endsWith('/recognize')
      ? { people: [{ bbox: [1, 2, 3, 4], name: 'Ana', face_id: 'abc', similarity: 0.8 }, { bbox: [4, 3, 2, 1], name: null, face_id: null, similarity: null }] }
      : { face_id: 'abc', name: 'Ana', bbox: [1, 2, 3, 4] }), { status: 200 })
  }
  const service = createFaceService('/api/')
  const image = new File(['image'], 'foto.jpg', { type: 'image/jpeg' })
  const signal = new AbortController().signal
  const people = await service.recognize('usuario', image, signal)
  assert.equal(people[0].name, 'Ana')
  assert.equal(people[1].name, null)
  assert.equal(requests[0].url, '/api/faces/recognize')
  assert.equal(requests[0].init.body.get('user_id'), 'usuario')
  assert.equal(requests[0].init.body.get('image'), image)
  assert.equal(requests[0].init.signal, signal)
  assert.equal(requests[0].init.headers, undefined)
  assert.equal(await service.enroll('usuario', 'Ana', image, signal), 'Ana')
  assert.equal(requests[1].url, '/api/faces')
  assert.equal(requests[1].init.body.get('name'), 'Ana')
})

test('face service exposes backend errors and rejects malformed results', async () => {
  const service = createFaceService('/api')
  const image = new File(['image'], 'foto.jpg', { type: 'image/jpeg' })
  const signal = new AbortController().signal
  globalThis.fetch = async () => Response.json({ detail: 'La imagen no contiene una persona.' }, { status: 422 })
  await assert.rejects(() => service.recognize('ana', image, signal), /422.*no contiene una persona/)
  globalThis.fetch = async () => Response.json({ people: [{ name: 'Ana' }] })
  await assert.rejects(() => service.recognize('ana', image, signal), /contrato/)
  globalThis.fetch = async () => Response.json({ name: 'Ana' })
  await assert.rejects(() => service.enroll('ana', 'Ana', image, signal), /contrato/)
})

test('chat with photo sends message, session and image as multipart to /chat/photo', async () => {
  const requests = []
  globalThis.fetch = async (url, init) => {
    requests.push({ url, init })
    return Response.json({ reply: 'Eres **Mario**.', action: 'recognized', people: [] })
  }
  const service = createApiService('/api')
  const image = new File(['image'], 'foto.jpg', { type: 'image/jpeg' })
  const answer = await service.chatPhoto({ user_id: 'admin', session_id: 's1', message: '¿Quién soy?', memory: true }, image)
  assert.equal(answer.response, 'Eres **Mario**.')
  assert.equal(requests[0].url, '/api/chat/photo')
  const body = requests[0].init.body
  assert.equal(body.get('user_id'), 'admin')
  assert.equal(body.get('session_id'), 's1')
  assert.equal(body.get('message'), '¿Quién soy?')
  assert.equal(body.get('memory'), 'true')
  assert.equal(body.get('image'), image)
})

test('API errors include the backend detail', async () => {
  globalThis.fetch = async () => Response.json({ detail: 'Usa una imagen JPEG, PNG o WebP.' }, { status: 415 })
  const service = createApiService('/api')
  await assert.rejects(
    service.chatPhoto({ user_id: 'admin', session_id: 's1', message: '', memory: true }, new File(['x'], 'a.gif', { type: 'image/gif' })),
    /415\. Usa una imagen JPEG, PNG o WebP\./,
  )
})
