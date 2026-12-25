import { expect, test } from 'vitest'
import type { Link, Node } from './api'
import { words } from './Ask'
import { place } from './MapView'
import { slack } from './Thread'

test('the thread goes through every pin', () => {
  expect(slack([])).toBe('')
  expect(slack([[5, 0], [5, 100], [5, 300]])).toMatch(/^M5 0C.* 5 100C.* 5 300$/)
})

test('a plan reads as a sentence', () => {
  const links = ['when sold, gives rights to']
  expect(words({ start: 'companies of the group', name: null, links, only: 'customers' })).toBe(
    'Start at companies of the group, follow “when sold, gives rights to”, keep only customers.',
  )
  expect(words({ start: 'one name', name: 'Alfa AB', links: ['owns'], only: null })).toBe('Start at Alfa AB, follow “owns”.')
})

test('the map is the same each time, inside its frame, and no name covers another', () => {
  const nodes = Array.from({ length: 30 }, (_, i): Node => ({ id: `${i}`, name: `Company ${i} AB`, group: false, person: false, target: i === 0 }))
  const links = nodes.slice(1).map((n) => ({ from: '0', to: n.id, kind: 'owns' }) as Link)
  const first = [...place(nodes, links).values()].map(({ x, y }): [number, number] => [x, y])
  expect(first).toEqual([...place(nodes, links).values()].map(({ x, y }) => [x, y]))
  for (const [i, [x, y]] of first.entries()) {
    const near = first.slice(i + 1).filter(([a, b]) => Math.abs(a - x) < 120 && Math.abs(b - y) < 30)
    expect(near).toEqual([])
    expect(x).toBeGreaterThan(0)
    expect(x).toBeLessThan(1200)
    expect(y).toBeGreaterThan(0)
    expect(y).toBeLessThan(760)
  }
})
