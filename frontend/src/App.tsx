import { useCallback, useEffect, useRef, useState } from 'react'
import {
  get,
  loadSession,
  startSession,
  type DocumentRecord,
  type Health,
  type Role,
  type Session,
} from './api'
import { ROLE_NAMES } from './format'
import { Workspace, type View } from './Workspace'

/** Everything that belongs to one conversation. It is replaced as a whole when the role changes. */
type Conversation = { id: number; session: Session; documents: DocumentRecord[] }

let lastId = 0

async function openConversation(session: Promise<Session>): Promise<Conversation> {
  const loaded = await session
  return { id: ++lastId, session: loaded, documents: await get<DocumentRecord[]>('documents') }
}

export default function App() {
  const [conversation, setConversation] = useState<Conversation | null>(null)
  const [view, setView] = useState<View>('chat')
  const [problem, setProblem] = useState<string | null>(null)
  const [health, setHealth] = useState<Health | null>(null)
  const latest = useRef(0)

  const checkHealth = useCallback(() => {
    get<Health>('health').then(setHealth, () => setHealth(null))
  }, [])

  const open = useCallback(
    (session: Promise<Session>) => {
      const attempt = ++latest.current
      checkHealth()
      openConversation(session).then(
        (opened) => attempt === latest.current && setConversation(opened),
        (error: Error) => attempt === latest.current && setProblem(error.message),
      )
    },
    [checkHealth],
  )

  /** Nothing of the previous conversation stays on the screen while the next one is loading. */
  const replace = useCallback(
    (session: Promise<Session>) => {
      setConversation(null)
      setProblem(null)
      open(session)
    },
    [open],
  )

  useEffect(() => open(loadSession()), [open])

  const role = conversation?.session.role
  const shown = conversation?.session.conversation
  useEffect(() => {
    // Another tab may have started a new conversation, because all tabs share one session.
    async function compareConversation() {
      if (document.visibilityState !== 'visible' || !shown) return
      const session = await get<Session>('session').catch(() => null)
      if (session && session.conversation !== shown) replace(Promise.resolve(session))
    }
    document.addEventListener('visibilitychange', compareConversation)
    return () => document.removeEventListener('visibilitychange', compareConversation)
  }, [shown, replace])

  return (
    <div className="flex h-dvh flex-col">
      <header className="flex flex-wrap items-center gap-x-6 gap-y-2 border-b border-line px-5 py-2.5">
        <p className="font-semibold">Brackenlane Knowledge Base</p>
        <nav aria-label="Pages" className="flex gap-4">
          {(['chat', 'documents'] as const).map((page) => (
            <button
              key={page}
              type="button"
              aria-current={view === page ? 'page' : undefined}
              className="border-b-2 border-transparent py-1 text-sm text-muted hover:text-ink aria-[current]:border-ink aria-[current]:text-ink"
              onClick={() => setView(page)}
            >
              {page === 'chat' ? 'Chat' : 'Documents'}
            </button>
          ))}
        </nav>
        <div className="ml-auto flex flex-wrap items-center gap-x-6 gap-y-2">
          <ModelStatus health={health} />
          <RoleSwitch role={role} onChange={(next) => replace(startSession(next))} />
          <button
            type="button"
            className="rounded-md border border-line px-3 py-1.5 text-sm hover:border-ink disabled:opacity-50"
            disabled={!role}
            onClick={() => {
              if (role) replace(startSession(role))
              setView('chat')
            }}
          >
            New conversation
          </button>
        </div>
      </header>
      <main className="min-h-0 flex-1">
        {conversation && (
          <Workspace
            key={conversation.id}
            session={conversation.session}
            documents={conversation.documents}
            view={view}
            blocked={blockedReason(health)}
            onFailure={checkHealth}
          />
        )}
        {!conversation && !problem && <p className="p-8 text-muted">Loading…</p>}
        {problem && (
          <div role="alert" className="mx-auto max-w-3xl px-5 py-8">
            <p className="font-medium">{problem}.</p>
            <p className="mt-1 text-muted">
              Start the database with “make db” and the backend with “make backend”.
            </p>
            <button
              type="button"
              className="mt-4 rounded-md bg-ink px-4 py-2 font-medium text-page"
              onClick={() => replace(loadSession())}
            >
              Try again
            </button>
          </div>
        )}
      </main>
    </div>
  )
}

function blockedReason(health: Health | null): string | null {
  if (!health || health.model.ok) return null
  return `The language model is not available (${health.model.detail}). You can still read the documents.`
}

function ModelStatus({ health }: { health: Health | null }) {
  if (!health) return null
  return (
    <p
      className={`text-sm text-muted ${health.model.ok ? 'max-sm:hidden' : ''}`}
      title={health.model.detail}
    >
      Local model{' '}
      {health.model.ok ? (
        <span className="text-good">running</span>
      ) : (
        <span className="text-warning">not available</span>
      )}
    </p>
  )
}

function RoleSwitch({ role, onChange }: { role?: Role; onChange: (role: Role) => void }) {
  return (
    <fieldset className="flex items-center gap-2 text-sm" disabled={!role}>
      <legend className="float-left mr-2 text-muted">Role</legend>
      <div className="flex rounded-md border border-line p-0.5">
        {(Object.keys(ROLE_NAMES) as Role[]).map((option) => (
          <label
            key={option}
            className="rounded px-2.5 py-1 has-checked:bg-ink has-checked:text-page has-focus-visible:outline-2 has-focus-visible:outline-offset-2"
          >
            <input
              type="radio"
              name="role"
              className="sr-only"
              checked={option === role}
              onChange={() => onChange(option)}
            />
            {ROLE_NAMES[option]}
          </label>
        ))}
      </div>
    </fieldset>
  )
}
