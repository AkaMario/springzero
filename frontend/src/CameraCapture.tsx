import { useEffect, useRef, useState } from 'react'

type Phase = 'starting' | 'live' | 'captured' | 'error'

function cameraError(error: unknown): string {
  const name = error instanceof DOMException ? error.name : ''
  if (name === 'NotAllowedError') return 'No diste permiso para usar la cámara. Actívalo en el navegador o elige una foto.'
  if (name === 'NotFoundError' || name === 'OverconstrainedError') return 'No se encontró ninguna cámara. Elige una foto en su lugar.'
  if (name === 'NotReadableError') return 'La cámara está en uso por otra aplicación.'
  return 'No se pudo abrir la cámara. Elige una foto en su lugar.'
}

/** Toma una foto con la cámara del equipo. Nada sale del navegador hasta que se envía el mensaje. */
export function CameraCapture({ onCapture, onClose, onPickFile }: {
  onCapture: (file: File) => void
  onClose: () => void
  onPickFile: () => void
}) {
  const video = useRef<HTMLVideoElement>(null)
  const stream = useRef<MediaStream | null>(null)
  const dialog = useRef<HTMLDivElement>(null)
  const [phase, setPhase] = useState<Phase>('starting')
  const [problem, setProblem] = useState('')
  const [shot, setShot] = useState<{ file: File; url: string } | null>(null)
  const closeRef = useRef(onClose)
  const attempt = useRef(0) // cada apertura tiene su turno; las que llegan tarde se apagan
  useEffect(() => { closeRef.current = onClose }, [onClose])

  function stop() {
    stream.current?.getTracks().forEach((track) => track.stop())
    stream.current = null
  }

  // Abre la cámara; el estado inicial ya es 'starting'.
  async function open() {
    const turn = ++attempt.current
    try {
      if (typeof navigator.mediaDevices?.getUserMedia !== 'function') throw new DOMException('', 'NotFoundError')
      const media = await navigator.mediaDevices.getUserMedia({
        video: { facingMode: 'user', width: { ideal: 1280 }, height: { ideal: 960 } },
        audio: false,
      })
      if (turn !== attempt.current) { media.getTracks().forEach((track) => track.stop()); return }
      stop()
      stream.current = media
      if (video.current) {
        video.current.srcObject = media
        await video.current.play()
      }
      setPhase('live')
    } catch (error) {
      if (turn !== attempt.current) return
      stop()
      setProblem(cameraError(error))
      setPhase('error')
    }
  }

  function start() {
    setPhase('starting')
    setProblem('')
    void open()
  }

  // Se abre una sola vez al montar; `open` actualiza el estado cuando la cámara responde (asíncrono).
  useEffect(() => {
    void open()
    dialog.current?.focus()
    const onKey = (event: KeyboardEvent) => { if (event.key === 'Escape') closeRef.current() }
    window.addEventListener('keydown', onKey)
    return () => {
      window.removeEventListener('keydown', onKey)
      attempt.current++ // invalida la apertura en curso
      stop()
    }
  }, [])

  useEffect(() => () => { if (shot) URL.revokeObjectURL(shot.url) }, [shot])

  function capture() {
    const v = video.current
    if (!v || !v.videoWidth) return
    const canvas = document.createElement('canvas')
    canvas.width = v.videoWidth
    canvas.height = v.videoHeight
    canvas.getContext('2d')?.drawImage(v, 0, 0)
    canvas.toBlob((blob) => {
      if (!blob) { setProblem('No se pudo capturar la foto.'); return }
      const file = new File([blob], `foto-${Date.now()}.jpg`, { type: 'image/jpeg' })
      setShot({ file, url: URL.createObjectURL(blob) })
      setPhase('captured')
      attempt.current++
      stop()
    }, 'image/jpeg', 0.9)
  }

  function retake() {
    setShot(null)
    start()
  }

  return <div className="camera-backdrop" onClick={(event) => { if (event.target === event.currentTarget) onClose() }}>
    <div className="camera-dialog" role="dialog" aria-modal="true" aria-labelledby="camera-title" tabIndex={-1} ref={dialog}>
      <header><h2 id="camera-title">Tomar foto</h2><button type="button" className="camera-x" onClick={onClose} aria-label="Cerrar cámara">×</button></header>
      <div className="camera-stage">
        <video ref={video} playsInline muted hidden={phase !== 'live' && phase !== 'starting'} aria-label="Vista previa de la cámara"/>
        {phase === 'starting' && <p className="camera-hint" role="status">Abriendo la cámara…</p>}
        {phase === 'captured' && shot && <img src={shot.url} alt="Foto capturada"/>}
        {phase === 'error' && <p className="camera-hint error" role="alert">{problem}</p>}
      </div>
      <p className="camera-note">Usa la cámara solo con el consentimiento de quien aparece. Encuadra una sola cara para registrarla.</p>
      <footer>
        {phase === 'live' && <button type="button" className="camera-shutter" onClick={capture} aria-label="Capturar foto"><span/></button>}
        {phase === 'captured' && shot && <>
          <button type="button" className="button outline" onClick={retake}>Repetir</button>
          <button type="button" className="button" onClick={() => onCapture(shot.file)}>Usar foto</button>
        </>}
        {phase === 'error' && <>
          <button type="button" className="button outline" onClick={start}>Reintentar</button>
          <button type="button" className="button" onClick={onPickFile}>Elegir foto</button>
        </>}
      </footer>
    </div>
  </div>
}
