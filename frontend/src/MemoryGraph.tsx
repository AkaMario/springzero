import { useEffect, useRef, useState } from 'react'
import { isCurrent } from './memory'
import type { Memory } from './memory'
import { layoutMemories } from './graphLayout'
import './MemoryGraph.css'

interface MemoryGraphProps {
  memories: Memory[]
  loading: boolean
  error: string
  selectedId: string | null
  onSelect: (memory: Memory) => void
}

export function MemoryGraph({ memories, loading, error, selectedId, onSelect }: MemoryGraphProps) {
  const { nodes, edges, width, height, missingLinks } = layoutMemories(memories)
  const [zoom, setZoom] = useState(1)
  const scrollRef = useRef<HTMLDivElement>(null)
  const hasMemories = memories.length > 0
  useEffect(() => {
    const scroll = scrollRef.current
    if (scroll) scroll.scrollLeft = (scroll.scrollWidth - scroll.clientWidth) / 2
  }, [hasMemories, zoom])
  return <section className="graph-panel" aria-label="Red de memoria">
    <div className="graph-heading">
      <div><h2>Red de memoria</h2><p>Cada nodo es un recuerdo; las flechas indican reemplazos registrados.</p></div>
      <div className="graph-count"><strong>{memories.length.toString().padStart(2, '0')}</strong><span>Recuerdos</span></div>
    </div>
    <div className="graph-legend"><span><i className="legend-current"/>Vigente</span><span><i className="legend-history"/>Historial</span><span><i className="legend-link"/>Reemplazado por</span></div>
    {hasMemories && <div className="graph-toolbar" aria-label="Controles de la red"><span>Explora tus recuerdos y sus cambios</span><div><button type="button" onClick={() => setZoom((value) => Math.max(.75, value - .25))} disabled={zoom <= .75} aria-label="Alejar red">−</button><span aria-live="polite">{Math.round(zoom * 100)}%</span><button type="button" onClick={() => setZoom((value) => Math.min(1.5, value + .25))} disabled={zoom >= 1.5} aria-label="Acercar red">+</button><button type="button" onClick={() => { const scroll = scrollRef.current; if (scroll) { scroll.scrollLeft = (scroll.scrollWidth - scroll.clientWidth) / 2; scroll.scrollTop = 0 } }}>Centrar</button></div></div>}
    {loading && <p className="graph-message" role="status">Cargando memorias…</p>}
    {error && <p className="graph-message graph-error" role="alert">No se pudo actualizar la memoria: {error}{memories.length > 0 && ' Se muestran los últimos datos recibidos.'}</p>}
    {!loading && !error && memories.length === 0 && <div className="graph-empty"><span>✳</span><strong>Tu red comienza aquí</strong><p>Cuando haya recuerdos, aparecerán como nodos en este espacio.</p></div>}
    {memories.length > 0 && <>
      <div className="graph-scroll" ref={scrollRef} tabIndex={0} aria-label="Mapa de recuerdos desplazable">
        <div className="graph-scale" style={{ width: width * zoom, height: height * zoom }}>
        <div className="graph-canvas" style={{ width, height, transform: `scale(${zoom})` }}>
          <svg className="graph-lines" width={width} height={height} aria-hidden="true">
            <defs><marker id="graph-arrow" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse"><path d="M 0 0 L 10 5 L 0 10 z"/></marker></defs>
            {edges.map(({ from, to }) => {
              const self = from.memory.id === to.memory.id
              const direction = to.x >= from.x ? 1 : -1
              const wrapDirection = to.x <= from.x ? 1 : -1
              const outer = wrapDirection > 0 ? width - 32 : 32
              const inner = wrapDirection > 0 ? 32 : width - 32
              const path = self
                ? `M ${from.x + 14} ${from.y + 5} C ${from.x + 70} ${from.y - 65}, ${from.x - 70} ${from.y - 65}, ${from.x - 14} ${from.y + 5}`
                : from.y === to.y
                  ? `M ${from.x + direction * 22} ${from.y + 21} C ${from.x + direction * 90} ${from.y + 21}, ${to.x - direction * 90} ${to.y + 21}, ${to.x - direction * 24} ${to.y + 21}`
                  : `M ${from.x + wrapDirection * 22} ${from.y + 21} H ${outer} V ${Math.min(from.y, to.y) + 145} H ${inner} V ${to.y + 21} H ${to.x - wrapDirection * 24}`
              return <path key={`${from.memory.id}-${to.memory.id}`} className={selectedId === from.memory.id || selectedId === to.memory.id ? 'graph-edge highlighted' : 'graph-edge'} d={path} markerEnd="url(#graph-arrow)"/>
            })}
          </svg>
          {nodes.map(({ memory, x, y }) => <button
            key={memory.id}
            className={`graph-node ${isCurrent(memory) ? 'current' : 'historical'} ${selectedId === memory.id ? 'selected' : ''}`}
            style={{ left: x, top: y }}
            onClick={() => onSelect(memory)}
            aria-pressed={selectedId === memory.id}
            aria-label={`${isCurrent(memory) ? 'Vigente' : 'Historial'}: ${memory.text}`}
            title={memory.text}
          ><span className="node-orb"><span/></span><span className="node-name">{memory.text}</span><span className="node-status">{isCurrent(memory) ? 'VIGENTE' : 'HISTORIAL'}</span></button>)}
        </div>
        </div>
      </div>
      <div className="graph-footer"><span>Desplázate y selecciona un nodo para explorar su historia</span><span>{edges.length} {edges.length === 1 ? 'reemplazo' : 'reemplazos'}</span></div>
      {missingLinks > 0 && <p className="graph-message">Hay {missingLinks} {missingLinks === 1 ? 'reemplazo cuyo destino no está disponible' : 'reemplazos cuyos destinos no están disponibles'} en esta respuesta.</p>}
    </>}
  </section>
}
