import { useEffect, useRef, useState, type FormEvent, type KeyboardEvent } from 'react'
import { AnswerText } from './AnswerText'
import { ask, get, warmUp, type Citation, type DocumentRecord, type Example, type Message, type Session } from './api'
import { formatDate, pages, ROLE_NAMES } from './format'

/** A question with everything that came back for it. */
type Turn = {
  key: string
  question: string
  /** The answer while it is written. */
  text: string
  answer?: Message
  failure?: string
  /** An example has an expected answer, which can be compared after the system has answered. */
  example?: Example
}

function toTurns(messages: Message[]): Turn[] {
  const turns: Turn[] = []
  for (const message of messages) {
    const last = turns.at(-1)
    if (message.sender === 'user') turns.push({ key: `m${message.id}`, question: message.text, text: '' })
    else if (last) last.answer = message
  }
  return turns
}

type Props = {
  session: Session
  documents: DocumentRecord[]
  /** Why no question can be asked right now, for example because the model is not running. */
  blocked: string | null
  onOpenSource: (citation: Citation) => void
  onInspect: (messageId: number) => void
  onFailure: () => void
}

export function Chat({ session, documents, blocked, onOpenSource, onInspect, onFailure }: Props) {
  const [turns, setTurns] = useState(() => toTurns(session.messages))
  const [examples, setExamples] = useState<Example[]>([])
  const [draft, setDraft] = useState('')
  const running = useRef<AbortController | null>(null)
  const lastTurn = useRef<HTMLLIElement>(null)

  const last = turns.at(-1)
  const isWriting = last !== undefined && !last.answer && !last.failure
  const isDisabled = isWriting || blocked !== null

  useEffect(() => {
    const controller = new AbortController()
    get<Example[]>('examples', controller.signal).then(setExamples, () => {})
    warmUp()
    return () => {
      controller.abort()
      running.current?.abort()
    }
  }, [])

  // A new question moves to the top, so that the answer can be read from its beginning.
  const lastKey = last?.key
  useEffect(() => {
    if (lastKey) lastTurn.current?.scrollIntoView?.({ block: 'start' })
  }, [lastKey])

  async function send(question: string, example?: Example) {
    const controller = new AbortController()
    running.current = controller
    const key = crypto.randomUUID()
    const update = (change: (turn: Turn) => Partial<Turn>) => {
      if (controller.signal.aborted) return
      setTurns((all) => all.map((turn) => (turn.key === key ? { ...turn, ...change(turn) } : turn)))
    }
    setTurns((all) => [...all.filter((turn) => !turn.failure), { key, question, text: '', example }])
    try {
      const { message_id: id, ...event } = await ask(
        question,
        (piece) => update((turn) => ({ text: turn.text + piece })),
        controller.signal,
      )
      update(() => ({ answer: { ...event, id, sender: 'assistant', withheld: false } }))
    } catch (error) {
      if (controller.signal.aborted) return
      const failure = error instanceof Error ? error.message : 'The answer could not be completed'
      update(() => ({ failure }))
      onFailure()
    }
  }

  function submit(event: FormEvent) {
    event.preventDefault()
    const question = draft.trim()
    if (!question || isDisabled) return
    setDraft('')
    void send(question)
  }

  function submitOnEnter(event: KeyboardEvent<HTMLTextAreaElement>) {
    if (event.key === 'Enter' && !event.shiftKey && !event.nativeEvent.isComposing) submit(event)
  }

  return (
    <div className="flex h-full flex-col">
      <div className="min-h-0 flex-1 overflow-y-auto">
        <div className="mx-auto h-full max-w-3xl px-5">
          {turns.length === 0 ? (
            <Start
              session={session}
              documentCount={documents.length}
              examples={examples}
              disabled={isDisabled}
              onPick={(example) => void send(example.question, example)}
            />
          ) : (
            <ol className="h-full">
              {turns.map((turn) => (
                <li
                  key={turn.key}
                  ref={turn === last ? lastTurn : undefined}
                  className="space-y-5 py-8 last:min-h-full"
                >
                  <h2 className="text-lg font-semibold wrap-anywhere">{turn.question}</h2>
                  {turn.answer && (
                    <Answer
                      message={turn.answer}
                      documents={documents}
                      onOpenSource={onOpenSource}
                      onInspect={onInspect}
                    />
                  )}
                  {turn.answer && turn.example && (
                    <Expected
                      example={turn.example}
                      disabled={isDisabled}
                      onFollowUp={turn === last ? (question) => void send(question) : undefined}
                    />
                  )}
                  {turn.failure && (
                    <div role="alert" className="border-l-4 border-warning pl-4">
                      <p>{turn.failure}.</p>
                      <button
                        type="button"
                        className="mt-2 underline underline-offset-4"
                        onClick={() => void send(turn.question, turn.example)}
                      >
                        Ask again
                      </button>
                    </div>
                  )}
                  {turn === last && isWriting && (
                    <div aria-busy="true">
                      {turn.text ? (
                        <AnswerText text={turn.text} />
                      ) : (
                        <p className="text-muted">Searching the documents…</p>
                      )}
                    </div>
                  )}
                </li>
              ))}
            </ol>
          )}
        </div>
      </div>

      <form onSubmit={submit} className="border-t border-line py-4">
        <div className="mx-auto max-w-3xl px-5">
          {blocked && (
            <p role="status" className="mb-3 text-warning">
              {blocked}
            </p>
          )}
          <div className="flex items-end gap-3">
            <textarea
              aria-label="Your question"
              className="field-sizing-content max-h-40 min-h-11 flex-1 resize-none rounded-md border border-line bg-raised px-3 py-2.5 placeholder:text-muted disabled:opacity-60"
              rows={1}
              maxLength={1000}
              placeholder="Ask a question in English"
              value={draft}
              disabled={blocked !== null}
              onFocus={warmUp}
              onChange={(event) => setDraft(event.target.value)}
              onKeyDown={submitOnEnter}
            />
            <button
              type="submit"
              className="min-h-11 rounded-md bg-ink px-5 font-medium text-page disabled:opacity-40"
              disabled={!draft.trim() || isDisabled}
            >
              Ask
            </button>
          </div>
        </div>
      </form>
    </div>
  )
}

