import { createContext, use, useEffect, useState } from 'react'

export interface Deal {
  target: string
  closing: string
  viewers: string[]
  questions: string[]
  /** The published example. It has files instead of a server, so it can't take new questions or decisions. */
  static?: boolean
}

export interface Step {
  text: string
  /** Names in the text that this document writes in another way. */
  called: Record<string, string>
  quote: string
  document: string
  path: string
  page: number
  line: number
}

export interface Finding {
  kind: string
  area: string
  title: string
  why: string
  names: string[]
  steps: Step[]
}

export interface Paper {
  id: string
  path: string
  title: string | null
  facts: number | null
}

export interface OpenPaper {
  id: string
  path: string
  title: string | null
  pages: number
  lines: { text: string; page: number; boxes: [number, number, number, number][] }[]
  facts: { kind: string; line: number; fields: Record<string, string | number> }[]
}

export interface Node {
  id: string
  name: string
  group: boolean
  person: boolean
  target: boolean
}

export interface Link extends Step {
  from: string
  to: string
  kind: string
}

export interface Names {
  entities: { id: string; name: string; number: string | null; group: boolean; names: Record<string, string[]> }[]
  proposals: { one: string; other: string; reason: string; names: [string, string] }[]
  decisions: { one: string; other: string; same: boolean; names: [string, string] }[]
}

export interface Answer {
  question: string
  way: 'graph' | 'text'
  plan: { chain: string; start: string; name: string | null; links: string[]; only: string | null } | null
  results: { name: string; steps: Step[] }[]
}

export const Room = createContext<{ deal: Deal; viewer: number }>(null!)
export const useRoom = () => use(Room)

export async function get<T>(path: string, body?: unknown): Promise<T> {
  const answer = await fetch(
    `api/${path}`,
    body === undefined
      ? {}
      : { method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify(body) },
  )
  if (!answer.ok) throw new Error(await answer.text())
  return answer.json() as Promise<T>
}

/** Data from the server. It is empty while a new address loads, so nothing of another viewer stays on the page. */
export function useData<T>(path: string) {
  const [state, setState] = useState<{ path: string; data?: T; error?: string }>({ path })
  useEffect(() => {
    let current = true
    get<T>(path).then(
      (data) => current && setState({ path, data }),
      (e: Error) => current && setState({ path, error: e.message }),
    )
    return () => {
      current = false
    }
  }, [path])
  return state.path === path ? state : { path }
}
