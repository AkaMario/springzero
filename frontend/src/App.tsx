import { useEffect, useRef, useState } from 'react'
import type { FormEvent, ReactNode } from 'react'
import { isCurrent } from './memory'
import type { ChatResponse, Memory } from './memory'
import { checkHealth, isDemo, memoryService } from './services'
import './App.css'

type Page = 'conversacion' | 'memoria' | 'agentes'
type Tab = 'vigentes' | 'historial'
type IconName = 'chat' | 'memory' | 'connect' | 'arrow' | 'plus' | 'history' | 'spark' | 'shield' | 'close' | 'reset' | 'external'
type Turn = { id: string; question: string; withMemory: ChatResponse | null; withoutMemory: ChatResponse | null; withError: string | null; withoutError: string | null }

const icons: Record<IconName, ReactNode> = {
  chat: <><path d="M4 5h16v11H9l-5 4V5Z"/><path d="M8 9h8M8 12h5"/></>,
  memory: <><path d="M12 3a5 5 0 0 0-5 5v1a4 4 0 0 0-1 7 4 4 0 0 0 6 4 4 4 0 0 0 6-4 4 4 0 0 0-1-7V8a5 5 0 0 0-5-5Z"/><path d="M12 3v18M8 10c1 0 2 1 2 2M16 10c-1 0-2 1-2 2"/></>,
  connect: <><circle cx="6" cy="12" r="2"/><circle cx="18" cy="6" r="2"/><circle cx="18" cy="18" r="2"/><path d="m8 11 8-4M8 13l8 4"/></>,
  arrow: <path d="M5 12h14M14 7l5 5-5 5"/>,
  plus: <path d="M12 5v14M5 12h14"/>,
  history: <><circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/></>,
  spark: <path d="m12 2 1.8 6.2L20 10l-6.2 1.8L12 18l-1.8-6.2L4 10l6.2-1.8L12 2Z"/>,
  shield: <><path d="M12 3 4 6v5c0 5 3 8 8 10 5-2 8-5 8-10V6l-8-3Z"/><path d="M12 8v5M12 16h.01"/></>,
  close: <path d="M6 6l12 12M18 6 6 18"/>,
  reset: <><path d="M4 11a8 8 0 1 1 2 6M4 5v6h6"/></>,
  external: <><path d="M13 5h6v6M19 5l-9 9"/><path d="M19 14v5H5V5h5"/></>,
}

function Icon({ name, size = 19 }: { name: IconName; size?: number }) {
  return <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">{icons[name]}</svg>
}

function errorText(error: unknown) {
  return error instanceof Error ? error.message : 'Ocurrió un error inesperado.'
}

function displayDate(date: string) {
  const parsed = new Date(date)
  return Number.isNaN(parsed.getTime()) ? 'Fecha no disponible' : new Intl.DateTimeFormat('es-CO', { day: 'numeric', month: 'short', year: 'numeric' }).format(parsed)
}

const initialSessions = () => ({ withMemory: crypto.randomUUID(), withoutMemory: crypto.randomUUID() })

