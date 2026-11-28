import { after, test } from 'node:test'
import assert from 'node:assert/strict'
import { createElement } from 'react'
import { renderToStaticMarkup } from 'react-dom/server'
import { join } from 'node:path'
import { createServer } from 'vite'

const server = await createServer({
  configFile: false,
  cacheDir: join(process.cwd(), 'node_modules', '.vite-message-test'),
  optimizeDeps: { noDiscovery: true },
  server: { middlewareMode: true },
})
const { MessageContent } = await server.ssrLoadModule('/src/MessageContent.tsx')
const { default: App } = await server.ssrLoadModule('/src/App.tsx')
after(() => server.close())

test('conversation opens with a message field and no creation step', () => {
  const html = renderToStaticMarkup(createElement(App))
  assert.match(html, /<textarea[^>]*id="message"/)
  assert.doesNotMatch(html, /Crear conversación|Inicia una conversación/)
})

test('agent replies render Markdown, line breaks and tables', () => {
  const text = '## Titulo\n\n**Importante**\n\n- Uno\n- Dos\n\n| A | B |\n|---|---|\n| 1 | 2 |\n\nLinea uno\nLinea dos'
  const html = renderToStaticMarkup(createElement(MessageContent, { text }))
  assert.match(html, /<h2>Titulo<\/h2>/)
  assert.match(html, /<strong>Importante<\/strong>/)
  assert.match(html, /<li>Uno<\/li>/)
  assert.match(html, /<table>/)
  assert.match(html, /Linea uno<br\/>/)
})

test('agent replies do not execute HTML or load external images', () => {
  const text = '<script>alert(1)</script>\n\n![foto](https://example.com/image.png)\n\n[seguro](https://example.com) [peligro](javascript:alert(1))'
  const html = renderToStaticMarkup(createElement(MessageContent, { text }))
  assert.doesNotMatch(html, /<script|<img|href="javascript:/i)
  assert.match(html, /<span>foto<\/span>/)
  assert.match(html, /href="https:\/\/example.com"[^>]*rel="noopener noreferrer"/)
})
