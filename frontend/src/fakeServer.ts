import { vi } from 'vitest'
import type { Citation, Role, Trace } from './api'

/** Plays the backend in tests. Every role has its own documents and answers. */
export function fakeServer() {
  const server = {
    role: null as Role | null,
    /** Grows with every new conversation. */
    conversation: 0,
    isRunning: true,
    modelIsRunning: true,
    /** What the model writes. A test can replace it. */
    answer: 'Berlin has **28** days [1].',
    outcome: 'answered',
    completed: null as string | null,
    requests: [] as string[],
    trace: structuredClone(trace),
    /** Lets a test decide when the answer is finished. */
    finish: Promise.resolve(),
  }

  async function handle(input: RequestInfo | URL, init?: RequestInit): Promise<Response> {
    const path = String(input).replace('/api/', '')
    server.requests.push(`${init?.method ?? 'GET'} ${path}`)
    if (!server.isRunning) return new Response(null, { status: 502 })
    if (path === 'health') {
      const model = server.modelIsRunning
        ? { ok: true, detail: 'test-model:1b' }
        : { ok: false, detail: 'Cannot connect to Ollama' }
      const reranker = { ok: true, detail: 'test-reranker' }
      return Response.json({ database: { ok: true, detail: 'PostgreSQL' }, model, reranker })
    }
    if (path === 'session' && init?.method === 'POST') {
      server.role = JSON.parse(String(init.body)).role
      server.conversation++
      return Response.json({ role: server.role })
    }
    if (!server.role) return Response.json({ detail: 'Choose a role first' }, { status: 401 })
    if (path === 'session') {
      const { conversation, role } = server
      return Response.json({ conversation: `c${conversation}`, role, today: '2026-06-30', messages: [] })
    }
    if (path === 'documents') return Response.json(server.role === 'hr' ? [policy, bands] : [policy])
    if (path === 'examples') {
      const question = 'How many vacation days do I get?'
      return Response.json([{ id: 'Q01', shows: 'Depends on the office', question, follow_up: 'And in Lisbon?' }])
    }
    if (path === 'models/load') return new Response(null, { status: 204 })
    if (path === 'examples/Q01/expected') return Response.json({ expected: '28 days in Berlin.' })
    if (path === 'chat') return new Response(stream(init?.signal), { status: 200 })
    if (path === 'documents/HR-003') {
      const old = { id: 'HR-002', title: 'Vacation Policy 2024', kind: 'supersedes' }
      return Response.json({ ...policy, related: [old] })
    }
    if (path === 'documents/HR-003/passages/2') {
      const areas = [{ page: 1, x0: 70, top: 100, x1: 200, bottom: 112 }]
      return Response.json({ section: '2. Entitlement', start_page: 1, end_page: 2, areas })
    }
    if (path === 'traces/7') return Response.json(server.trace)
    return Response.json({ detail: 'Not found' }, { status: 404 })
  }

  function stream(signal?: AbortSignal | null) {
    const encoder = new TextEncoder()
    const { answer: text, outcome } = server
    return new ReadableStream({
      async start(controller) {
        signal?.addEventListener('abort', () => controller.error(new DOMException('', 'AbortError')))
        const send = (event: object) =>
          controller.enqueue(encoder.encode(`${JSON.stringify(event)}\n`))
        send({ type: 'piece', text: text.slice(0, 9) })
        await server.finish
        if (signal?.aborted) return
        send({ type: 'piece', text: text.slice(9) })
        const citations = outcome === 'answered' ? [source] : []
        const completed_question = server.completed
        const answer = { message_id: 7, text, outcome, cut_off: false, citations, completed_question }
        send({ type: 'answer', ...answer })
        controller.close()
      },
    })
  }

  vi.stubGlobal('fetch', vi.fn(handle))
  return server
}

const policy = {
  id: 'HR-003',
  title: 'Vacation Policy 2026',
  department: 'People',
  author: 'Ines Hartwig',
  version: '2.0',
  status: 'active',
  access: 'all',
  locations: ['Berlin', 'Lisbon'],
  last_updated_date: '2025-12-01',
  effective_from: '2026-01-01',
  effective_to: null,
}
const bands = { ...policy, id: 'HR-101', title: 'Salary Bands', access: 'hr' }

const source: Citation = {
  number: 1,
  document_id: 'HR-003',
  position: 2,
  title: 'Vacation Policy 2026',
  version: '2.0',
  status: 'active',
  section: '2. Entitlement',
  start_page: 1,
  end_page: 2,
}

const trace: Trace = {
  question: 'How many days?',
  completed_question: null,
  allowed_access: ['all'],
  period: ['2025-01-01', '2025-12-31'],
  passages: [
    { ...source, similarity: 0.7812, found_at: 4, content: 'Berlin has 28 days.', cited: true },
    { ...source, number: 2, position: 5, similarity: 0.5, found_at: 2, content: 'Ask your manager.', cited: false },
  ],
  invalid_markers: [9],
  embedding_model: 'test-embedding:1b',
  reranker_model: 'test-reranker',
  llm_model: 'test-model:1b',
  prompt_tokens: 900,
  answer_tokens: 50,
  seconds: { embedding: 0.021, search: 0.01, reranking: 0.2, first_piece: 0.5, answer: 1.5 },
  index_is_newer: false,
}
