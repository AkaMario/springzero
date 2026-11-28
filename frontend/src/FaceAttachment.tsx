import { useEffect, useRef, useState } from 'react'
import type { ChangeEvent } from 'react'
import { createFaceService } from './faces'
import type { RecognizedPerson } from './faces'
import { configuredUrl } from './services'
import './FaceAttachment.css'

const faceService = configuredUrl ? createFaceService(configuredUrl) : null
const imageTypes = ['image/jpeg', 'image/png', 'image/webp']

export function FaceAttachment({ userId, onClose }: { userId: string; onClose: () => void }) {
  const [mode, setMode] = useState<'recognize' | 'enroll'>('recognize')
  const [image, setImage] = useState<File | null>(null)
  const [preview, setPreview] = useState('')
  const [name, setName] = useState('')
  const [consent, setConsent] = useState(false)
  const [camera, setCamera] = useState(false)
  const [opening, setOpening] = useState(false)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [people, setPeople] = useState<RecognizedPerson[] | null>(null)
  const [savedName, setSavedName] = useState('')
  const video = useRef<HTMLVideoElement>(null)
  const stream = useRef<MediaStream | null>(null)
  const cameraGeneration = useRef(0)
  const request = useRef<AbortController | null>(null)
  const previewUrl = useRef('')

  function stopCamera() {
    cameraGeneration.current++
    stream.current?.getTracks().forEach((track) => track.stop())
    stream.current = null
    if (video.current) video.current.srcObject = null
  }

  useEffect(() => () => {
    stopCamera()
    request.current?.abort()
    if (previewUrl.current) URL.revokeObjectURL(previewUrl.current)
  }, [])

  function replaceImage(file: File | null) {
    if (previewUrl.current) URL.revokeObjectURL(previewUrl.current)
    previewUrl.current = file ? URL.createObjectURL(file) : ''
    setPreview(previewUrl.current)
    setImage(file)
  }

  async function openCamera() {
    setError('')
    if (!navigator.mediaDevices?.getUserMedia) {
      setError('La cámara no está disponible. Usa HTTPS o localhost, o selecciona una imagen.')
      return
    }
    stopCamera()
    setCamera(false)
    const current = cameraGeneration.current
    setOpening(true)
    try {
      const next = await navigator.mediaDevices.getUserMedia({ video: { facingMode: 'user' }, audio: false })
      if (current !== cameraGeneration.current) { next.getTracks().forEach((track) => track.stop()); return }
      stream.current = next
      replaceImage(null)
      setConsent(false)
      setPeople(null)
      setSavedName('')
      setCamera(true)
    } catch (reason) {
      if (current === cameraGeneration.current) {
        setError(reason instanceof DOMException && reason.name === 'NotAllowedError'
          ? 'El navegador no tiene permiso para usar la cámara. Puedes habilitarlo o seleccionar una imagen.'
          : 'No se pudo abrir la cámara. Comprueba que esté disponible o selecciona una imagen.')
      }
    } finally {
      if (current === cameraGeneration.current) setOpening(false)
    }
  }

  useEffect(() => {
    if (camera && video.current && stream.current) video.current.srcObject = stream.current
  }, [camera])

  function chooseFile(event: ChangeEvent<HTMLInputElement>) {
    const file = event.target.files?.[0]
    event.target.value = ''
    if (!file) return
    if (!imageTypes.includes(file.type)) { setError('Selecciona una imagen JPEG, PNG o WebP.'); return }
    stopCamera()
    setCamera(false)
    setOpening(false)
    replaceImage(file)
    setConsent(false)
    setPeople(null)
    setSavedName('')
    setError('')
  }

  async function takePhoto() {
    const element = video.current
    if (!element?.videoWidth || !element.videoHeight) { setError('La cámara todavía no está lista. Inténtalo de nuevo.'); return }
    const canvas = document.createElement('canvas')
    const scale = Math.min(1, 1280 / Math.max(element.videoWidth, element.videoHeight))
    canvas.width = Math.max(1, Math.round(element.videoWidth * scale))
    canvas.height = Math.max(1, Math.round(element.videoHeight * scale))
    const context = canvas.getContext('2d')
    if (!context) { setError('No se pudo preparar la fotografía.'); return }
    context.drawImage(element, 0, 0, canvas.width, canvas.height)
    const current = cameraGeneration.current
    const blob = await new Promise<Blob | null>((resolve) => canvas.toBlob(resolve, 'image/jpeg', 0.9))
    if (current !== cameraGeneration.current) return
    if (!blob) { setError('No se pudo capturar la fotografía.'); return }
    stopCamera()
    setCamera(false)
    replaceImage(new File([blob], 'captura.jpg', { type: 'image/jpeg' }))
    setConsent(false)
    setError('')
  }

  function changeMode(next: 'recognize' | 'enroll') {
    setMode(next)
    setConsent(false)
    setPeople(null)
    setSavedName('')
    setError('')
  }

  async function submit() {
    if (!faceService || !image || !consent || busy || opening || (mode === 'enroll' && !name.trim())) return
    const controller = new AbortController()
    request.current = controller
    setBusy(true)
    setError('')
    setPeople(null)
    setSavedName('')
    try {
      if (mode === 'recognize') {
        const result = await faceService.recognize(userId, image, controller.signal)
        if (!controller.signal.aborted) setPeople(result)
      } else {
        const result = await faceService.enroll(userId, name.trim(), image, controller.signal)
        if (!controller.signal.aborted) setSavedName(result)
      }
    } catch (reason) {
      if (!controller.signal.aborted) setError(reason instanceof Error ? reason.message : 'No se pudo procesar la imagen.')
    } finally {
      if (!controller.signal.aborted) { setBusy(false); request.current = null }
    }
  }

  return <section className="face-attachment" aria-label="Personas por foto">
    <div className="face-heading"><div><h3>Personas por foto</h3><p>Busca entre las personas registradas para <strong>{userId}</strong>.</p></div><button type="button" className="face-close" onClick={onClose} aria-label="Cerrar personas por foto">×</button></div>
    {!faceService ? <p className="face-notice">Esta función necesita un backend configurado y reconocimiento facial activado. El modo demo no procesa fotos.</p> : <>
      <div className="face-modes" role="group" aria-label="Acción con la foto"><button type="button" aria-pressed={mode === 'recognize'} onClick={() => changeMode('recognize')} disabled={busy}>Buscar persona</button><button type="button" aria-pressed={mode === 'enroll'} onClick={() => changeMode('enroll')} disabled={busy}>Registrar persona</button></div>
      <p className="face-notice">Usa fotos solo con consentimiento. El identificador no tiene contraseña: no uses datos reales o sensibles en esta demo. {mode === 'recognize' ? 'El backend indica que no guarda la foto de búsqueda.' : 'El registro guarda la foto y datos faciales en el backend.'}</p>
      <div className="face-source"><button type="button" className="button outline" onClick={() => void openCamera()} disabled={busy || opening}>{opening ? 'Abriendo cámara…' : 'Abrir cámara'}</button><label className={`button outline face-file${busy ? ' disabled' : ''}`}>Elegir imagen<input type="file" accept="image/jpeg,image/png,image/webp" onChange={chooseFile} disabled={busy}/></label></div>
      {camera && <div className="face-preview"><video ref={video} autoPlay playsInline muted aria-label="Vista previa de la cámara"/><div className="face-preview-actions"><button type="button" className="button" onClick={() => void takePhoto()}>Tomar foto</button><button type="button" className="button outline" onClick={() => { stopCamera(); setCamera(false) }}>Apagar cámara</button></div></div>}
      {image && preview && <div className="face-preview"><img src={preview} alt="Vista previa de la imagen seleccionada"/><p>{image.name}</p><button type="button" className="face-remove" disabled={busy} onClick={() => { replaceImage(null); setConsent(false); setPeople(null); setSavedName('') }}>Quitar imagen</button></div>}
      {mode === 'enroll' && <label className="face-name">Nombre de la persona<input value={name} onChange={(event) => setName(event.target.value)} maxLength={80} placeholder="Ej. Ana" disabled={busy}/><small>La foto debe mostrar exactamente una cara.</small></label>}
      {image && <label className="face-consent"><input type="checkbox" checked={consent} onChange={(event) => setConsent(event.target.checked)} disabled={busy}/><span>Confirmo que tengo consentimiento para procesar esta imagen.</span></label>}
      <button type="button" className="face-submit" onClick={() => void submit()} disabled={!image || !consent || busy || opening || (mode === 'enroll' && !name.trim())}>{busy ? 'Procesando imagen…' : mode === 'recognize' ? 'Buscar en mis personas' : 'Registrar persona'}</button>
      {busy && <p className="face-status" role="status">Procesando la foto en el backend… {mode === 'enroll' && 'Cerrar el panel no garantiza que se cancele el registro.'}</p>}
      {error && <p className="face-error" role="alert">{error}</p>}
      {savedName && <p className="face-result" role="status">Se registró a {savedName} para este usuario.</p>}
      {people && <div className="face-result" role="status"><strong>Resultado de la búsqueda</strong>{people.length === 0 ? <p>No se encontraron personas en la respuesta.</p> : <ul>{people.map((person, index) => <li key={index}>{person.name ? `Posible coincidencia: ${person.name}` : 'Persona no reconocida'}</li>)}</ul>}<p>Las coincidencias pueden ser incorrectas. Verifica antes de actuar.</p></div>}
    </>}
  </section>
}
