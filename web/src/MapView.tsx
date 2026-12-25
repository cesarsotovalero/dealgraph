import {
  forceCollide,
  forceLink,
  forceManyBody,
  forceSimulation,
  forceX,
  forceY,
  type SimulationNodeDatum,
} from 'd3-force'
import { useMemo, useState } from 'react'
import { type Link, type Node, type Step, useData, useRoom } from './api'
import { Beside } from './Beside'

const KINDS: Record<string, string> = {
  owns: 'Ownership',
  position: 'Board and management',
  contract: 'Contracts',
  sales: 'Sales',
  loan: 'Loans',
  guarantee: 'Guarantees',
  security: 'Pledges',
  'change of control': 'Rights on the sale',
  dispute: 'Disputes',
}
const FIRST = ['owns', 'position', 'loan', 'guarantee', 'security', 'change of control']
const WIDTH = 1200
const HEIGHT = 760

type Placed = Node & SimulationNodeDatum & { x: number; y: number }

/** Places the names. The same data always gives the same picture, because d3 starts from fixed positions. */
export function place(nodes: Node[], links: Link[]): Map<string, Placed> {
  const placed = nodes.map((n) => ({ ...n })) as Placed[]
  const wide = (n: Node) => n.name.length * 4.4 + 16
  forceSimulation(placed)
    .force(
      'link',
      forceLink<Placed, { source: string; target: string }>(links.map((l) => ({ source: l.from, target: l.to })))
        .id((n) => n.id)
        .distance(130)
        .strength(0.25),
    )
    .force('push', forceManyBody().strength(-700))
    .force(
      'room',
      forceCollide<Placed>((n) => wide(n) * 0.62),
    )
    .force('x', forceX<Placed>(WIDTH / 2).strength((n) => (n.target ? 0.5 : 0.05)))
    .force('y', forceY<Placed>(HEIGHT / 2).strength((n) => (n.target ? 0.5 : 0.13)))
    .stop()
    .tick(320)
  for (const n of placed) {
    n.x = Math.max(wide(n), Math.min(WIDTH - wide(n), n.x))
    n.y = Math.max(24, Math.min(HEIGHT - 24, n.y))
  }
  return new Map(placed.map((n) => [n.id, n]))
}

export function MapView() {
  const { viewer } = useRoom()
  const { data, error } = useData<{ nodes: Node[]; links: Link[] }>(`${viewer}/map.json`)
  const [kinds, setKinds] = useState(new Set(FIRST))
  const [focus, setFocus] = useState<string>()
  const [open, setOpen] = useState<Step>()
  const drawn = useMemo(() => {
    const links = data?.links.filter((l) => kinds.has(l.kind)) ?? []
    const used = new Set(links.flatMap((l) => [l.from, l.to]))
    return { links, places: place(data?.nodes.filter((n) => used.has(n.id)) ?? [], links) }
  }, [data, kinds])
  if (error) return <p className="problem">{error}</p>
  if (!data) return <p className="quiet">Drawing the map</p>
  const near = drawn.links.filter((l) => l.from === focus || l.to === focus)
  const lit = new Set(near.flatMap((l) => [l.from, l.to]))
  return (
    <>
      <h1>Who is tied to whom</h1>
      <div className="kinds" role="group" aria-label="Links to show">
        {Object.entries(KINDS)
          .filter(([kind]) => data.links.some((l) => l.kind === kind))
          .map(([kind, name]) => (
            <label key={kind}>
              <input
                type="checkbox"
                checked={kinds.has(kind)}
                onChange={() => setKinds((old) => old.symmetricDifference(new Set([kind])))}
              />
              {name}
            </label>
          ))}
      </div>
      <div className="map-frame">
        <svg className="map" viewBox={`0 0 ${WIDTH} ${HEIGHT}`} role="img" aria-label="Map of companies and people">
          {drawn.links.map((l) => {
            const a = drawn.places.get(l.from)!
            const b = drawn.places.get(l.to)!
            const state = focus ? (near.includes(l) ? 'lit' : 'dim') : ''
            return <line key={l.from + l.to + l.kind} className={state} x1={a.x} y1={a.y} x2={b.x} y2={b.y} />
          })}
          {[...drawn.places.values()].map((n) => (
            <g
              key={n.id}
              className={`${n.group ? 'ours' : n.person ? 'person' : ''} ${focus && !lit.has(n.id) && n.id !== focus ? 'dim' : ''}`}
              transform={`translate(${n.x} ${n.y})`}
              role="button"
              tabIndex={0}
              aria-pressed={n.id === focus}
              onClick={() => setFocus(n.id === focus ? undefined : n.id)}
              onKeyDown={(event) => {
                if (event.key === 'Enter' || event.key === ' ') {
                  event.preventDefault()
                  setFocus(n.id === focus ? undefined : n.id)
                }
              }}
            >
              <rect
                x={-(n.name.length * 4 + 10)}
                y={-15}
                width={n.name.length * 8 + 20}
                height={30}
                rx={n.person ? 15 : 2}
              />
              <text textAnchor="middle" dy="0.34em">
                {n.name}
              </text>
            </g>
          ))}
        </svg>
      </div>
      <section className="folder" aria-live="polite">
        {focus && drawn.places.has(focus) ? (
          <>
            <h2>{drawn.places.get(focus)!.name}</h2>
            <ul className="ties">
              {near.map((l) => (
                <li key={l.from + l.to + l.kind}>
                  <button type="button" onClick={() => setOpen(l)}>
                    {l.text}
                    <small>{l.path.split('/').at(-1)}</small>
                  </button>
                </li>
              ))}
            </ul>
          </>
        ) : (
          <p>
            Choose a name to see its links and the documents that they come from. Filled names are part of the sale, and
            round ones are people.
          </p>
        )}
      </section>
      <Beside step={open} onClose={() => setOpen(undefined)} />
    </>
  )
}
