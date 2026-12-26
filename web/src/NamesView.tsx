import { useState } from 'react'
import { get, type Names, useData, useRoom } from './api'

export function NamesView() {
  const { viewer } = useRoom()
  const { data, error } = useData<Names>(`${viewer}/names.json`)
  if (error) return <p className="problem">{error}</p>
  return data ? <Decide key={viewer} first={data} /> : <p className="quiet">Comparing the names</p>
}

function Decide({ first }: { first: Names }) {
  const { viewer, deal } = useRoom()
  const [names, setNames] = useState(first)
  const [error, setError] = useState<string>()
  const decide = (one: string, other: string, same: boolean | null) =>
    get<Names>(`${viewer}/names`, { one, other, same }).then(setNames, (e: Error) => setError(e.message))
  const several = names.entities.filter((e) => Object.keys(e.names).length > 1)
  return (
    <>
      <h1>
        {names.entities.length} companies, people and authorities under{' '}
        {names.entities.reduce((n, e) => n + Object.keys(e.names).length, 0)} names
      </h1>
      <p>
        Names with the same organisation number are one company, and so are names that differ only in the legal form.
        Everything else is up to you, because one wrong merge makes every answer about both companies wrong.
      </p>
      {error && <p className="problem">{error}</p>}
      {names.proposals.length > 0 && (
        <section className="folder">
          <h2>Are these the same?</h2>
          {deal.static && <p>In your own copy of DealGraph you decide here. This page only shows the names.</p>}
          <ul className="pairs">
            {names.proposals.map((p) => (
              <li key={p.one + p.other}>
                <div>
                  <strong>{p.names[0]}</strong> and <strong>{p.names[1]}</strong>
                  <small>{p.reason}</small>
                </div>
                <button type="button" disabled={deal.static} onClick={() => decide(p.one, p.other, true)}>
                  Same
                </button>
                <button type="button" disabled={deal.static} onClick={() => decide(p.one, p.other, false)}>
                  Different
                </button>
              </li>
            ))}
          </ul>
        </section>
      )}
      {names.decisions.length > 0 && (
        <section className="folder">
          <h2>Your decisions</h2>
          <ul className="pairs">
            {names.decisions.map((d) => (
              <li key={d.one + d.other}>
                <div>
                  <strong>{d.names[0]}</strong> and <strong>{d.names[1]}</strong> are {d.same ? 'the same' : 'different'}
                </div>
                <button type="button" onClick={() => decide(d.one, d.other, null)}>
                  Take back
                </button>
              </li>
            ))}
          </ul>
        </section>
      )}
      {several.length > 0 && (
        <section className="folder">
          <h2>Written in several ways</h2>
          <table>
            <thead>
              <tr>
                <th>Name</th>
                <th>Organisation number</th>
                <th>Also written</th>
              </tr>
            </thead>
            <tbody>
              {several.map((e) => (
                <tr key={e.id}>
                  <td>{e.name}</td>
                  <td>{e.number ?? 'None in the documents'}</td>
                  <td>
                    {Object.keys(e.names)
                      .filter((n) => n !== e.name)
                      .join(', ')}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </section>
      )}
    </>
  )
}
