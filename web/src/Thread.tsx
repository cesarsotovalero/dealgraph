import { useLayoutEffect, useRef, useState } from 'react'
import type { Step } from './api'

/** A line with some slack between two points. */
export function slack(points: [number, number][]): string {
  return points
    .map(([x, y], i) => {
      const before = points[i - 1]
      if (!before) return `M${x} ${y}`
      const pull = (y - before[1]) / 2
      return `C${before[0] - 14} ${before[1] + pull} ${x + 14} ${y - pull} ${x} ${y}`
    })
    .join('')
}

/** The steps of a finding as slips of paper, tied together by the red thread. */
export function Thread({ steps, onOpen }: { steps: Step[]; onOpen: (step: Step) => void }) {
  const list = useRef<HTMLOListElement>(null)
  const [path, setPath] = useState('')
  useLayoutEffect(() => {
    const element = list.current!
    const draw = () => {
      const all = element.getBoundingClientRect()
      const pins = [...element.querySelectorAll('.pin')].map((pin) => {
        const box = pin.getBoundingClientRect()
        return [box.x + box.width / 2 - all.x, box.y + box.height / 2 - all.y] as [number, number]
      })
      setPath(slack(pins))
    }
    draw()
    const watch = new ResizeObserver(draw)
    watch.observe(element)
    return () => watch.disconnect()
  }, [steps])
  return (
    <ol className="thread" ref={list}>
      <svg aria-hidden="true">
        <path key={steps.map((s) => s.text).join()} d={path} pathLength={1} />
      </svg>
      {steps.map((step) => (
        <li key={`${step.text}${step.document}${step.line}`}>
          <span className="pin" />
          <button type="button" className="slip" onClick={() => onOpen(step)}>
            {step.text !== step.quote && <strong>{step.text}</strong>}
            <q>{step.quote}</q>
            {Object.entries(step.called).map(([name, here]) => (
              <span key={name}>
                {here} is {name}.
              </span>
            ))}
            <small>
              {step.path.split('/').at(-1)}, page {step.page}
            </small>
          </button>
        </li>
      ))}
    </ol>
  )
}
