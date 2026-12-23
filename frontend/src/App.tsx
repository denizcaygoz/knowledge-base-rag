import { useEffect, useState } from 'react'
import { fetchHealth, type Health, type ServiceStatus } from './health'

type State =
  | { kind: 'loading' }
  | { kind: 'loaded'; health: Health }
  | { kind: 'unreachable' }

async function loadState(signal?: AbortSignal): Promise<State> {
  try {
    return { kind: 'loaded', health: await fetchHealth(signal) }
  } catch {
    return { kind: 'unreachable' }
  }
}

export default function App() {
  const [state, setState] = useState<State>({ kind: 'loading' })

  useEffect(() => {
    const controller = new AbortController()
    void loadState(controller.signal).then((loaded) => {
      if (!controller.signal.aborted) setState(loaded)
    })
    return () => controller.abort()
  }, [])

  return (
    <main className="min-h-dvh bg-stone-50 px-6 py-16 text-stone-900 dark:bg-stone-950 dark:text-stone-100">
      <div className="mx-auto max-w-xl">
        <h1 className="text-2xl font-semibold tracking-tight">Brackenlane Knowledge Base</h1>
        <p className="mt-2 text-stone-600 dark:text-stone-400">
          Chat is not built yet. This page shows whether the services it needs are running.
        </p>

        <section aria-live="polite" className="mt-10">
          {state.kind === 'loading' && <p>Checking services…</p>}
          {state.kind === 'unreachable' && (
            <p role="alert">The backend is not running. Start it with “make backend”.</p>
          )}
          {state.kind === 'loaded' && (
            <dl className="divide-y divide-stone-200 border-y border-stone-200 dark:divide-stone-800 dark:border-stone-800">
              <Service name="Database" status={state.health.database} />
              <Service name="Language model" status={state.health.model} />
            </dl>
          )}
        </section>

        <button
          type="button"
          onClick={async () => setState(await loadState())}
          className="mt-8 rounded-md bg-teal-700 px-4 py-2 font-medium text-white hover:bg-teal-800 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-teal-700"
        >
          Check again
        </button>
      </div>
    </main>
  )
}

function Service({ name, status }: { name: string; status: ServiceStatus }) {
  return (
    <div className="flex items-baseline justify-between gap-6 py-4">
      <div>
        <dt className="font-medium">{name}</dt>
        <dd className="mt-1 text-sm text-stone-600 dark:text-stone-400">{status.detail}</dd>
      </div>
      <dd
        className={
          status.ok
            ? 'font-medium text-teal-700 dark:text-teal-400'
            : 'font-medium text-red-700 dark:text-red-400'
        }
      >
        {status.ok ? 'Running' : 'Not available'}
      </dd>
    </div>
  )
}
