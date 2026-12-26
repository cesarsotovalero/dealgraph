import { useEffect, useRef } from 'react'
import { type OpenPaper, useData, useRoom } from './api'

/** A document as it looks in the data room, with one line or all lines with facts marked. */
export function Paper({ id, line }: { id: string; line?: number }) {
  const { viewer } = useRoom()
  const { data, error } = useData<OpenPaper>(`${viewer}/documents/${id}.json`)
  const mark = useRef<HTMLElement>(null)
  useEffect(() => mark.current?.scrollIntoView({ block: 'center' }), [data, line])
  if (error) return <p className="problem">{error}</p>
  if (!data) return <p className="quiet">Opening the document</p>
  const marked = new Set(line === undefined ? data.facts.map((f) => f.line) : [line])
  const first = Math.min(...marked)
  if (!data.pages)
    return (
      <article className="sheet word">
        {data.lines.map((l, i) =>
          marked.has(i) ? (
            <p key={i}>
              <mark ref={i === first ? mark : undefined}>{l.text}</mark>
            </p>
          ) : (
            <p key={i}>{l.text}</p>
          ),
        )}
      </article>
    )
  return Array.from({ length: data.pages }, (_, p) => (
    <figure className="sheet" key={p}>
      <img src={`api/${viewer}/documents/${id}/${p + 1}.png`} alt={`Page ${p + 1} of ${data.path}`} width="1190" height="1684" />
      {data.lines.flatMap((l, i) =>
        l.page === p + 1 && marked.has(i)
          ? l.boxes.map(([x, y, w, h], b) => (
              <mark
                key={`${i}-${b}`}
                ref={i === first && b === 0 ? mark : undefined}
                style={{ left: `${x * 100}%`, top: `${y * 100}%`, width: `${w * 100}%`, height: `${h * 100}%` }}
              />
            ))
          : [],
      )}
    </figure>
  ))
}
