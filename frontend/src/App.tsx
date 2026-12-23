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
import { Chat } from './Chat'
import { ROLE_NAMES } from './format'

/** Everything that belongs to one conversation. It is replaced as a whole when the role changes. */
type Workspace = { id: number; session: Session; documents: DocumentRecord[] }

let lastId = 0

async function openWorkspace(session: Promise<Session>): Promise<Workspace> {
  const loaded = await session
  return { id: ++lastId, session: loaded, documents: await get<DocumentRecord[]>('documents') }
}

export default function App() {
  const [workspace, setWorkspace] = useState<Workspace | null>(null)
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
      openWorkspace(session).then(
        (opened) => attempt === latest.current && setWorkspace(opened),
        (error: Error) => attempt === latest.current && setProblem(error.message),
      )
    },
    [checkHealth],
  )

  /** Nothing of the previous conversation stays on the screen while the next one is loading. */
  const replace = useCallback(
    (session: Promise<Session>) => {
      setWorkspace(null)
      setProblem(null)
      open(session)
    },
    [open],
  )

  useEffect(() => open(loadSession()), [open])

  const role = workspace?.session.role
  useEffect(() => {
    // Another tab may have changed the role, because all tabs share one session.
    async function compareRole() {
      if (document.visibilityState !== 'visible' || !role) return
      const session = await get<Session>('session').catch(() => null)
      if (session && session.role !== role) replace(Promise.resolve(session))
    }
    document.addEventListener('visibilitychange', compareRole)
    return () => document.removeEventListener('visibilitychange', compareRole)
  }, [role, replace])

  return (
    <div className="flex h-dvh flex-col">
      <header className="flex flex-wrap items-center gap-x-6 gap-y-2 border-b border-line px-5 py-2.5">
        <p className="font-semibold">Brackenlane Knowledge Base</p>
        <div className="ml-auto flex flex-wrap items-center gap-x-6 gap-y-2">
          <ModelStatus health={health} />
          <RoleSwitch role={role} onChange={(next) => replace(startSession(next))} />
          <button
            type="button"
            className="rounded-md border border-line px-3 py-1.5 text-sm hover:border-ink disabled:opacity-50"
            disabled={!role}
            onClick={() => role && replace(startSession(role))}
          >
            New conversation
          </button>
        </div>
      </header>
      <main className="min-h-0 flex-1">
        {workspace && (
          <Chat
            key={workspace.id}
            session={workspace.session}
            documents={workspace.documents}
            blocked={blockedReason(health)}
            onOpenSource={() => {}}
            onInspect={() => {}}
            onFailure={checkHealth}
          />
        )}
        {!workspace && !problem && <p className="p-8 text-muted">Loading…</p>}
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
    <p className="text-sm text-muted" title={health.model.detail}>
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