function App() {
  const [page, setPage] = useState<Page>('conversacion')
  const [userId, setUserId] = useState('demo')
  const [userInput, setUserInput] = useState('demo')
  const [userError, setUserError] = useState('')
  const [memories, setMemories] = useState<Memory[]>([])
  const [memoryError, setMemoryError] = useState('')
  const [loading, setLoading] = useState(true)
  const [lastUpdated, setLastUpdated] = useState<Date | null>(null)
  const [refresh, setRefresh] = useState(0)
  const [tab, setTab] = useState<Tab>('vigentes')
  const [selectedId, setSelectedId] = useState<string | null>(null)
  const [health, setHealth] = useState<'checking' | 'ok' | 'error'>('checking')
  const [healthError, setHealthError] = useState('')
  const [turns, setTurns] = useState<Turn[]>([])
  const [draft, setDraft] = useState('')
  const [busy, setBusy] = useState(false)
  const [resetting, setResetting] = useState(false)
  const [actionError, setActionError] = useState('')
  const [notice, setNotice] = useState('')
  const sessions = useRef(initialSessions())
  const generation = useRef(0)

  useEffect(() => {
    if (!checkHealth) return
    const check = checkHealth
    let cancelled = false
    let pending = false
    async function updateHealth() {
      if (pending) return
      pending = true
      try {
        await check()
        if (!cancelled) { setHealth('ok'); setHealthError('') }
      } catch (error) {
        if (!cancelled) { setHealth('error'); setHealthError(errorText(error)) }
      } finally { pending = false }
    }
    void updateHealth()
    const timer = window.setInterval(() => { void updateHealth() }, 10000)
    return () => { cancelled = true; window.clearInterval(timer) }
  }, [])

  useEffect(() => {
    let cancelled = false
    let pending = false
    async function load() {
      if (pending) return
      pending = true
      try {
        const next = await memoryService.list(userId)
        if (!cancelled) {
          setMemories(next)
          setMemoryError('')
          setLastUpdated(new Date())
          setSelectedId((id) => id !== null && next.some((item) => item.id === id) ? id : null)
        }
      } catch (error) {
        if (!cancelled) setMemoryError(errorText(error))
      } finally {
        pending = false
        if (!cancelled) setLoading(false)
      }
    }
    void load()
    const timer = window.setInterval(() => { void load() }, 2000)
    return () => { cancelled = true; window.clearInterval(timer) }
  }, [userId, refresh])

  const current = memories.filter(isCurrent)
  const history = memories.filter((memory) => !isCurrent(memory))
  const selected = memories.find((memory) => memory.id === selectedId) ?? null

  function newConversation() {
    generation.current++
    sessions.current = initialSessions()
    setTurns([])
    setDraft('')
    setBusy(false)
    setActionError('')
    setNotice('Nueva conversación. La memoria se conserva.')
  }

  function changeUser(event: FormEvent) {
    event.preventDefault()
    if (resetting) return
    const next = userInput.trim()
    if (!next) { setUserError('Escribe un identificador para continuar.'); return }
    if (next.length > 80) { setUserError('Usa un identificador de máximo 80 caracteres.'); return }
    setUserError('')
    setUserInput(next)
    if (next === userId) return
    generation.current++
    sessions.current = initialSessions()
    setUserId(next)
    setMemories([])
    setSelectedId(null)
    setTab('vigentes')
    setTurns([])
    setDraft('')
    setBusy(false)
    setLoading(true)
    setMemoryError('')
    setLastUpdated(null)
    setNotice('')
    setActionError('')
  }

  async function send(event: FormEvent) {
    event.preventDefault()
    const question = draft.trim()
    if (!question || busy || resetting) return
    const turnId = crypto.randomUUID()
    const requestGeneration = generation.current
    const sessionIds = sessions.current
    setDraft('')
    setNotice('')
    setActionError('')
    setBusy(true)
    setTurns((previous) => [...previous, { id: turnId, question, withMemory: null, withoutMemory: null, withError: null, withoutError: null }])
    const [withResult, withoutResult] = await Promise.allSettled([
      memoryService.chat({ user_id: userId, session_id: sessionIds.withMemory, message: question, memory: true }),
      memoryService.chat({ user_id: userId, session_id: sessionIds.withoutMemory, message: question, memory: false }),
    ])
    if (requestGeneration !== generation.current) return
    setTurns((previous) => previous.map((turn) => turn.id !== turnId ? turn : {
      ...turn,
      withMemory: withResult.status === 'fulfilled' ? withResult.value : null,
      withoutMemory: withoutResult.status === 'fulfilled' ? withoutResult.value : null,
      withError: withResult.status === 'rejected' ? errorText(withResult.reason) : null,
      withoutError: withoutResult.status === 'rejected' ? errorText(withoutResult.reason) : null,
    }))
    setBusy(false)
    setRefresh((value) => value + 1)
  }

  async function resetMemory() {
    if (busy || resetting) return
    if (!window.confirm(`¿Reiniciar la memoria de "${userId}"? Se eliminarán permanentemente recuerdos, historial y conversaciones de este usuario.`)) return
    setActionError('')
    setResetting(true)
    try {
      await memoryService.reset(userId)
      generation.current++
      sessions.current = initialSessions()
      setTurns([])
      setDraft('')
      setMemories([])
      setSelectedId(null)
      setLastUpdated(null)
      setRefresh((value) => value + 1)
      setNotice(isDemo ? 'Escenario demo reiniciado para este identificador.' : 'Reinicio solicitado. El panel se está actualizando.')
    } catch (error) {
      setActionError(`No se pudo reiniciar la memoria: ${errorText(error)}`)
    } finally {
      setResetting(false)
    }
  }

  return <div className="shell">
    <aside className="sidebar">
      <button className="brand" onClick={() => setPage('conversacion')} aria-label="Sprint Zero, inicio">
        <span className="brand-mark">✳</span><span className="brand-words"><strong>sprint<span>zero</span></strong><small>MEMORY ENGINE / 01</small></span>
      </button>
      <p className="side-label">ESPACIO DE TRABAJO</p>
      <nav aria-label="Navegación principal">
        {([{ id: 'conversacion', label: 'Conversación', icon: 'chat' }, { id: 'memoria', label: 'Memoria', icon: 'memory' }, { id: 'agentes', label: 'Agentes', icon: 'connect' }] as const).map((item) =>
          <button key={item.id} className={`nav-item ${page === item.id ? 'active' : ''}`} onClick={() => setPage(item.id)} aria-current={page === item.id ? 'page' : undefined}><Icon name={item.icon}/>{item.label}<span className="nav-indicator"/></button>)}
      </nav>
      <div className="sidebar-bottom">
        <div className="side-note"><Icon name="spark" size={17}/><p>Una memoria que cambia <em>contigo.</em></p><span>CONTEXT, NOT JUST DATA</span></div>
        <form className="user-switch" onSubmit={changeUser}><label htmlFor="user-id">IDENTIFICADOR DE USUARIO</label><div className="user-entry"><input id="user-id" value={userInput} onChange={(event) => setUserInput(event.target.value)} maxLength={80} disabled={resetting}/><button type="submit" aria-label="Cambiar usuario" disabled={resetting}><Icon name="arrow" size={17}/></button></div>{userError && <p className="input-error" role="alert">{userError}</p>}<small>Sin contraseña; no uses datos sensibles.</small></form>
      </div>
    </aside>
    <main className="main">
      <header className="topbar"><div className="breadcrumb"><span>SPRINT ZERO</span><span className="sep">/</span><strong>{page === 'conversacion' ? 'Conversación' : page === 'memoria' ? 'Memoria' : 'Agentes'}</strong></div><div className="top-actions">{!isDemo && <span className={`health ${health}`} title={healthError || 'El estado de salud no confirma que chat o memoria estén disponibles.'} role="status">{health === 'checking' ? 'VERIFICANDO API' : health === 'ok' ? 'API RESPONDE' : 'API NO DISPONIBLE'}</span>}<span className={`mode ${isDemo ? 'demo' : 'live'}`}><span/>{isDemo ? 'MODO DEMO' : 'MODO API'}</span><span className="top-user"><span>{userId.slice(0, 1).toUpperCase()}</span><strong>{userId}</strong></span></div></header>
      <div className={`banner ${isDemo ? '' : 'api-banner'}`}><Icon name={isDemo ? 'spark' : 'shield'} size={15}/><span>{isDemo ? 'Escenario ilustrativo · No hay agente ni backend conectados. Los mensajes no crean recuerdos.' : 'Modo API · La integración depende del contrato del backend. El identificador no verifica la identidad.'}</span></div>
      <div className="workspace">
        {actionError && <div className="alert error" role="alert">{actionError}<button onClick={() => setActionError('')} aria-label="Cerrar"><Icon name="close" size={16}/></button></div>}
        {notice && <div className="alert success" role="status">{notice}<button onClick={() => setNotice('')} aria-label="Cerrar"><Icon name="close" size={16}/></button></div>}
        {page === 'conversacion' && <>
          <div className="page-intro"><div><p className="eyebrow"><span/> TU LABORATORIO DE MEMORIA</p><h1>El contexto lo <em>cambia todo.</em></h1><p>Una conversación, dos respuestas. Descubre la diferencia que hace recordar.</p></div><button className="button outline" onClick={newConversation} disabled={resetting}><Icon name="plus" size={17}/> Nueva conversación</button></div>
          <div className="stage">
            <section className="conversation-area" aria-label="Comparación de agentes">
              <div className="section-line"><div><span className="section-number">01 / COMPARAR</span><h2>Una pregunta. Dos perspectivas<span>.</span></h2></div><span className="small-hint">EL MISMO MENSAJE, DOS AGENTES</span></div>
              <div className="compare-grid">
                <ChatColumn withMemory turns={turns} busy={busy}/>
                <ChatColumn withMemory={false} turns={turns} busy={busy}/>
              </div>
              <form className="composer" onSubmit={(event) => void send(event)}><label htmlFor="message">ESCRIBE UN MENSAJE PARA AMBOS AGENTES</label><div className="composer-row"><textarea id="message" rows={2} placeholder="Por ejemplo: ¿qué sabes sobre mi proyecto?" value={draft} onChange={(event) => setDraft(event.target.value)} maxLength={4000}/><button className="send-button" type="submit" disabled={!draft.trim() || busy || resetting} aria-label="Enviar mensaje"><Icon name="arrow" size={20}/></button></div><div className="composer-bottom"><span>El modo sin memoria no debe leer ni guardar recuerdos.</span><span>{draft.length} / 4000</span></div></form>
            </section>
            <MemoryPanel memories={memories} current={current} history={history} loading={loading} error={memoryError} lastUpdated={lastUpdated} tab={tab} onTab={setTab} selectedId={selectedId} onSelect={setSelectedId} onOpen={() => setPage('memoria')}/>
          </div>
        </>}
        {page === 'memoria' && <>
          <div className="page-intro"><div><p className="eyebrow"><span/> CLARIDAD SOBRE TU CONTEXTO</p><h1>La memoria tiene <em>historia.</em></h1><p>Explora lo que está vigente, lo que cambió y el mensaje de donde vino.</p></div><button className="button danger-outline" onClick={() => void resetMemory()} disabled={busy || resetting}><Icon name="reset" size={17}/>{resetting ? 'Reiniciando...' : 'Reiniciar memoria'}</button></div>
          <div className="memory-page"><MemoryPanel memories={memories} current={current} history={history} loading={loading} error={memoryError} lastUpdated={lastUpdated} tab={tab} onTab={setTab} selectedId={selectedId} onSelect={setSelectedId}/><MemoryDetail memory={selected} all={memories} onSelect={setSelectedId} onTab={setTab}/></div>
          <div className="privacy-note"><Icon name="shield" size={18}/><span>El identificador no tiene contraseña: quien conozca el mismo nombre puede compartir su memoria. Usa únicamente información ficticia, nunca contraseñas o datos sensibles.</span></div>
        </>}
        {page === 'agentes' && <section className="integration-page">
          <div className="page-intro"><div><p className="eyebrow"><span/> MEMORIA QUE TE ACOMPAÑA</p><h1>Un contexto, <em>muchos agentes.</em></h1><p>La misma memoria puede estar disponible en las herramientas que ya utilizas.</p></div></div>
          <div className="integration-hero"><div className="integration-art"><span>✳</span><i/><i/><i/></div><div><span className="tag pending">INTEGRACIÓN PENDIENTE DE VALIDACIÓN</span><h2>Conecta con el ecosistema.</h2><p>El plan técnico propone herramientas MCP y una API HTTP sobre el mismo núcleo de memoria. El equipo de backend debe implementar y confirmar la conexión.</p><div className="integration-steps"><div><b>01</b><span>El agente consulta la memoria vigente.</span></div><div><b>02</b><span>El usuario aporta información desde su agente.</span></div><div><b>03</b><span>La actualización queda disponible para otros agentes.</span></div></div></div></div>
          <div className="integration-cards"><article><Icon name="connect"/><h3>MCP</h3><p>Herramientas propuestas: <code>remember</code> y <code>recall</code>. El frontend no verifica esta conexión.</p><span>PENDIENTE DE BACKEND</span></article><article><Icon name="external"/><h3>API HTTP</h3><p>Endpoints y formatos sujetos a coordinación con el equipo de backend.</p><span>{isDemo ? 'NO CONFIGURADA' : 'URL CONFIGURADA · CONTRATO PROVISIONAL'}</span></article></div>
        </section>}
        <footer><span>SPRINT ZERO <b>✳</b> MEMORY ENGINE</span><span>HECHO PARA RECORDAR LO QUE IMPORTA</span></footer>
      </div>
    </main>
  </div>
}

