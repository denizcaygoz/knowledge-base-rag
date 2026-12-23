import Markdown from 'react-markdown'
import type { Citation } from './api'
import { plainFormulas } from './format'

const ELEMENTS = ['p', 'strong', 'em', 'ul', 'ol', 'li', 'code', 'a', 'br', 'h1', 'h2', 'h3', 'h4']
const SOURCE = /^#source-(\d+)$/

type Props = {
  text: string
  /** Missing while the answer is written, because its sources are not checked yet. */
  citations?: Citation[]
  onOpen?: (citation: Citation) => void
}

/**
 * Shows an answer. Images are never loaded and links are plain text: an instruction hidden in a
 * document could otherwise send the question to a foreign server, just by showing an image.
 */
export function AnswerText({ text, citations = [], onOpen }: Props) {
  const linked = plainFormulas(text).replace(/\[(\d+)\]/g, '[$1](#source-$1)')
  return (
    <div className="answer">
      <Markdown
        allowedElements={ELEMENTS}
        unwrapDisallowed
        components={{
          a({ href, children }) {
            const number = Number(SOURCE.exec(href ?? '')?.[1])
            const citation = citations.find((source) => source.number === number)
            if (!citation) {
              return number ? <span className="text-muted">[{number}]</span> : <>{children}</>
            }
            return (
              <button
                type="button"
                className="source-number mx-0.5 align-baseline hover:brightness-95"
                aria-label={`Open source ${number}: ${citation.title}, ${citation.section}`}
                onClick={() => onOpen?.(citation)}
              >
                {number}
              </button>
            )
          },
        }}
      >
        {linked}
      </Markdown>
    </div>
  )
}
