/** Lists of background jobs, and one job followed while it runs. */
import { useCallback, useEffect, useState } from 'react'
import { errorMessage } from '../services/api'
import type { Job, JobSummary } from '../types/research'

const active = (status: string) => status === 'queued' || status === 'running'

export function useJobList<Config>(load: () => Promise<Array<JobSummary<Config>>>) {
  const [jobs, setJobs] = useState<Array<JobSummary<Config>> | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [version, setVersion] = useState(0)

  useEffect(() => {
    let live = true
    let timer: number | undefined
    const refresh = async () => {
      let again: boolean
      try {
        const list = await load()
        if (!live) return
        setJobs(list)
        setError(null)
        again = list.some((j) => active(j.status))
      } catch (e) {
        if (!live) return
        setError(errorMessage(e))
        again = true
      }
      if (again) timer = window.setTimeout(refresh, 1500)
    }
    void refresh()
    return () => {
      live = false
      window.clearTimeout(timer)
    }
  }, [load, version])

  const reload = useCallback(() => setVersion((n) => n + 1), [])
  return { jobs, error, reload }
}

export function useJob<R, P, C>(id: string | null, load: (id: string) => Promise<Job<R, P, C>>) {
  const [job, setJob] = useState<Job<R, P, C> | null>(null)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    if (!id) return
    let live = true
    let timer: number | undefined
    const poll = async () => {
      try {
        const next = await load(id)
        if (!live) return
        setJob(next)
        setError(null)
        if (active(next.status)) timer = window.setTimeout(poll, 900)
      } catch (e) {
        if (!live) return
        setError(errorMessage(e))
        timer = window.setTimeout(poll, 2500)
      }
    }
    void poll()
    return () => {
      live = false
      window.clearTimeout(timer)
    }
  }, [id, load])

  return { job: job && job.id === id ? job : null, error }
}
