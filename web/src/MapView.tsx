import {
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
  forceSimulation(placed)
    .force(
      'link',
      forceLink<Placed, { source: string; target: string }>(links.map((l) => ({ source: l.from, target: l.to })))
        .id((n) => n.id)
        .distance(130)
        .strength(0.25),
    )
    .force('push', forceManyBody().strength(-700))
    .force('x', forceX<Placed>(WIDTH / 2).strength((n) => (n.target ? 0.5 : 0.05)))
    .force('y', forceY<Placed>(HEIGHT / 2).strength((n) => (n.target ? 0.5 : 0.13)))
    .stop()
    .tick(320)
  for (let round = 0; round < 300 && spread(placed); round++);
  return new Map(placed.map((n) => [n.id, n]))
}

/** On a phone the map is wider than the screen. The company for sale is in the middle. */
function center(frame: HTMLDivElement | null) {
  frame?.scrollTo((frame.scrollWidth - frame.clientWidth) / 2, 0)
}

const half = (n: Node) => n.name.length * 4 + 10

/** Moves names that cover each other a little apart, up or down before sideways. Says whether it moved any. */
function spread(names: Placed[]): boolean {
  let moved = false
  for (const [i, a] of names.entries()) {
    for (const b of names.slice(i + 1)) {
      const x = half(a) + half(b) + 14 - Math.abs(a.x - b.x)
      const y = 42 - Math.abs(a.y - b.y)
      if (x <= 0.5 || y <= 0.5) continue
      moved = true
      if (x < y) {
        const step = (a.x < b.x ? -x : x) / 2
        a.x += step
        b.x -= step
      } else {
        const step = (a.y < b.y ? -y : y) / 2
        a.y += step
        b.y -= step
      }
    }
    a.x = Math.max(half(a) + 8, Math.min(WIDTH - half(a) - 8, a.x))
    a.y = Math.max(24, Math.min(HEIGHT - 24, a.y))
  }
  return moved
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
    const places = place(data?.nodes.filter((n) => used.has(n.id)) ?? [], links)
    const heights = places.size ? [...places.values()].map((n) => n.y) : [HEIGHT / 2]
    return { links, places, top: Math.min(...heights) - 45, bottom: Math.max(...heights) + 45 }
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
      <div className="map-frame" ref={center}>
        <svg className="map" viewBox={`0 ${drawn.top} ${WIDTH} ${drawn.bottom - drawn.top}`} role="img" aria-label="Map of companies and people">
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
                x={-half(n)}
                y={-15}
                width={half(n) * 2}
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
