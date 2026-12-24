import { useEffect, useRef, useState } from 'react'
import type { Citation, DocumentRecord, Session } from './api'
import { Chat } from './Chat'
import { DocumentPanel, type OpenDocument } from './DocumentPanel'
import { Documents } from './Documents'
import { Inspector } from './Inspector'

export type View = 'chat' | 'documents'

type Panel = {
  shown: 'document' | 'inspector'
  document?: OpenDocument
  messageId?: number
}

type Props = {
  session: Session
  documents: DocumentRecord[]
  view: View
  blocked: string | null
  onFailure: () => void
}

/** The page of one conversation. All data of a role lives in here and disappears together with it. */
export function Workspace({ session, documents, view, blocked, onFailure }: Props) {
  const [panel, setPanel] = useState<Panel | null>(null)
  const side = useRef<HTMLElement>(null)

  // The panel stands next to the chat, or below it on a narrow screen.
  useEffect(() => {
    if (!panel) return
    side.current?.focus({ preventScroll: true })
    side.current?.scrollIntoView?.({ block: 'start' })
  }, [panel])

  function openDocument(document: OpenDocument) {
    setPanel((current) => ({ ...current, shown: 'document', document }))
  }
  function openSource(citation: Citation) {
    openDocument({ id: citation.document_id, position: citation.position })
  }

  const document = panel?.document
  const messageId = panel?.messageId
  return (
    <div className={`h-full overflow-y-auto ${panel ? 'lg:grid lg:grid-cols-2 lg:overflow-hidden' : ''}`}>
      {/* The chat stays in the page, so an answer is finished while somebody looks at the list. */}
      <div className="h-full min-w-0 lg:min-h-0" hidden={view !== 'chat'}>
        <Chat
          session={session}
          documents={documents}
          blocked={blocked}
          onOpenSource={openSource}
          onInspect={(id) => setPanel((current) => ({ ...current, shown: 'inspector', messageId: id }))}
          onFailure={onFailure}
        />
      </div>
      {view === 'documents' && (
        <div className="h-full min-w-0 lg:min-h-0">
          <Documents
            documents={documents}
            openId={panel?.shown === 'document' ? document?.id : undefined}
            onOpen={(id) => openDocument({ id })}
          />
        </div>
      )}

      {panel && (
        <aside
          ref={side}
          tabIndex={-1}
          aria-label="Details"
          className="flex h-full min-w-0 flex-col border-line bg-panel outline-none max-lg:border-t lg:min-h-0 lg:border-l"
        >
          <div className="flex items-center gap-1 border-b border-line px-5 py-2 text-sm">
            {document && (
              <Tab
                name="Document"
                isShown={panel.shown === 'document'}
                onShow={() => setPanel({ ...panel, shown: 'document' })}
              />
            )}
            {messageId !== undefined && (
              <Tab
                name="Inspector"
                isShown={panel.shown === 'inspector'}
                onShow={() => setPanel({ ...panel, shown: 'inspector' })}
              />
            )}
            <button
              type="button"
              className="ml-auto rounded px-2.5 py-1 hover:underline"
              onClick={() => setPanel(null)}
            >
              Close
            </button>
          </div>
          <div className="min-h-0 flex-1 overflow-y-auto px-5 py-5">
            {panel.shown === 'document' && document && (
              <DocumentPanel
                key={`${document.id} ${document.position}`}
                open={document}
                onOpen={openDocument}
              />
            )}
            {panel.shown === 'inspector' && messageId !== undefined && (
              <Inspector key={messageId} messageId={messageId} onOpenSource={openSource} />
            )}
          </div>
        </aside>
      )}
    </div>
  )
}

function Tab({ name, isShown, onShow }: { name: string; isShown: boolean; onShow: () => void }) {
  return (
    <button
      type="button"
      aria-pressed={isShown}
      className="rounded px-2.5 py-1 hover:underline aria-pressed:bg-ink aria-pressed:text-page aria-pressed:no-underline"
      onClick={onShow}
    >
      {name}
    </button>
  )
}