type StartProps = {
  session: Session
  documentCount: number
  examples: Example[]
  disabled: boolean
  onPick: (example: Example) => void
}

function Start({ session, documentCount, examples, disabled, onPick }: StartProps) {
  return (
    <div className="py-8">
      <h1 className="text-2xl font-semibold tracking-tight">Ask the company documents</h1>
      <p className="mt-3 max-w-prose text-muted">
        You are asking as {ROLE_NAMES[session.role]}. This role can read {documentCount} documents, and
        every answer names its source. In this fictional company, today is {formatDate(session.today)}.
      </p>
      {examples.length > 0 && (
        <section className="mt-10">
          <h2 className="font-medium">Examples for this role</h2>
          <ul className="mt-3 divide-y divide-line border-y border-line">
            {examples.map((example) => (
              <li key={example.id}>
                <button
                  type="button"
                  className="w-full py-3 text-left hover:bg-panel disabled:opacity-50"
                  disabled={disabled}
                  onClick={() => onPick(example)}
                >
                  <span className="block">{example.question}</span>
                  <span className="mt-0.5 block text-sm text-muted">{example.shows}</span>
                </button>
              </li>
            ))}
          </ul>
        </section>
      )}
    </div>
  )
}

type AnswerProps = {
  message: Message
  documents: DocumentRecord[]
  onOpenSource: (citation: Citation) => void
  onInspect: (messageId: number) => void
}

function Answer({ message, documents, onOpenSource, onInspect }: AnswerProps) {
  if (message.withheld) {
    return (
      <p className="text-muted">
        This answer is hidden, because your role may no longer read one of its documents.
      </p>
    )
  }
  return (
    <div className="space-y-4">
      {message.completed_question && (
        <p className="text-sm text-muted">Understood as: {message.completed_question}</p>
      )}
      <AnswerText text={message.text} citations={message.citations} onOpen={onOpenSource} />
      {message.outcome === 'unverified' && (
        <p role="note" className="border-l-4 border-warning pl-4 text-warning">
          This answer names no valid source. Check it before you rely on it.
        </p>
      )}
      {message.cut_off && (
        <p role="note" className="text-warning">
          The answer reached its maximum length and may be incomplete.
        </p>
      )}
      {message.citations.length > 0 && (
        <ul aria-label="Sources" className="space-y-1.5">
          {message.citations.map((citation) => (
            <li key={citation.number}>
              <Source
                citation={citation}
                updated={documents.find((d) => d.id === citation.document_id)?.last_updated_date}
                onOpen={() => onOpenSource(citation)}
              />
            </li>
          ))}
        </ul>
      )}
      <button
        type="button"
        className="text-sm text-muted underline underline-offset-4 hover:text-ink"
        onClick={() => onInspect(message.id)}
      >
        How this answer was found
      </button>
    </div>
  )
}

type SourceProps = { citation: Citation; updated?: string; onOpen: () => void }

function Source({ citation, updated, onOpen }: SourceProps) {
  return (
    <button
      type="button"
      className="flex w-full items-baseline gap-3 rounded-md border border-line px-3 py-2 text-left hover:border-ink"
      onClick={onOpen}
    >
      <span className="source-number">{citation.number}</span>
      <span className="min-w-0">
        <span className="block font-medium">
          {citation.title}
          {citation.status === 'superseded' && (
            <span className="ml-2 text-sm font-normal text-warning">No longer valid</span>
          )}
        </span>
        <span className="block text-sm text-muted">
          {citation.section}, {pages(citation.start_page, citation.end_page)}, version {citation.version}
          {updated && `, updated ${formatDate(updated)}`}
        </span>
      </span>
    </button>
  )
}

type ExpectedProps = {
  example: Example
  disabled: boolean
  /** Only the last question can be continued. */
  onFollowUp?: (question: string) => void
}

function Expected({ example, disabled, onFollowUp }: ExpectedProps) {
  const [expected, setExpected] = useState<string | null>(null)

  useEffect(() => {
    const controller = new AbortController()
    get<{ expected: string }>(`examples/${example.id}/expected`, controller.signal).then(
      (body) => setExpected(body.expected),
      () => {},
    )
    return () => controller.abort()
  }, [example.id])

  const followUp = example.follow_up
  return (
    <>
      {expected && (
        <section className="rounded-md bg-panel px-4 py-3">
          <h3 className="font-medium">Expected answer</h3>
          <p className="mt-1">{expected}</p>
          <p className="mt-2 text-sm text-muted">
            Written for the test set, and never given to the system. Compare both yourself.
          </p>
        </section>
      )}
      {followUp && onFollowUp && (
        <button
          type="button"
          className="rounded-md border border-line px-3 py-2 text-left hover:border-ink disabled:opacity-50"
          disabled={disabled}
          onClick={() => onFollowUp(followUp)}
        >
          Ask next: {followUp}
        </button>
      )}
    </>
  )
}
