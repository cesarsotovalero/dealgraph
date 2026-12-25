import { useEffect, useRef } from 'react'
import { Link } from 'react-router'
import type { Step } from './api'
import { Paper } from './Paper'

/** The document behind a step, beside the page. */
export function Beside({ step, onClose }: { step: Step | undefined; onClose: () => void }) {
  const dialog = useRef<HTMLDialogElement>(null)
  useEffect(() => {
    if (step) dialog.current?.showModal()
    else dialog.current?.close()
  }, [step])
  return (
    <dialog
      ref={dialog}
      className="beside"
      onClose={onClose}
      onClick={(event) => event.target === dialog.current && onClose()}
      aria-label={step?.path}
    >
      {step && (
        <>
          <header>
            <div>
              <h2>{step.text}</h2>
              <Link to={`/documents/${step.document}`}>{step.path}</Link>
            </div>
            <button type="button" onClick={onClose}>
              Close
            </button>
          </header>
          <Paper id={step.document} line={step.line} />
        </>
      )}
    </dialog>
  )
}
