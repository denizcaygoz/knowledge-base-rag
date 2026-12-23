import { vi } from 'vitest'
import type { Role } from './api'

/** Plays the backend in tests. Every role has its own documents and answers. */
export function fakeServer() {
  const server = {
    role: null as Role | null,
    isRunning: true,
    modelIsRunning: true,
    /** What the model writes. A test can replace it. */
    answer: 'Berlin has **28** days [1].',
    outcome: 'answered',
    requests: [] as string[],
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
      return Response.json({ database: { ok: true, detail: 'PostgreSQL' }, model })
    }
    if (path === 'session' && init?.method === 'POST') {
      server.role = JSON.parse(String(init.body)).role
      return Response.json({ role: server.role })
    }
    if (!server.role) return Response.json({ detail: 'Choose a role first' }, { status: 401 })
    if (path === 'session') {
      return Response.json({ role: server.role, today: '2026-06-30', messages: [] })
    }
    if (path === 'documents') return Response.json(server.role === 'hr' ? [policy, bands] : [policy])
    if (path === 'examples') {
      const question = 'How many vacation days do I get?'
      return Response.json([{ id: 'Q01', shows: 'Depends on the office', question, follow_up: 'And in Lisbon?' }])
    }
    if (path === 'examples/Q01/expected') return Response.json({ expected: '28 days in Berlin.' })
    if (path === 'chat') return new Response(stream(init?.signal), { status: 200 })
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
        send({ type: 'answer', message_id: 7, text, outcome, cut_off: false, citations })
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

const source = {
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
