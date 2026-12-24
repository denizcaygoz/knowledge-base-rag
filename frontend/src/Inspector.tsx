import { useEffect, useState, type ReactNode } from 'react'
import { get, type Citation, type Trace } from './api'
import { formatDate, pages } from './format'

const ACCESS_LEVELS: Record<Trace['allowed_access'][number], string> = {
  all: 'documents for all employees',
  hr: 'documents for HR',
  engineering: 'documents for engineers',
}

type Props = { messageId: number; onOpenSource: (citation: Citation) => void }

/** Shows how an answer was found. Give it a new key for every answer. */
export function Inspector({ messageId, onOpenSource }: Props) {
  const [trace, setTrace] = useState<Trace | null>(null)
  const [problem, setProblem] = useState(false)

  useEffect(() => {
    const controller = new AbortController()
    get<Trace>(`traces/${messageId}`, controller.signal).then(setTrace, () => {
      if (!controller.signal.aborted) setProblem(true)
    })
    return () => controller.abort()
  }, [messageId])

  if (problem) return <p role="alert">The details of this answer are not available.</p>
  if (!trace) return <p className="text-muted">Loading…</p>
  const { seconds } = trace
  const writing = seconds.answer - seconds.first_piece
  return (
    <div className="space-y-8">
      <section>
        <h2 className="text-lg font-semibold">How this answer was found</h2>
        <dl className="mt-3 space-y-3">
          <Entry name="Question">{trace.question}</Entry>
          {trace.completed_question && (
            <Entry name="Completed from the conversation, and searched for">
              {trace.completed_question}
            </Entry>
          )}
          <Entry name="Searched in">
            {trace.allowed_access.map((level) => ACCESS_LEVELS[level]).join(' and ')}
          </Entry>
          <Entry name="Time">
            {trace.period
              ? `Current documents, and old ones that were valid ${describePeriod(trace.period)}`
              : 'Only documents that are valid today'}
          </Entry>
        </dl>
      </section>

      <section>
        <h3 className="font-semibold">Passages the model received</h3>
        <p className="mt-1 max-w-prose text-sm text-muted">
          {trace.reranker_model
            ? 'The search found these passages by similarity. Then a second model read each one together with the question and put them in this order.'
            : 'The passages are in the order of the search, the most similar one first.'}
        </p>
        <p className="mt-1 max-w-prose text-sm text-muted">
          Yellow numbers are cited in the answer. Similarity says how close the text is to the question. It
          does not say how likely the answer is to be correct.
        </p>
        {trace.index_is_newer && (
          <p className="mt-2 text-sm text-warning">
            The documents were read again after this answer, so the texts below may have changed.
          </p>
        )}
        <ol className="mt-3 divide-y divide-line border-y border-line">
          {trace.passages.map((passage) => (
            <li key={passage.number} className="py-3">
              <div className="flex items-baseline gap-3">
                <span className={passage.cited ? 'source-number' : 'source-number source-unused'}>
                  {passage.number}
                </span>
                <div className="min-w-0 flex-1">
                  <button
                    type="button"
                    className="text-left font-medium underline-offset-4 hover:underline"
                    onClick={() => onOpenSource(passage)}
                  >
                    {passage.title}
                  </button>
                  {passage.status === 'superseded' && (
                    <span className="ml-2 text-sm text-warning">No longer valid</span>
                  )}
                  <p className="text-sm text-muted">
                    {passage.section}, {pages(passage.start_page, passage.end_page)}
                  </p>
                  {passage.found_at && passage.found_at !== passage.number && (
                    <p className="text-sm text-muted">Place {passage.found_at} in the search</p>
                  )}
                  <details className="mt-1 text-sm">
                    <summary className="text-muted">Text</summary>
                    <p className="mt-1 whitespace-pre-line wrap-anywhere">{passage.content}</p>
                  </details>
                </div>
                <span className="text-sm tabular-nums" title="Similarity">
                  {passage.similarity.toFixed(2)}
                </span>
              </div>
            </li>
          ))}
        </ol>
        {trace.invalid_markers.length > 0 && (
          <p className="mt-3 text-sm text-warning">
            The model also named sources that do not exist ({trace.invalid_markers.join(', ')}). They were
            removed from the answer.
          </p>
        )}
      </section>

      <section>
        <h3 className="font-semibold">Time and models</h3>
        <dl className="mt-3 grid grid-cols-[auto_1fr] gap-x-6 gap-y-1.5 text-sm">
          {!!seconds.completing && (
            <Row name="Completing the question">{inSeconds(seconds.completing)}</Row>
          )}
          <Row name="Question to numbers">
            {inSeconds(seconds.embedding)} with {trace.embedding_model}
          </Row>
          <Row name="Search">{inSeconds(seconds.search)}</Row>
          {trace.reranker_model && !!seconds.reranking && (
            <Row name="New order">
              {inSeconds(seconds.reranking)} with {trace.reranker_model}
            </Row>
          )}
          <Row name="First word">
            {inSeconds(seconds.first_piece)}, after reading {trace.prompt_tokens} tokens
          </Row>
          <Row name="Whole answer">
            {inSeconds(seconds.answer)} with {trace.llm_model}
          </Row>
          <Row name="Speed">
            {trace.answer_tokens} tokens written
            {writing > 0 && `, ${Math.round(trace.answer_tokens / writing)} per second`}
          </Row>
        </dl>
        <p className="mt-3 text-sm text-muted">All models run on this computer.</p>
      </section>
    </div>
  )
}

/** A question with a word like "previous" covers all of the past. */
function describePeriod([start, end]: [string, string]): string {
  if (start < '1900') return 'at any time before'
  return `between ${formatDate(start)} and ${formatDate(end)}`
}

function inSeconds(value: number): string {
  return `${value < 0.1 ? value.toFixed(3) : value.toFixed(1)} s`
}

function Entry({ name, children }: { name: string; children: ReactNode }) {
  return (
    <div>
      <dt className="text-sm text-muted">{name}</dt>
      <dd>{children}</dd>
    </div>
  )
}

function Row({ name, children }: { name: string; children: ReactNode }) {
  return (
    <>
      <dt className="text-muted">{name}</dt>
      <dd className="tabular-nums">{children}</dd>
    </>
  )
}
