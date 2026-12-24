import { lazy, Suspense, useEffect, useState } from 'react'
import { get, type DocumentDetails, type Passage } from './api'
import { ACCESS_NAMES, formatDate, pages } from './format'

// The PDF library is large, so it is loaded only when somebody opens a document.
const PdfViewer = lazy(() => import('./PdfViewer'))

export type OpenDocument = {
  id: string
  /** The passage to mark, if the document was opened from a source. */
  position?: number
}

type Loaded = { document: DocumentDetails; passage: Passage | null }

type Props = { open: OpenDocument; onOpen: (open: OpenDocument) => void }

/** Give it a new key for every document, so that nothing of the previous one stays. */
export function DocumentPanel({ open, onOpen }: Props) {
  const [loaded, setLoaded] = useState<Loaded | null>(null)
  const [problem, setProblem] = useState<string | null>(null)
  const { id, position } = open

  useEffect(() => {
    const controller = new AbortController()
    const path = `documents/${id}`
    Promise.all([
      get<DocumentDetails>(path, controller.signal),
      position === undefined ? null : get<Passage>(`${path}/passages/${position}`, controller.signal),
    ]).then(
      ([document, passage]) => setLoaded({ document, passage }),
      () => {
        if (!controller.signal.aborted) setProblem('This document is not available to your role.')
      },
    )
    return () => controller.abort()
  }, [id, position])

  if (problem) return <p role="alert">{problem}</p>
  if (!loaded) return <p className="text-muted">Loading…</p>
  const { document, passage } = loaded
  const replacement = document.related.find((related) => related.kind === 'superseded_by')
  const others = document.related.filter((related) => related.kind === 'related')
  return (
    <>
      <h2 className="text-lg font-semibold">{document.title}</h2>
      <p className="mt-1 text-sm text-muted">
        {document.id}, version {document.version}, updated {formatDate(document.last_updated_date)},{' '}
        {document.department}, {ACCESS_NAMES[document.access]}
      </p>
      {document.status === 'superseded' && document.effective_to && (
        <p className="mt-3 border-l-4 border-warning pl-3 text-warning">
          No longer valid. The last valid day was {formatDate(document.effective_to)}.{' '}
          {replacement && (
            <button
              type="button"
              className="underline underline-offset-4"
              onClick={() => onOpen({ id: replacement.id })}
            >
              Open {replacement.title}
            </button>
          )}
        </p>
      )}
      {others.length > 0 && (
        <details className="mt-3 text-sm">
          <summary className="text-muted">Related documents ({others.length})</summary>
          <ul className="mt-2 space-y-1">
            {others.map((related) => (
              <li key={related.id}>
                <button
                  type="button"
                  className="text-left underline underline-offset-4"
                  onClick={() => onOpen({ id: related.id })}
                >
                  {related.title}
                </button>
              </li>
            ))}
          </ul>
        </details>
      )}
      {passage && (
        <p className="mt-3 text-sm">
          <span className="rounded-xs bg-marker px-1 text-[#1b1d21]">Marked</span> {passage.section},{' '}
          {pages(passage.start_page, passage.end_page)}
        </p>
      )}
      <div className="mt-4">
        <Suspense fallback={<p className="text-muted">Loading the PDF…</p>}>
          <PdfViewer documentId={document.id} areas={passage?.areas ?? NO_AREAS} />
        </Suspense>
      </div>
    </>
  )
}

const NO_AREAS: Passage['areas'] = []