function ChatColumn({ withMemory, turns, busy }: { withMemory: boolean; turns: Turn[]; busy: boolean }) {
  return <div className={`chat-column ${withMemory ? 'with' : 'without'}`}><div className="chat-header"><span className={`chat-avatar ${withMemory ? 'accent-avatar' : ''}`}><Icon name={withMemory ? 'spark' : 'chat'} size={18}/></span><div><strong>{withMemory ? 'Con Sprint Zero' : 'Sin memoria'}</strong><small>{withMemory ? 'CONTEXTO DISPONIBLE' : 'PUNTO DE COMPARACIÓN'}</small></div><span className="chat-label">{withMemory ? '01' : '02'}</span></div>
    <div className="chat-body">{turns.length === 0 ? <div className="chat-empty"><span className="empty-star">{withMemory ? '✳' : '○'}</span><strong>{withMemory ? 'Una conversación que continúa.' : 'Una página en blanco.'}</strong><p>{withMemory ? 'Cuando el backend esté conectado, aquí responderá el agente con contexto.' : 'Aquí aparecerá la respuesta del agente que no utiliza memoria.'}</p></div> : turns.map((turn, index) => {
      const answer = withMemory ? turn.withMemory : turn.withoutMemory
      const error = withMemory ? turn.withError : turn.withoutError
      return <div className="turn" key={turn.id}><div className="user-message"><small>TÚ</small><p>{turn.question}</p></div><div className="agent-message"><small>{withMemory ? 'SPRINT ZERO' : 'SIN MEMORIA'}</small>{answer ? <><p>{answer.response}</p>{answer.warnings.map((warning, warningIndex) => <p className="turn-warning" key={warningIndex}>{warning}</p>)}</> : error ? <p className="turn-error" role="alert">No se pudo obtener esta respuesta: {error}</p> : <p>{busy && index === turns.length - 1 ? 'Esperando respuesta…' : 'Respuesta no disponible.'}</p>}</div></div>
    })}</div>
    <div className="chat-foot"><span className={withMemory ? 'green-dot' : 'gray-dot'}/>{isDemo ? 'SIMULACIÓN VISUAL' : withMemory ? 'CON MEMORIA' : 'SIN ACCESO A MEMORIA'}</div>
  </div>
}

