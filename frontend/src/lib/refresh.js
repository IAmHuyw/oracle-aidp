import { useEffect, useRef } from 'react'

const handlers = new Set()

/** Lets the refresh button in the header reload this page's own data. */
export function useRefresh(reload) {
  const latest = useRef(reload)
  latest.current = reload
  useEffect(() => {
    const handler = () => latest.current()
    handlers.add(handler)
    return () => handlers.delete(handler)
  }, [])
}

export const refreshPage = () => Promise.all([...handlers].map((handler) => handler()))
