import type { DocumentRecord } from './api'
import { ACCESS_NAMES, formatDate } from './format'

type Props = {
  documents: DocumentRecord[]
  /** The document in the panel next to the list. */
  openId?: string
  onOpen: (id: string) => void
}

export function Documents({ documents, openId, onOpen }: Props) {
  const departments = [...new Set(documents.map((document) => document.department))].sort()
  return (
    <div className="h-full overflow-y-auto">
      <div className="mx-auto max-w-3xl px-5 py-8">
        <h1 className="text-2xl font-semibold tracking-tight">Documents</h1>
        <p className="mt-3 text-muted">
          Your role can read these {documents.length} documents, and the chat answers only from them.
        </p>
        {departments.map((department) => (
          <section key={department} className="mt-8">
            <h2 className="font-medium">{department}</h2>
            <ul className="-mx-2 mt-2 divide-y divide-line border-y border-line">
              {documents
                .filter((document) => document.department === department)
                .map((document) => (
                  <li key={document.id}>
                    <button
                      type="button"
                      className="w-full px-2 py-2.5 text-left hover:bg-panel aria-pressed:bg-panel"
                      aria-pressed={document.id === openId}
                      onClick={() => onOpen(document.id)}
                    >
                      <span className="block font-medium">
                        {document.title}
                        {document.status === 'superseded' && (
                          <span className="ml-2 text-sm font-normal text-warning">No longer valid</span>
                        )}
                      </span>
                      <span className="block text-sm text-muted">
                        {document.id}, version {document.version}, updated{' '}
                        {formatDate(document.last_updated_date)}
                        {document.access !== 'all' && `, ${ACCESS_NAMES[document.access]}`}
                      </span>
                    </button>
                  </li>
                ))}
            </ul>
          </section>
        ))}
      </div>
    </div>
  )
}
