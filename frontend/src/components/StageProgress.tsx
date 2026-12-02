import { useEffect, useState } from 'react'
import { CheckCircle2, Clock, Loader2, Sparkles, Timer, XCircle } from 'lucide-react'
import type { Job, StageName } from '../types'

const STAGES: { id: StageName; label: string }[] = [
  { id: 'scout', label: '1. Scout' },
  { id: 'script', label: '2. Script' },
  { id: 'voice', label: '3. Voice' },
  { id: 'character', label: '4. Character' },
  { id: 'visuals', label: '5. Visuals' },
  { id: 'review', label: '6. Review' },
  { id: 'title', label: '7. Title' },
  { id: 'captions', label: '8. Captions' },
  { id: 'stitch', label: '9. Stitch' },
  { id: 'shorts', label: '10. Shorts' },
  { id: 'export', label: '11. Export' },
]

function fmt(s: number): string {
  s = Math.max(0, Math.round(s))
  const h = Math.floor(s / 3600)
  const m = Math.floor((s % 3600) / 60)
  const sec = s % 60
  if (h) return `${h}h ${m}m`
  if (m) return `${m}m ${sec}s`
  return `${sec}s`
}

export default function StageProgress({ job }: { job: Job }) {
  const currentIdx = STAGES.findIndex((s) => s.id === job.current_stage)
  const [etaScene, setEtaScene] = useState(0)
  const [etaTotal, setEtaTotal] = useState(0)

  useEffect(() => {
    const s = job.eta?.scene_eta_seconds || 0
    const t = job.eta?.total_eta_seconds || 0
    if (Math.abs(s - etaScene) > 5) setEtaScene(s)
    if (Math.abs(t - etaTotal) > 5) setEtaTotal(t)
  }, [job.eta?.scene_eta_seconds, job.eta?.total_eta_seconds])

  useEffect(() => {
    if (job.status !== 'running') return
    const id = setInterval(() => {
      setEtaScene((v) => Math.max(0, v - 1))
      setEtaTotal((v) => Math.max(0, v - 1))
    }, 1000)
    return () => clearInterval(id)
  }, [job.status])

  const doneScenes = (job.scenes || []).filter((s) => s.status === 'done').length
  const totalScenes = (job.scenes || []).length
  const eta = job.eta

  return (
    <div className="bg-panel rounded-2xl p-4 sm:p-5 border border-white/5 space-y-4">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2">
        <div>
          <div className="flex items-center gap-2 flex-wrap">
            <h3 className="font-semibold text-white">Pipeline</h3>
            <span
              className={`text-xs px-2 py-0.5 rounded-full font-mono uppercase tracking-wider ${
                job.status === 'running'
                  ? 'bg-accent/20 text-accent font-semibold'
                  : job.status === 'completed'
                  ? 'bg-emerald-500/20 text-emerald-300 font-semibold'
                  : job.status === 'paused'
                  ? 'bg-amber-400/20 text-amber-300'
                  : job.status === 'failed'
                  ? 'bg-red-500/20 text-red-300'
                  : 'bg-white/5 text-inkmuted'
              }`}
            >
              {job.status}
            </span>
            {totalScenes > 0 && job.status === 'running' && job.current_stage === 'visuals' && (
              <span className="text-xs px-2 py-0.5 rounded-full bg-white/5 text-inkmuted font-mono">
                scenes {doneScenes}/{totalScenes}
              </span>
            )}
            {job.style_format && job.style_format !== 'cinematic' && (
              <span className="text-xs px-2 py-0.5 rounded-full bg-accent/15 text-accent font-mono capitalize">
                {job.style_format}
              </span>
            )}
            {job.send_all_to_runpod && (
              <span className="text-xs px-2 py-0.5 rounded-full bg-sky-500/15 text-sky-300 font-mono">
                RunPod cloud burst
              </span>
            )}
          </div>
          <p className="text-xs text-inkmuted mt-0.5">{job.progress_message || 'Waiting…'}</p>
        </div>
        <div className="text-right font-mono">
          <span className="text-2xl font-bold text-white">{Math.round(job.progress)}</span>
          <span className="text-xs text-inkmuted">%</span>
        </div>
      </div>

      <div className="w-full h-2 bg-white/10 rounded-full overflow-hidden">
        <div
          className="h-full bg-gradient-to-r from-accent via-fuchsia-500 to-neon transition-all duration-300"
          style={{ width: `${job.progress}%` }}
        />
      </div>

      {job.status === 'running' && (
        <div className="rounded-xl p-3 bg-gradient-to-r from-accent/10 via-fuchsia-500/10 to-neon/10 border border-white/5 grid grid-cols-2 sm:grid-cols-4 gap-2 text-xs">
          <div>
            <div className="text-inkmuted flex items-center gap-1"><Timer className="w-3 h-3 text-accent" /> This scene left</div>
            <div className="font-mono text-base font-bold text-white mt-0.5">{etaScene > 0 ? fmt(etaScene) : (job.current_stage === 'visuals' ? 'computing…' : '—')}</div>
            {eta?.scene_steps_total ? (
              <div className="text-[10px] text-inkmuted font-mono">step {eta.scene_step}/{eta.scene_steps_total}</div>
            ) : null}
          </div>
          <div>
            <div className="text-inkmuted flex items-center gap-1"><Clock className="w-3 h-3 text-neon" /> Total time left</div>
            <div className="font-mono text-base font-bold text-neon mt-0.5">{etaTotal > 0 ? fmt(etaTotal) : (job.current_stage === 'visuals' ? 'computing…' : '—')}</div>
            <div className="text-[10px] text-inkmuted font-mono">{eta?.speed_label || '~28 min per clip on this GPU'}</div>
          </div>
          <div>
            <div className="text-inkmuted">Scenes</div>
            <div className="font-mono text-base font-bold text-white mt-0.5">{eta?.scene_current || 0} / {eta?.scene_total || totalScenes}</div>
            <div className="text-[10px] text-inkmuted font-mono">{eta?.scene_total ? `${Math.round(((eta.scene_current || 0) / eta.scene_total) * 100)}% scenes done` : ''}</div>
          </div>
          <div>
            <div className="text-inkmuted">Finishes around</div>
            <div className="font-mono text-sm font-semibold text-emerald-300 mt-1">{eta?.finishes_at || 'computing…'}</div>
            <div className="text-[10px] text-inkmuted">GPU memory cleared between scenes</div>
          </div>
        </div>
      )}

      <div className="grid grid-cols-2 sm:grid-cols-3 md:grid-cols-4 lg:grid-cols-6 xl:grid-cols-11 gap-1.5 text-xs">
        {STAGES.map((s, idx) => {
          const done = job.status === 'completed' || currentIdx > idx
          const current = s.id === job.current_stage && job.status === 'running'
          const failed = s.id === job.current_stage && job.status === 'failed'
          const paused = s.id === job.current_stage && job.status === 'paused'
          return (
            <div
              key={s.id}
              className={`rounded-lg px-2 py-1.5 border transition text-center flex items-center justify-center gap-1 ${
                done
                  ? 'bg-emerald-500/10 border-emerald-500/30 text-emerald-200'
                  : current
                  ? 'bg-accent/15 border-accent text-accent font-semibold animate-pulse-glow shadow glow-red'
                  : failed
                  ? 'bg-red-500/15 border-red-500 text-red-200'
                  : paused
                  ? 'bg-amber-400/15 border-amber-400 text-amber-200'
                  : 'bg-panel2 border-white/5 text-inkmuted'
              }`}
            >
              {done ? (
                <CheckCircle2 className="w-3 h-3 text-emerald-400 shrink-0" />
              ) : current ? (
                <Loader2 className="w-3 h-3 animate-spin shrink-0" />
              ) : failed ? (
                <XCircle className="w-3 h-3 text-red-400 shrink-0" />
              ) : paused ? (
                <Clock className="w-3 h-3 text-amber-300 shrink-0" />
              ) : (
                <Clock className="w-3 h-3 shrink-0 opacity-40" />
              )}
              <span className="truncate">{s.label}</span>
            </div>
          )
        })}
      </div>
    </div>
  )
}
