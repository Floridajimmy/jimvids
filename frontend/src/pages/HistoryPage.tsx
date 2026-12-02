import { useEffect, useState } from 'react'
import { Clock, Copy, Film, Loader2, Play, RefreshCw, Trash2, Wand2 } from 'lucide-react'
import { api, mediaUrl } from '../api'
import type { Job } from '../types'
import { useToast } from '../components/Toast'

interface Props {
  onOpen: (id: string) => void
  onNew: () => void
}

export default function HistoryPage({ onOpen, onNew }: Props) {
  const [jobs, setJobs] = useState<Job[]>([])
  const [loading, setLoading] = useState(false)
  const [acting, setActing] = useState<string | null>(null)
  const { toast } = useToast()

  function load() {
    setLoading(true)
    api.listJobs().then(setJobs).finally(() => setLoading(false))
  }

  useEffect(load, [])

  async function del(id: string, e: React.MouseEvent) {
    e.stopPropagation()
    if (!confirm('Delete this job?')) return
    setActing(id)
    toast('Deleting job…', 'info')
    try {
      await api.deleteJob(id)
      toast('Job deleted', 'ok')
      load()
    } catch {
      toast('Delete failed', 'err')
    } finally {
      setActing(null)
    }
  }

  async function resume(id: string, e: React.MouseEvent) {
    e.stopPropagation()
    setActing(id)
    toast('Resuming pipeline…', 'info')
    try {
      await api.startJob(id)
      toast('Job resumed', 'ok')
      onOpen(id)
    } catch {
      toast('Resume failed', 'err')
    } finally {
      setActing(null)
    }
  }
  async function dup(id: string, e: React.MouseEvent) {
    e.stopPropagation()
    setActing(id)
    toast('Duplicating video…', 'info')
    try {
      const res = await api.cloneJob(id)
      toast('Duplicated — opening new job', 'ok')
      onOpen(res.id)
    } catch {
      toast('Duplicate failed', 'err')
    } finally {
      setActing(null)
    }
  }

  return (
    <div className="max-w-7xl mx-auto px-4 py-8 space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
        <div>
          <h2 className="text-2xl font-bold text-white tracking-tight">Job History</h2>
          <p className="text-xs text-inkmuted mt-0.5">
            All jobs are persisted and resumable after restarting JimVids or ComfyUI.
          </p>
        </div>
        <div className="flex items-center gap-2">
          <button
            onClick={() => {
              load()
              toast('History refreshed', 'info')
            }}
            className="p-2 rounded-lg bg-panel border border-white/5 text-inkmuted hover:text-white"
            title="Refresh"
          >
            <RefreshCw className={`w-4 h-4 ${loading ? 'animate-spin' : ''}`} />
          </button>
          <button
            onClick={onNew}
            className="px-3.5 py-1.5 rounded-lg bg-accent hover:bg-accent-hot text-white text-xs font-bold glow-red flex items-center gap-1.5"
          >
            <Wand2 className="w-3.5 h-3.5" /> New Video
          </button>
        </div>
      </div>

      {jobs.length === 0 ? (
        <div className="bg-panel rounded-3xl p-12 border border-white/5 text-center text-xs font-mono text-inkmuted space-y-3">
          <Film className="w-10 h-10 mx-auto text-inkmuted opacity-40" />
          <p>No jobs yet. Create your first faceless video.</p>
          <button onClick={onNew} className="px-4 py-2 rounded-xl bg-accent text-white text-xs font-bold glow-red">
            Create Video
          </button>
        </div>
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
          {jobs.map((j) => (
            <div
              key={j.id}
              onClick={() => onOpen(j.id)}
              className="rounded-3xl bg-panel border border-white/5 hover:border-white/15 transition p-4 space-y-3 cursor-pointer flex flex-col justify-between"
            >
              <div className="space-y-2">
                <div className="aspect-video rounded-2xl overflow-hidden bg-black relative flex items-center justify-center">
                  {j.thumbnail_path ? (
                    <img src={mediaUrl(j.thumbnail_path)} className="w-full h-full object-cover" alt="thumb" />
                  ) : (
                    <Film className="w-10 h-10 text-inkmuted opacity-30" />
                  )}
                  <span className="absolute top-2 left-2 text-[10px] font-mono px-2 py-0.5 rounded bg-black/75 text-white">
                    {j.style_preset}
                  </span>
                  <span
                    className={`absolute top-2 right-2 text-[10px] font-mono uppercase px-2 py-0.5 rounded ${
                      j.status === 'completed'
                        ? 'bg-emerald-500/25 text-emerald-300'
                        : j.status === 'running'
                        ? 'bg-accent/25 text-accent'
                        : j.status === 'paused'
                        ? 'bg-amber-400/25 text-amber-300'
                        : j.status === 'failed'
                        ? 'bg-red-500/25 text-red-300'
                        : 'bg-white/10 text-inkmuted'
                    }`}
                  >
                    {j.status}
                  </span>
                </div>
                <div>
                  <h3 className="font-bold text-sm text-white line-clamp-1">{j.topic}</h3>
                  <p className="text-[11px] text-inkmuted line-clamp-1 font-mono">{j.title_text || j.id}</p>
                </div>
              </div>

              <div className="space-y-2 text-xs font-mono">
                <div className="w-full h-1 bg-white/10 rounded-full overflow-hidden">
                  <div
                    className="h-full bg-gradient-to-r from-accent to-neon"
                    style={{ width: `${j.progress}%` }}
                  />
                </div>
                <div className="flex items-center justify-between text-[11px] text-inkmuted">
                  <span>stage: {j.current_stage}</span>
                  <span>{Math.round(j.progress)}%</span>
                </div>
                <div className="flex items-center justify-between pt-1 border-t border-white/5 text-[11px] text-inkmuted">
                  <span className="flex items-center gap-1">
                    <Clock className="w-3 h-3" /> {j.created_at.slice(0, 10)}
                  </span>
                  <div className="flex items-center gap-1">
                    {j.status !== 'completed' && j.status !== 'running' && (
                      <button
                        onClick={(e) => resume(j.id, e)}
                        disabled={acting === j.id}
                        className="px-2 py-0.5 rounded bg-accent/20 border border-accent/40 text-accent hover:bg-accent/30 flex items-center gap-1 font-bold disabled:opacity-40"
                      >
                        {acting === j.id ? <Loader2 className="w-3 h-3 animate-spin" /> : <Play className="w-3 h-3" />} resume
                      </button>
                    )}
                    <button
                      onClick={(e) => dup(j.id, e)}
                      disabled={acting === j.id}
                      className="p-1 rounded hover:bg-white/5 hover:text-white disabled:opacity-40"
                      title="Duplicate this video (new editable copy)"
                    >
                      {acting === j.id ? <Loader2 className="w-3 h-3 animate-spin" /> : <Copy className="w-3 h-3 text-inkmuted" />}
                    </button>
                    <button
                      onClick={(e) => del(j.id, e)}
                      disabled={acting === j.id}
                      className="p-1 rounded hover:bg-white/5 hover:text-red-300 disabled:opacity-40"
                    >
                      {acting === j.id ? <Loader2 className="w-3 h-3 animate-spin" /> : <Trash2 className="w-3 h-3" />}
                    </button>
                  </div>
                </div>
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  )
}