function MemoryPanel({ memories, current, history, loading, error, lastUpdated, tab, onTab, selectedId, onSelect, onOpen }: { memories: Memory[]; current: Memory[]; history: Memory[]; loading: boolean; error: string; lastUpdated: Date | null; tab: Tab; onTab: (tab: Tab) => void; selectedId: string | null; onSelect: (id: string) => void; onOpen?: () => void }) {
  const list = tab === 'vigentes' ? current : history
  return <aside className="memory-panel"><div className="panel-heading"><div><p className="section-number">02 / CONTEXTO</p><h2>Panel de memoria<span>.</span></h2></div><span className="panel-icon"><Icon name="memory" size={20}/></span></div><p className="panel-description">Lo que sabe el agente, y cómo ha cambiado.</p><div className="memory-stats"><div><strong>{current.length.toString().padStart(2, '0')}</strong><span>VIGENTES</span></div><div><strong>{history.length.toString().padStart(2, '0')}</strong><span>EN HISTORIAL</span></div><Icon name="spark" size={18}/></div>
    <div className="tabs" role="tablist" aria-label="Estado de memorias"><button role="tab" aria-selected={tab === 'vigentes'} onClick={() => onTab('vigentes')}>Vigentes <span>{current.length}</span></button><button role="tab" aria-selected={tab === 'historial'} onClick={() => onTab('historial')}>Historial <span>{history.length}</span></button></div>
    <div className="memory-list">{loading ? <p className="empty-list">Cargando memorias…</p> : error ? <p className="panel-error" role="alert">No se pudo actualizar la memoria: {error}{memories.length > 0 && ' Se muestran los últimos datos recibidos.'}</p> : null}
      {!loading && list.length === 0 && !error && <div className="empty-list"><Icon name={tab === 'vigentes' ? 'memory' : 'history'} size={21}/><p>{tab === 'vigentes' ? 'Aún no hay recuerdos vigentes.' : 'Todavía no hay cambios en el historial.'}</p></div>}
      {list.map((memory) => <button key={memory.id} className={`memory-item ${selectedId === memory.id ? 'selected' : ''}`} onClick={() => { onSelect(memory.id); onOpen?.() }}><span className={`memory-dot ${isCurrent(memory) ? '' : 'old'}`}/><span><strong>{memory.text}</strong><small>{isCurrent(memory) ? 'DESDE' : 'HASTA'} {displayDate(memory.valid_to ?? memory.valid_from)}</small></span><Icon name="arrow" size={15}/></button>)}</div>
    <div className="panel-foot"><span><span className={error ? 'gray-dot' : 'green-dot'}/>{error ? 'ACTUALIZACIÓN FALLIDA' : lastUpdated ? `ACTUALIZADO ${lastUpdated.toLocaleTimeString('es-CO', { hour: '2-digit', minute: '2-digit', second: '2-digit' })}` : 'SIN DATOS'}</span>{onOpen && <button onClick={onOpen}>Ver detalles <Icon name="arrow" size={14}/></button>}</div>
  </aside>
}

