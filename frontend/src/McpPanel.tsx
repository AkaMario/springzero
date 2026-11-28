import { useEffect, useState } from 'react'
import type { FormEvent } from 'react'
import { createMcpClient } from './mcp'
import type { McpInfo, McpTool } from './mcp'
import { configuredUrl } from './services'
import './McpPanel.css'

const client = configuredUrl ? createMcpClient(configuredUrl) : null
// URL que usan los agentes externos (no pasan por el proxy de la web).
const publicUrl = (import.meta.env?.VITE_PUBLIC_API_URL?.trim() || 'http://localhost:8000').replace(/\/+$/, '')

type Status = 'checking' | 'ok' | 'error' | 'off'

function errorText(error: unknown) {
  return error instanceof Error ? error.message : 'Ocurrió un error inesperado.'
}

export function McpPanel({ onMemoryChanged }: { onMemoryChanged: () => void }) {
  const [status, setStatus] = useState<Status>(client ? 'checking' : 'off')
  const [info, setInfo] = useState<McpInfo | null>(null)
  const [tools, setTools] = useState<McpTool[]>([])
  const [problem, setProblem] = useState('')
  const [tool, setTool] = useState<'recall' | 'remember'>('recall')
  const [input, setInput] = useState('')
  const [output, setOutput] = useState('')
  const [running, setRunning] = useState(false)
  const [copied, setCopied] = useState('')

  useEffect(() => {
    if (!client) return
    let cancelled = false
    void (async () => {
      try {
        const [nextInfo, nextTools] = await Promise.all([client.info(), client.tools()])
        if (!cancelled) { setInfo(nextInfo); setTools(nextTools); setStatus('ok'); setProblem('') }
      } catch (error) {
        if (!cancelled) { setStatus('error'); setProblem(errorText(error)) }
      }
    })()
    return () => { cancelled = true }
  }, [])

  async function run(event: FormEvent) {
    event.preventDefault()
    if (!client || running) return
    if (tool === 'remember' && !input.trim()) { setOutput('Escribe lo que el agente externo quiere recordar.'); return }
    setRunning(true)
    setOutput('')
    try {
      const text = tool === 'recall' ? await client.recall(input.trim()) : await client.remember(input.trim())
      setOutput(text || '(sin contenido)')
      if (tool === 'remember') onMemoryChanged()
    } catch (error) {
      setOutput(`Error: ${errorText(error)}`)
    } finally {
      setRunning(false)
    }
  }

  const endpoint = `${publicUrl}/mcp`
  const claudeCode = `claude mcp add --transport http springzero ${endpoint}`
  const jsonConfig = JSON.stringify({ mcpServers: { springzero: { type: 'http', url: endpoint } } }, null, 2)

  async function copy(label: string, text: string) {
    try { await navigator.clipboard.writeText(text); setCopied(label); window.setTimeout(() => setCopied(''), 1500) } catch { setCopied('') }
  }

  return <section className="mcp-panel" aria-labelledby="mcp-title">
    <header className="mcp-head">
      <div><h2 id="mcp-title">Servidor MCP</h2><p>Los agentes externos usan la misma memoria que este chat.</p></div>
      <span className={`mcp-status ${status}`} role="status">
        {status === 'checking' ? 'VERIFICANDO…' : status === 'ok' ? 'CONECTADO' : status === 'off' ? 'SIN BACKEND' : 'NO DISPONIBLE'}
      </span>
    </header>
    {status === 'error' && <p className="mcp-problem" role="alert">{problem}</p>}
    {status === 'off' && <p className="mcp-problem">Configura <code>VITE_API_BASE_URL</code> para conectar con el backend.</p>}

    <div className="mcp-grid">
      <article className="mcp-card">
        <h3>Conexión</h3>
        <dl>
          <dt>Endpoint</dt><dd><code>{endpoint}</code></dd>
          <dt>Transporte</dt><dd>Streamable HTTP · también stdio (<code>python -m app.mcp_server</code>)</dd>
          <dt>Memoria de</dt><dd><strong>{info?.user_id ?? '—'}</strong> <small>(MEMORY_USER_ID)</small></dd>
        </dl>
        <h3>Herramientas</h3>
        {tools.length === 0 ? <p className="mcp-muted">{status === 'ok' ? 'Sin herramientas.' : '—'}</p> :
          <ul className="mcp-tools">{tools.map((t) => <li key={t.name}><code>{t.name}</code><span>{t.description}</span></li>)}</ul>}
      </article>

      <article className="mcp-card">
        <h3>Probar como un agente externo</h3>
        <form onSubmit={(event) => void run(event)} className="mcp-try">
          <div className="mcp-tabs" role="group" aria-label="Herramienta">
            <button type="button" aria-pressed={tool === 'recall'} onClick={() => { setTool('recall'); setOutput('') }}>recall</button>
            <button type="button" aria-pressed={tool === 'remember'} onClick={() => { setTool('remember'); setOutput('') }}>remember</button>
          </div>
          <input value={input} onChange={(event) => setInput(event.target.value)} maxLength={4000}
            placeholder={tool === 'recall' ? 'Consulta opcional, p. ej. «dónde vivo»' : 'Lo que dijo el usuario, p. ej. «Me mudé a Cali»'}
            aria-label={tool === 'recall' ? 'Consulta' : 'Texto a recordar'} disabled={status !== 'ok'}/>
          <button type="submit" className="button" disabled={status !== 'ok' || running}>{running ? 'Llamando…' : `Llamar ${tool}`}</button>
        </form>
        {output && <pre className="mcp-output" aria-live="polite">{output}</pre>}
        <p className="mcp-muted">La llamada viaja por el protocolo MCP real. Lo guardado con <code>remember</code> aparece en el panel de memoria de <strong>{info?.user_id ?? 'ese usuario'}</strong>.</p>
      </article>
    </div>

    <article className="mcp-card">
      <h3>Conectar tu agente</h3>
      <p className="mcp-muted">Claude Code:</p>
      <div className="mcp-snippet"><code>{claudeCode}</code><button type="button" onClick={() => void copy('cc', claudeCode)}>{copied === 'cc' ? 'Copiado' : 'Copiar'}</button></div>
      <p className="mcp-muted">Clientes con configuración JSON:</p>
      <div className="mcp-snippet"><pre>{jsonConfig}</pre><button type="button" onClick={() => void copy('json', jsonConfig)}>{copied === 'json' ? 'Copiado' : 'Copiar'}</button></div>
    </article>
  </section>
}
