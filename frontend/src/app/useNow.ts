import { useEffect, useState } from 'react'

/** Текущее время, которое само идёт вперёд: для «осталось 3 мин» и полосок. */
export function useNow(every = 1000) {
  const [now, setNow] = useState(Date.now)
  useEffect(() => {
    const timer = setInterval(() => setNow(Date.now()), every)
    return () => clearInterval(timer)
  }, [every])
  return now
}
