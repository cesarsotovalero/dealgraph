import { useRef, useState } from 'react'
import { type Finding, type Step, useData, useRoom } from './api'
import { Beside } from './Beside'
import { Thread } from './Thread'

export function Risks() {
  const { viewer, deal } = useRoom()
  const { data, error } = useData<Finding[]>(`${viewer}/findings.json`)
  const [area, setArea] = useState<string>()
  const [chosen, setChosen] = useState<string>()
  const [open, setOpen] = useState<Step>()
  const detail = useRef<HTMLElement>(null)
  if (error) return <p className="problem">{error}</p>
  if (!data) return <p className="quiet">Looking for risks</p>
  // Those that connect the most documents first, because they are the hardest to see for a reader.
  const sorted = data.toSorted((a, b) => count(b) - count(a))
  const areas = [...new Set(data.map((f) => f.area))]
  const shown = sorted.filter((f) => !area || f.area === area)
  const finding = shown.find((f) => f.title === chosen) ?? shown[0]
  if (!finding)
    return (
      <>
        <h1>No risks found in the documents that you may open</h1>
        <p>That says little about a sale if the data room is new. Check under Documents that each one was read.</p>
      </>
    )
  const choose = (title: string) => {
    setChosen(title)
    // On a phone the steps are below the list.
    if (matchMedia('(max-width: 52rem)').matches) detail.current?.scrollIntoView({ behavior: 'smooth' })
  }
  return (
    <>
      <h1>
        {data.length} {data.length === 1 ? 'risk' : 'risks'} in the sale of {deal.target}
      </h1>
      <div className="tabs" role="group" aria-label="Kind of risk">
        {[undefined, ...areas].map((a) => (
          <button key={a ?? ''} type="button" aria-pressed={a === area} onClick={() => setArea(a)}>
            {a ?? 'All'} <span>{a ? data.filter((f) => f.area === a).length : data.length}</span>
          </button>
        ))}
      </div>
      <div className="folder split">
        <ul className="list">
          {shown.map((f) => (
            <li key={f.title}>
              <button type="button" aria-pressed={f === finding} onClick={() => choose(f.title)}>
                {f.title}
                <small>{count(f) > 1 ? `Connects ${count(f)} documents` : 'In one document'}</small>
              </button>
            </li>
          ))}
        </ul>
        <section aria-live="polite" ref={detail}>
          <h2>{finding.title}</h2>
          <p>{finding.why}</p>
          <Thread steps={finding.steps} onOpen={setOpen} />
        </section>
      </div>
      <Beside step={open} onClose={() => setOpen(undefined)} />
    </>
  )
}

function count(finding: Finding) {
  return new Set(finding.steps.map((s) => s.document)).size
}