function MemoryDetail({ memory, all, onSelect, onTab }: { memory: Memory | null; all: Memory[]; onSelect: (id: string) => void; onTab: (tab: Tab) => void }) {
  if (!memory) return <div className="detail-empty"><span className="detail-symbol"><Icon name="spark" size={30}/></span><p className="section-number">CADA RECUERDO TIENE UNA HISTORIA</p><h2>El contexto detrás<br/><em>del recuerdo.</em></h2><p>Selecciona un recuerdo para ver su origen, vigencia y relación con otros.</p></div>
  const successor = all.find((item) => item.id === memory.superseded_by)
  const predecessors = all.filter((item) => item.superseded_by === memory.id)
  function selectRelated(item: Memory) { onTab(isCurrent(item) ? 'vigentes' : 'historial'); onSelect(item.id) }
  return <article className="detail-card"><div className="detail-top"><span className={`tag ${isCurrent(memory) ? 'active-tag' : 'history-tag'}`}>{isCurrent(memory) ? 'RECUERDO VIGENTE' : 'HISTORIAL · YA NO VIGENTE'}</span><span className="detail-id">MEMORIA / {String(memory.id).padStart(2, '0')}</span></div><h2>{memory.text}</h2><div className="detail-divider"/><div className="detail-field"><span>MENSAJE DE ORIGEN</span><blockquote>{memory.source_message ? `“${memory.source_message.content}”` : 'El mensaje de origen no está disponible en la respuesta del servicio.'}</blockquote><small>{memory.source_message ? displayDate(memory.source_message.created_at) : 'Sin fecha disponible'}</small></div><div className="detail-grid"><div className="detail-field"><span>VIGENTE DESDE</span><strong>{displayDate(memory.valid_from)}</strong></div><div className="detail-field"><span>VIGENTE HASTA</span><strong>{memory.valid_to ? displayDate(memory.valid_to) : 'Actualmente vigente'}</strong></div></div><div className="detail-field"><span>POR QUÉ SE GUARDÓ</span><p>{memory.reason}</p></div>{memory.closed_by_message && <div className="detail-field"><span>MENSAJE QUE LO CERRÓ</span><blockquote>“{memory.closed_by_message.content}”</blockquote><small>{displayDate(memory.closed_by_message.created_at)}</small></div>}{memory.close_reason && <div className="detail-field"><span>POR QUÉ DEJÓ DE ESTAR VIGENTE</span><p>{memory.close_reason}</p></div>}
    {(successor || memory.superseded_by !== null || predecessors.length > 0) && <div className="related"><span>CADENA DE CAMBIOS</span>{predecessors.map((item) => <button key={item.id} onClick={() => selectRelated(item)}>Antes: {item.text} <Icon name="arrow" size={15}/></button>)}{successor ? <button onClick={() => selectRelated(successor)}>Reemplazado por: {successor.text} <Icon name="arrow" size={15}/></button> : memory.superseded_by !== null && <p>Reemplazado por el recuerdo #{memory.superseded_by}, no disponible en esta respuesta.</p>}</div>}
  </article>
}

export default App
