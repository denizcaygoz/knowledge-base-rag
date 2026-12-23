import { cleanup, fireEvent, render, screen } from '@testing-library/react'
import { afterEach, expect, test, vi } from 'vitest'
import App from './App'

afterEach(() => {
  cleanup()
  vi.unstubAllGlobals()
})

const healthy = {
  database: { ok: true, detail: 'PostgreSQL with pgvector 1.0.0' },
  model: { ok: true, detail: 'test-model:1b' },
}

test('shows both services as running', async () => {
  vi.stubGlobal('fetch', vi.fn(async () => Response.json(healthy)))
  render(<App />)
  expect(await screen.findAllByText('Running')).toHaveLength(2)
  expect(screen.getByText('test-model:1b')).toBeTruthy()
})

test('shows which service is not available', async () => {
  const health = { ...healthy, database: { ok: false, detail: 'Cannot connect to PostgreSQL' } }
  vi.stubGlobal('fetch', vi.fn(async () => Response.json(health)))
  render(<App />)
  expect(await screen.findByText('Not available')).toBeTruthy()
  expect(screen.getByText('Cannot connect to PostgreSQL')).toBeTruthy()
  expect(screen.getAllByText('Running')).toHaveLength(1)
})

test('explains that the backend is not running and recovers after a new check', async () => {
  const fetchMock = vi.fn(async () => new Response(null, { status: 502 }))
  vi.stubGlobal('fetch', fetchMock)
  render(<App />)
  expect((await screen.findByRole('alert')).textContent).toContain('The backend is not running')

  fetchMock.mockImplementation(async () => Response.json(healthy))
  fireEvent.click(screen.getByRole('button', { name: 'Check again' }))
  expect(await screen.findAllByText('Running')).toHaveLength(2)
})
