export type ServiceStatus = { ok: boolean; detail: string }
export type Health = { database: ServiceStatus; model: ServiceStatus }

export async function fetchHealth(signal?: AbortSignal): Promise<Health> {
  const response = await fetch('/api/health', { signal })
  if (!response.ok) {
    throw new Error(`The health check returned status ${response.status}`)
  }
  return response.json()
}
