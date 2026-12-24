export type Role = 'employee' | 'hr' | 'engineer'

export type ServiceStatus = { ok: boolean; detail: string }
export type Health = { database: ServiceStatus; model: ServiceStatus; reranker: ServiceStatus }

export type Citation = {
  number: number
  document_id: string
  position: number
  title: string
  version: string
  status: 'active' | 'superseded'
  section: string
  start_page: number
  end_page: number
}

export type Outcome = 'answered' | 'not_found' | 'unverified'

export type Message = {
  id: number
  sender: 'user' | 'assistant'
  text: string
  outcome: Outcome | null
  cut_off: boolean
  citations: Citation[]
  withheld: boolean
  /** What was searched for, if a follow-up question had to be completed. Only for answers. */
  completed_question: string | null
}

/** `conversation` differs for every conversation, but does not open it. */
export type Session = { conversation: string; role: Role; today: string; messages: Message[] }

export type Example = { id: string; shows: string; question: string; follow_up: string | null }

export type DocumentRecord = {
  id: string
  title: string
  department: string
  author: string
  version: string
  status: 'active' | 'superseded'
  access: 'all' | 'hr' | 'engineering'
  locations: string[]
  last_updated_date: string
  effective_from: string
  effective_to: string | null
}

export type DocumentDetails = DocumentRecord & {
  related: { id: string; title: string; kind: 'related' | 'supersedes' | 'superseded_by' }[]
}

/** A part of a PDF page in points, measured from the top left corner. */
export type Area = { page: number; x0: number; top: number; x1: number; bottom: number }

export type Passage = { section: string; start_page: number; end_page: number; areas: Area[] }

/** How an answer came about. */
export type Trace = {
  question: string
  completed_question: string | null
  allowed_access: DocumentRecord['access'][]
  period: [string, string] | null
  passages: (Citation & {
    similarity: number
    /** Place in the search, if the reranking model ordered the passages. */
    found_at: number | null
    content: string
    cited: boolean
  })[]
  invalid_markers: number[]
  embedding_model: string
  reranker_model: string | null
  llm_model: string
  prompt_tokens: number
  answer_tokens: number
  seconds: {
    completing?: number
    embedding: number
    search: number
    reranking?: number
    first_piece: number
    answer: number
  }
  index_is_newer: boolean
}

export type AnswerEvent = {
  type: 'answer'
  message_id: number
  text: string
  outcome: Outcome
  cut_off: boolean
  citations: Citation[]
  completed_question: string | null
}
type ChatEvent = { type: 'piece'; text: string } | AnswerEvent | { type: 'error'; text: string }

export class ApiError extends Error {
  readonly status: number

  constructor(status: number, message: string) {
    super(message)
    this.status = status
  }
}

async function request(path: string, init?: RequestInit): Promise<Response> {
  const response = await fetch(`/api/${path}`, init)
  if (!response.ok) {
    const body = await response.json().catch(() => null)
    const detail = typeof body?.detail === 'string' ? body.detail : 'The backend is not available'
    throw new ApiError(response.status, detail)
  }
  return response
}

export async function get<T>(path: string, signal?: AbortSignal): Promise<T> {
  return (await request(path, { signal })).json()
}

function post(path: string, body: object, signal?: AbortSignal): Promise<Response> {
  return request(path, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
    signal,
  })
}

/** Starts a new conversation. The server stores the role, the browser cannot change it later. */
export async function startSession(role: Role): Promise<Session> {
  await post('session', { role })
  return get<Session>('session')
}

/** The running conversation, or a new one if there is none. */
export async function loadSession(): Promise<Session> {
  try {
    return await get<Session>('session')
  } catch (error) {
    if (error instanceof ApiError && error.status === 401) return startSession('employee')
    throw error
  }
}

/** Loads the models before the question is sent, because the first load takes some seconds. */
export function warmUp() {
  post('models/load', {}).catch(() => {})
}

/** Asks a question. `onPiece` receives the text while it is written, the result is the checked answer. */
export async function ask(
  question: string,
  onPiece: (piece: string) => void,
  signal: AbortSignal,
): Promise<AnswerEvent> {
  const response = await post('chat', { question }, signal)
  const reader = response.body!.pipeThrough(new TextDecoderStream()).getReader()
  let rest = ''
  for (;;) {
    const { done, value } = await reader.read()
    if (done) break
    const lines = (rest + value).split('\n')
    rest = lines.pop()!
    for (const line of lines) {
      const event: ChatEvent = JSON.parse(line)
      if (event.type === 'piece') onPiece(event.text)
      else if (event.type === 'answer') return event
      else throw new Error(event.text)
    }
  }
  throw new Error('The answer could not be completed')
}
