import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react'
import { afterEach, beforeEach, expect, test, vi } from 'vitest'
import App from './App'
import { fakeServer } from './fakeServer'

let server: ReturnType<typeof fakeServer>

beforeEach(() => {
  server = fakeServer()
})

afterEach(() => {
  cleanup()
  vi.unstubAllGlobals()
})

async function askQuestion(question: string) {
  fireEvent.change(await screen.findByLabelText('Your question'), { target: { value: question } })
  fireEvent.click(screen.getByRole('button', { name: 'Ask' }))
}

test('starts as an employee and says what this role can read', async () => {
  render(<App />)
  expect(await screen.findByText(/You are asking as Employee. This role can read 1 documents/)).toBeTruthy()
  expect(screen.getByText(/today is 30 June 2026/)).toBeTruthy()
  expect(screen.getByRole<HTMLInputElement>('radio', { name: 'Employee' }).checked).toBe(true)
})

test('shows an answer with its source', async () => {
  render(<App />)
  await askQuestion('How many days?')
  expect(await screen.findByRole('button', { name: /Open source 1: Vacation Policy 2026/ })).toBeTruthy()
  expect(screen.getByText('28').tagName).toBe('STRONG')
  expect(screen.getByRole('list', { name: 'Sources' }).textContent).toContain(
    '2. Entitlement, pages 1–2, version 2.0, updated 1 December 2025',
  )
})

test('warns about an answer without a valid source', async () => {
  server.answer = 'It is 40 days.'
  server.outcome = 'unverified'
  render(<App />)
  await askQuestion('How many days?')
  expect((await screen.findByRole('note')).textContent).toContain('names no valid source')
})

test('fetches the expected answer only after the system has answered', async () => {
  let finish = () => {}
  server.finish = new Promise((resolve) => (finish = resolve))
  render(<App />)
  fireEvent.click(await screen.findByRole('button', { name: /How many vacation days do I get/ }))
  expect(await screen.findByText(/Berlin ha/)).toBeTruthy()
  expect(server.requests).not.toContain('GET examples/Q01/expected')

  finish()
  expect(await screen.findByText('28 days in Berlin.')).toBeTruthy()
  expect(screen.getByRole('button', { name: 'Ask next: And in Lisbon?' })).toBeTruthy()
})

test('another role starts with an empty page, even while an answer is written', async () => {
  let finish = () => {}
  server.finish = new Promise((resolve) => (finish = resolve))
  render(<App />)
  fireEvent.click(await screen.findByRole('radio', { name: 'HR' }))
  await screen.findByText(/You are asking as HR. This role can read 2 documents/)
  await askQuestion('What is the salary?')
  expect(await screen.findByText(/Berlin ha/)).toBeTruthy()

  fireEvent.click(screen.getByRole('radio', { name: 'Employee' }))
  expect(screen.queryByText('What is the salary?')).toBeNull()
  finish()
  expect(await screen.findByText(/You are asking as Employee/)).toBeTruthy()
  expect(screen.queryByText(/Berlin ha/)).toBeNull()
})

test('notices that another tab changed the role', async () => {
  render(<App />)
  await screen.findByText(/You are asking as Employee/)
  server.role = 'engineer'
  document.dispatchEvent(new Event('visibilitychange'))
  expect(await screen.findByText(/You are asking as Software Engineer/)).toBeTruthy()
})

test('explains that the backend is not running and recovers', async () => {
  server.isRunning = false
  render(<App />)
  expect((await screen.findByRole('alert')).textContent).toContain('make backend')
  server.isRunning = true
  fireEvent.click(screen.getByRole('button', { name: 'Try again' }))
  expect(await screen.findByText(/You are asking as Employee/)).toBeTruthy()
})

test('takes no questions while the model is not running', async () => {
  server.modelIsRunning = false
  render(<App />)
  expect((await screen.findByRole('status')).textContent).toContain('Cannot connect to Ollama')
  await waitFor(() =>
    expect(screen.getByLabelText<HTMLTextAreaElement>('Your question').disabled).toBe(true),
  )
})
