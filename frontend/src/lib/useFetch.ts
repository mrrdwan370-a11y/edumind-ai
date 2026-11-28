import { useCallback, useEffect, useState } from 'react'
import { api, errMsg } from './api'

export function useFetch<T = any>(url: string | null, deps: any[] = []) {
  const [data, setData] = useState<T | null>(null)
  const [loading, setLoading] = useState(!!url)
  const [error, setError] = useState('')
  const load = useCallback(() => {
    if (!url) return
    setLoading(true); setError('')
    api.get(url).then((r) => setData(r.data)).catch((e) => setError(errMsg(e))).finally(() => setLoading(false))
  }, [url])
  useEffect(load, [load, ...deps])
  return { data, loading, error, reload: load, setData }
}
