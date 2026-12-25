import { Link, useParams } from 'react-router'
import { type OpenPaper, type Paper as Listed, useData, useRoom } from './api'
import { Paper } from './Paper'

export function Documents() {
  const { viewer } = useRoom()
  const { data, error } = useData<Listed[]>(`${viewer}/documents.json`)
  if (error) return <p className="problem">{error}</p>
  if (!data) return <p className="quiet">Loading the list</p>
  const order = new Intl.Collator('sv', { numeric: true })
  const folders = Map.groupBy(
    data.toSorted((a, b) => order.compare(a.path, b.path)),
    (d) => d.path.split('/').slice(0, -1).join('/'),
  )
  const unread = data.filter((d) => d.facts === null).length
  return (
    <>
      <h1>{data.length} documents</h1>
      {unread > 0 && (
        <p className="problem">{unread} have no text, so nobody has read them. They are probably scans.</p>
      )}
      <div className="folders">
        {[...folders].map(([folder, papers]) => (
          <section key={folder} className="folder">
            <h2>{folder || 'No folder'}</h2>
            <ul>
              {papers.map((d) => (
                <li key={d.id}>
                  <Link to={`/documents/${d.id}`}>{d.path.split('/').at(-1)}</Link>
                  <small>{d.facts === null ? 'Not read' : d.facts === 1 ? '1 fact' : `${d.facts} facts`}</small>
                </li>
              ))}
            </ul>
          </section>
        ))}
      </div>
    </>
  )
}

export function OneDocument() {
  const { viewer } = useRoom()
  const id = useParams().id!
  const { data, error } = useData<OpenPaper>(`${viewer}/documents/${id}.json`)
  if (error) return <p className="problem">You may not open this document, or it is not here any more.</p>
  if (!data) return <p className="quiet">Opening the document</p>
  return (
    <>
      <p className="back">
        <Link to="/documents">All documents</Link>
      </p>
      <h1>{data.path.split('/').at(-1)}</h1>
      <div className="split document">
        <section>
          <h2>What the model read</h2>
          {data.facts.length === 0 && <p>No facts of the kinds that DealGraph looks for.</p>}
          {data.facts.map((f, i) => (
            <div className="fact" key={i}>
              <h3>{f.kind}</h3>
              <dl>
                {Object.entries(f.fields).map(([k, v]) => (
                  <div key={k}>
                    <dt>{k}</dt>
                    <dd>{v}</dd>
                  </div>
                ))}
              </dl>
              <q>{data.lines[f.line]?.text}</q>
            </div>
          ))}
        </section>
        <div>
          <Paper id={id} />
        </div>
      </div>
    </>
  )
}
