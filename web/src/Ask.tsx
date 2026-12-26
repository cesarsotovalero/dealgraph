import { useState } from 'react'
import { type Answer, get, type Step, useData, useRoom } from './api'
import { Beside } from './Beside'
import { Thread } from './Thread'

export function Ask() {
  const { deal, viewer } = useRoom()
  // Another viewer has other answers, so everything starts again.
  return deal.static ? <Prepared key={viewer} /> : <Live key={viewer} />
}

function Prepared() {
  const { viewer } = useRoom()
  const { data, error } = useData<Answer[]>(`${viewer}/answers.json`)
  const [chosen, setChosen] = useState(0)
  if (error) return <p className="problem">{error}</p>
  if (!data) return <p className="quiet">Loading the questions</p>
  const answer = data[chosen]
  return (
    <>
      <h1>Ask the documents</h1>
      <p>This page has no server, so it knows these questions only. Run DealGraph on your computer to ask your own.</p>
      <Examples questions={data.map((a) => a.question)} chosen={answer?.question} onChoose={(_, i) => setChosen(i)} />
      {answer && <Shown answer={answer} />}
    </>
  )
}

function Live() {
  const { deal, viewer } = useRoom()
  const [text, setText] = useState('')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string>()
  const [answer, setAnswer] = useState<Answer>()
  async function ask(question: string) {
    setText(question)
    setBusy(true)
    setError(undefined)
    setAnswer(undefined)
    try {
      setAnswer(await get<Answer>(`${viewer}/ask`, { text: question }))
    } catch (e) {
      setError((e as Error).message)
    }
    setBusy(false)
  }
  return (
    <>
      <h1>Ask the documents</h1>
      <form
        className="ask"
        onSubmit={(event) => {
          event.preventDefault()
          if (text.trim()) void ask(text.trim())
        }}
      >
        <input
          value={text}
          onChange={(event) => setText(event.target.value)}
          aria-label="Question in Swedish or English"
          placeholder="Ask in Swedish or English"
        />
        <button type="submit" className="main" disabled={busy}>
          {busy ? 'Reading' : 'Ask'}
        </button>
      </form>
      <Examples questions={deal.questions} chosen={text} onChoose={(q) => void ask(q)} />
      {error && <p className="problem">{error}</p>}
      {answer && <Shown answer={answer} />}
    </>
  )
}

function Examples(props: { questions: string[]; chosen?: string; onChoose: (question: string, i: number) => void }) {
  return (
    <ul className="examples">
      {props.questions.map((q, i) => (
        <li key={q}>
          <button type="button" aria-pressed={q === props.chosen} onClick={() => props.onChoose(q, i)}>
            {q}
          </button>
        </li>
      ))}
    </ul>
  )
}

/** The plan in words, so that a wrong reading of the question is easy to see. */
export function words({ start, name, links, only }: NonNullable<Answer['plan']>): string {
  const from = (['one name', 'company for sale'].includes(start) && name) || start
  return `Start at ${from}${links.map((l) => `, follow “${l}”`).join('')}${only ? `, keep only ${only}` : ''}.`
}

function Shown({ answer }: { answer: Answer }) {
  const [open, setOpen] = useState<Step>()
  return (
    <section className="folder answer" aria-live="polite">
      {answer.results.length === 0 ? (
        <h2>The documents that you may open don't answer this</h2>
      ) : (
        <h2>{answer.results.map((r) => r.name).join(', ')}</h2>
      )}
      <p>
        {answer.way === 'graph' && answer.plan
          ? `Found in the graph. ${words(answer.plan)}`
          : 'The graph has no answer, so the model read the closest passages of the text.'}
      </p>
      {answer.results.map((r) => (
        <div key={r.name}>
          {answer.results.length > 1 && <h3>{r.name}</h3>}
          <Thread steps={r.steps} onOpen={setOpen} />
        </div>
      ))}
      <Beside step={open} onClose={() => setOpen(undefined)} />
    </section>
  )
}
