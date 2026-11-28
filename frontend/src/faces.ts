export interface RecognizedPerson {
  bbox: number[]
  name: string | null
  face_id: string | null
  similarity: number | null
}

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null && !Array.isArray(value)
}

function isBox(value: unknown): value is number[] {
  return Array.isArray(value) && value.length === 4 && value.every((part) => Number.isInteger(part))
}

function isPerson(person: unknown): person is RecognizedPerson {
  return isRecord(person) && isBox(person.bbox) &&
    (person.name === null || typeof person.name === 'string') &&
    (person.face_id === null || typeof person.face_id === 'string') &&
    (person.similarity === null || (typeof person.similarity === 'number' && Number.isFinite(person.similarity)))
}

export function createFaceService(baseUrl: string) {
  const base = baseUrl.replace(/\/+$/, '')
  async function submit(path: string, userId: string, image: File, signal: AbortSignal, name?: string): Promise<unknown> {
    const form = new FormData()
    form.append('user_id', userId)
    form.append('image', image)
    if (name !== undefined) form.append('name', name)
    const response = await fetch(`${base}${path}`, { method: 'POST', body: form, signal })
    if (!response.ok) {
      let detail = ''
      if (response.headers.get('content-type')?.includes('application/json')) {
        const body: unknown = await response.json()
        if (isRecord(body) && typeof body.detail === 'string') detail = ` ${body.detail}`
      }
      throw new Error(`El servicio respondió con error ${response.status}.${detail}`)
    }
    return response.json() as Promise<unknown>
  }
  return {
    async recognize(userId: string, image: File, signal: AbortSignal): Promise<RecognizedPerson[]> {
      const data = await submit('/faces/recognize', userId, image, signal)
      if (!isRecord(data) || !Array.isArray(data.people) || !data.people.every(isPerson)) {
        throw new Error('La respuesta de reconocimiento no coincide con el contrato.')
      }
      return data.people
    },
    async enroll(userId: string, name: string, image: File, signal: AbortSignal): Promise<string> {
      const data = await submit('/faces', userId, image, signal, name)
      if (!isRecord(data) || typeof data.face_id !== 'string' || typeof data.name !== 'string' || !isBox(data.bbox)) {
        throw new Error('La respuesta de registro no coincide con el contrato.')
      }
      return data.name
    },
  }
}
