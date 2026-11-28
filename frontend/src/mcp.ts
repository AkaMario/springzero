// Cliente MCP mínimo (streamable HTTP, JSON-RPC) contra el servidor que expone la API en /mcp.
// Habla el mismo protocolo que usan Claude Code o Claude Desktop: lo que se ve aquí es la conexión real.

export interface McpTool {
  name: string
  description: string
}

export interface McpInfo {
  name: string
  path: string
  user_id: string
  tools: string[]
}

type JsonRpcResult = { result?: unknown; error?: { message?: string } }

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null && !Array.isArray(value)
}

export function createMcpClient(baseUrl: string) {
  const base = baseUrl.replace(/\/+$/, '')
  let nextId = 1
  let initialized: Promise<void> | null = null

  async function rpc(method: string, params?: Record<string, unknown>): Promise<unknown> {
    const response = await fetch(`${base}/mcp`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', Accept: 'application/json, text/event-stream' },
      body: JSON.stringify({ jsonrpc: '2.0', id: nextId++, method, ...(params ? { params } : {}) }),
      signal: AbortSignal.timeout(20000),
    })
    if (!response.ok) throw new Error(`El servidor MCP respondió con error ${response.status}.`)
    const data = (await response.json()) as JsonRpcResult
    if (data.error) throw new Error(data.error.message ?? 'Error del servidor MCP.')
    return data.result
  }

  function initialize() {
    initialized ??= rpc('initialize', {
      protocolVersion: '2025-06-18',
      capabilities: {},
      clientInfo: { name: 'springzero-web', version: '1.0' },
    }).then(() => undefined).catch((error: unknown) => { initialized = null; throw error })
    return initialized
  }

  async function callTool(name: string, args: Record<string, unknown>): Promise<string> {
    await initialize()
    const result = await rpc('tools/call', { name, arguments: args })
    if (!isRecord(result) || !Array.isArray(result.content)) throw new Error('Respuesta MCP inesperada.')
    const text = result.content
      .filter((item): item is { type: string; text: string } => isRecord(item) && item.type === 'text' && typeof item.text === 'string')
      .map((item) => item.text)
      .join('\n')
    if (result.isError === true) throw new Error(text || 'La herramienta devolvió un error.')
    return text
  }

  return {
    async info(): Promise<McpInfo> {
      const response = await fetch(`${base}/mcp/info`, { signal: AbortSignal.timeout(5000) })
      if (!response.ok) throw new Error(`No se pudo consultar el MCP (error ${response.status}).`)
      const data: unknown = await response.json()
      if (!isRecord(data) || typeof data.user_id !== 'string' || !Array.isArray(data.tools)) throw new Error('Información MCP inválida.')
      return { name: String(data.name), path: String(data.path), user_id: data.user_id, tools: data.tools.map(String) }
    },
    async tools(): Promise<McpTool[]> {
      await initialize()
      const result = await rpc('tools/list')
      if (!isRecord(result) || !Array.isArray(result.tools)) throw new Error('Lista de herramientas MCP inválida.')
      return result.tools.filter(isRecord).map((tool) => ({ name: String(tool.name), description: String(tool.description ?? '') }))
    },
    recall: (query: string) => callTool('recall', { query }),
    remember: (text: string) => callTool('remember', { text }),
  }
}
