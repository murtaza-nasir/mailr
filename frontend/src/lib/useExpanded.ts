import { useState } from 'react'

/** Open or closed, remembered on this device under `key` ("1" open, "0" closed). */
export function useExpanded(key: string, initial: boolean): [boolean, () => void] {
  const [v, setV] = useState(() => {
    try {
      const s = localStorage.getItem(key)
      return s === null ? initial : s === '1'
    } catch {
      return initial
    }
  })
  return [
    v,
    () => {
      setV(!v)
      try {
        localStorage.setItem(key, v ? '0' : '1')
      } catch {
        /* private mode */
      }
    },
  ]
}
