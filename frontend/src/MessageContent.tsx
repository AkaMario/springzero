import Markdown from 'react-markdown'
import remarkBreaks from 'remark-breaks'
import remarkGfm from 'remark-gfm'

export function MessageContent({ text }: { text: string }) {
  return <div className="answer-markdown"><Markdown
    remarkPlugins={[remarkGfm, remarkBreaks]}
    skipHtml
    components={{
      a: ({ node: _node, ...props }) => <a {...props} target="_blank" rel="noopener noreferrer"/>,
      img: ({ alt }) => <span>{alt}</span>,
    }}
  >{text}</Markdown></div>
}
