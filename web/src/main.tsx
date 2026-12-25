import '@fontsource-variable/schibsted-grotesk'
import '@fontsource-variable/source-serif-4'
import './style.css'
import { StrictMode, useState } from 'react'
import { createRoot } from 'react-dom/client'
import { HashRouter, Link, NavLink, Route, Routes } from 'react-router'
import { type Deal, Room, useData } from './api'
import { Ask } from './Ask'
import { Documents, OneDocument } from './Documents'
import { MapView } from './MapView'
import { NamesView } from './NamesView'
import { Risks } from './Risks'

function App() {
  const { data: deal, error } = useData<Deal>('deal.json')
  const [viewer, setViewer] = useState(0)
  return (
    <>
      <header className="bar">
        <Link to="/" className="brand">
          <img src="./mark.svg" alt="" width="34" height="34" />
          DealGraph
        </Link>
        <nav>
          <NavLink to="/" end>
            Risks
          </NavLink>
          <NavLink to="/map">Map</NavLink>
          <NavLink to="/ask">Ask</NavLink>
          <NavLink to="/documents">Documents</NavLink>
          <NavLink to="/names">Names</NavLink>
        </nav>
        {deal && deal.viewers.length > 1 && (
          <label className="viewer">
            Show what they see:{' '}
            <select value={viewer} onChange={(event) => setViewer(Number(event.target.value))}>
              {deal.viewers.map((v, i) => (
                <option key={v} value={i}>
                  {v}
                </option>
              ))}
            </select>
          </label>
        )}
      </header>
      <main>
        {error && <p className="problem">DealGraph can't reach its server. {error}</p>}
        {deal && (
          <Room value={{ deal, viewer }}>
            <Routes>
              <Route path="/" element={<Risks />} />
              <Route path="/map" element={<MapView />} />
              <Route path="/ask" element={<Ask />} />
              <Route path="/documents" element={<Documents />} />
              <Route path="/documents/:id" element={<OneDocument />} />
              <Route path="/names" element={<NamesView />} />
              <Route path="*" element={<p>There is no page here. Go back to the risks.</p>} />
            </Routes>
          </Room>
        )}
      </main>
      <footer>
        {deal?.static && <p>This is an example. All companies, people and documents in it are made up.</p>}
        <p>
          DealGraph can miss risks and misread documents. It is no legal advice, and it does not replace the people who
          read the data room. <a href="https://github.com/cesarsotovalero/dealgraph">Code and tests on GitHub</a>
        </p>
      </footer>
    </>
  )
}

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <HashRouter>
      <App />
    </HashRouter>
  </StrictMode>,
)
