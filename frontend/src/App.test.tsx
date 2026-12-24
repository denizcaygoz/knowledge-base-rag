import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react'
import { afterEach, beforeEach, expect, test, vi } from 'vitest'
import App from './App'
import { fakeServer } from './fakeServer'

// jsdom cannot draw a PDF. The real viewer is checked in the browser.
vi.mock('./PdfViewer', () => ({
  default: ({ documentId, areas }: { documentId: string; areas: unknown[] }) => (
    <p>
      PDF {documentId} with {areas.length} marked areas
    </p>
  ),
}))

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

test('opens the cited page and marks the passage', async () => {
  render(<App />)
  await askQuestion('How many days?')
  fireEvent.click(await screen.findByRole('button', { name: /Open source 1/ }))
  expect(await screen.findByText('PDF HR-003 with 1 marked areas')).toBeTruthy()
  expect(screen.getByRole('complementary', { name: 'Details' }).textContent).toContain(
    'Marked 2. Entitlement, pages 1–2',
  )
})

test('shows how a follow-up question was understood', async () => {
  server.completed = 'How many days in Lisbon?'
  render(<App />)
  await askQuestion('And in Lisbon?')
  expect(await screen.findByText('Understood as: How many days in Lisbon?')).toBeTruthy()
})

test('shows how an answer was found', async () => {
  render(<App />)
  await askQuestion('How many days?')
  fireEvent.click(await screen.findByRole('button', { name: 'How this answer was found' }))
  await screen.findByRole('heading', { name: 'How this answer was found' })
  const text = screen.getByRole('complementary').textContent
  expect(text).toContain('valid between 1 January 2025 and 31 December 2025')
  expect(text).toContain('0.78')
  expect(text).toContain('Place 4 in the search')
  expect(text).not.toContain('Place 2 in the search')
  expect(text).toContain('0.2 s with test-reranker')
  expect(text).toContain('50 tokens written, 50 per second')
  expect(text).toContain('sources that do not exist (9)')
})

test('the inspector says so when nothing changed the order of the search', async () => {
  server.trace.reranker_model = null
  render(<App />)
  await askQuestion('How many days?')
  fireEvent.click(await screen.findByRole('button', { name: 'How this answer was found' }))
  expect(await screen.findByText(/in the order of the search/)).toBeTruthy()
})

test('lists the documents of the role and opens one without a marking', async () => {
  render(<App />)
  await screen.findByText(/You are asking as Employee/)
  fireEvent.click(screen.getByRole('button', { name: 'Documents' }))
  expect(screen.queryByText('Salary Bands')).toBeNull()
  fireEvent.click(screen.getByRole('button', { name: /^Vacation Policy 2026/ }))
  expect(await screen.findByText('PDF HR-003 with 0 marked areas')).toBeTruthy()
})

test('another role closes the open document', async () => {
  render(<App />)
  fireEvent.click(await screen.findByRole('radio', { name: 'HR' }))
  await screen.findByText(/You are asking as HR/)
  fireEvent.click(screen.getByRole('button', { name: 'Documents' }))
  expect(await screen.findByRole('button', { name: /^Salary Bands/ })).toBeTruthy()
  fireEvent.click(screen.getByRole('button', { name: /^Vacation Policy 2026/ }))
  await screen.findByText(/PDF HR-003/)

  fireEvent.click(screen.getByRole('radio', { name: 'Employee' }))
  expect(screen.queryByText(/PDF HR-003/)).toBeNull()
  await screen.findByText(/can read these 1 documents/)
  expect(screen.queryByText('Salary Bands')).toBeNull()
  expect(screen.queryByRole('complementary')).toBeNull()
})

test('notices that another tab changed the role', async () => {
  render(<App />)
  await screen.findByText(/You are asking as Employee/)
  server.role = 'engineer'
  server.conversation++
  document.dispatchEvent(new Event('visibilitychange'))
  expect(await screen.findByText(/You are asking as Software Engineer/)).toBeTruthy()
})

test('notices that another tab started a new conversation with the same role', async () => {
  render(<App />)
  fireEvent.click(await screen.findByRole('button', { name: /How many vacation days/ }))
  await screen.findByText('How this answer was found')
  document.dispatchEvent(new Event('visibilitychange'))
  await new Promise((resolve) => setTimeout(resolve, 20))
  expect(screen.queryByText('How this answer was found')).toBeTruthy()

  server.conversation++
  document.dispatchEvent(new Event('visibilitychange'))
  await screen.findByText(/You are asking as Employee/)
  expect(screen.queryByText('How this answer was found')).toBeNull()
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
