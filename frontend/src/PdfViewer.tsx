import { useEffect, useRef, useState } from 'react'
import { Document, Page, pdfjs } from 'react-pdf'
import 'react-pdf/dist/Page/TextLayer.css'
import type { Area } from './api'

// Part of this application, so nothing is loaded from the internet.
pdfjs.GlobalWorkerOptions.workerSrc = new URL(
  'pdfjs-dist/build/pdf.worker.min.mjs',
  import.meta.url,
).toString()

type Size = { width: number; height: number }
const A4: Size = { width: 595.28, height: 841.89 }

type Props = {
  documentId: string
  /** The text to mark. The first area moves into view. */
  areas: Area[]
}

export default function PdfViewer({ documentId, areas }: Props) {
  const [pageCount, setPageCount] = useState(0)
  const [sizes, setSizes] = useState<Record<number, Size>>({})
  const [width, setWidth] = useState(0)
  const container = useRef<HTMLDivElement>(null)
  const firstArea = useRef<HTMLDivElement>(null)

  useEffect(() => {
    const observer = new ResizeObserver(([entry]) => setWidth(Math.floor(entry.contentRect.width)))
    observer.observe(container.current!)
    return () => observer.disconnect()
  }, [])

  const isReady = pageCount > 0 && width > 0
  useEffect(() => {
    if (isReady) firstArea.current?.scrollIntoView({ block: 'start' })
  }, [isReady, areas])

  const pageNumbers = Array.from({ length: pageCount }, (_, index) => index + 1)
  return (
    <div ref={container}>
      <Document
        file={`/api/documents/${documentId}/file`}
        onLoadSuccess={(pdf) => setPageCount(pdf.numPages)}
        loading={<p className="text-muted">Loading the PDF…</p>}
        error={<p role="alert">The PDF could not be opened.</p>}
      >
        {width > 0 &&
          pageNumbers.map((number) => {
            const size = sizes[number] ?? A4
            return (
              <section
                key={number}
                aria-label={`Page ${number}`}
                className="relative mb-4 bg-white"
                // The place of a page is reserved, so that nothing moves while the pages appear.
                style={{ aspectRatio: `${size.width} / ${size.height}` }}
              >
                <Page
                  pageNumber={number}
                  width={width}
                  renderAnnotationLayer={false}
                  loading={null}
                  onLoadSuccess={(page) =>
                    setSizes((all) => ({
                      ...all,
                      [number]: { width: page.originalWidth, height: page.originalHeight },
                    }))
                  }
                />
                {areas.map(
                  (area, index) =>
                    area.page === number && (
                      <div
                        key={index}
                        ref={index === 0 ? firstArea : undefined}
                        className="marking scroll-mt-12"
                        style={position(area, size)}
                      />
                    ),
                )}
              </section>
            )
          })}
      </Document>
    </div>
  )
}

/** Points on the page become percentages, so the marking fits at every size. */
function position(area: Area, size: Size) {
  const margin = 1.5
  return {
    left: `${((area.x0 - margin) / size.width) * 100}%`,
    top: `${((area.top - margin) / size.height) * 100}%`,
    width: `${((area.x1 - area.x0 + 2 * margin) / size.width) * 100}%`,
    height: `${((area.bottom - area.top + 2 * margin) / size.height) * 100}%`,
  }
}
