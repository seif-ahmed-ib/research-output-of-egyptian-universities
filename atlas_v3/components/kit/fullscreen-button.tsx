'use client'

import { useEffect, useState, type RefObject } from 'react'

export function FullscreenButton({ target }: { target?: RefObject<HTMLElement | null> }) {
  const [active, setActive] = useState(false)
  const [error, setError] = useState('')

  useEffect(() => {
    const sync = () => {
      const element = target ? target.current : document.documentElement
      setActive(document.fullscreenElement !== null && document.fullscreenElement === element)
    }
    sync()
    document.addEventListener('fullscreenchange', sync)
    return () => document.removeEventListener('fullscreenchange', sync)
  }, [target])

  async function toggle() {
    const element = target ? target.current : document.documentElement
    setError('')
    try {
      if (active) await document.exitFullscreen()
      else if (element?.requestFullscreen) await element.requestFullscreen()
      else throw new Error()
    } catch {
      setError('Fullscreen is unavailable in this browser.')
    }
  }

  return (
    <>
      <button type="button" aria-pressed={active} onClick={() => void toggle()}
        className="rounded border border-border bg-popover px-3 py-2 text-sm hover:border-primary">
        {active ? 'Exit Fullscreen' : 'Fullscreen'}
      </button>
      {error && <span role="status" className="text-sm text-muted-foreground">{error}</span>}
    </>
  )
}

