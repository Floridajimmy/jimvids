import { useEffect, useRef, useState } from 'react'
import { AlertCircle, CheckCircle2, ChevronRight, Info, RefreshCw, Terminal, XCircle } from 'lucide-react'
import { api } from '../api'
import type { LogEntry } from '../types'

export default function LogsViewer({ jobId }: { jobId: string }) {
  const [logs, setLogs] = useState<LogEntry[]>([])
  const [level, setLevel] = useState<string>('ALL')
  const [stage, setStage] = useState<string>('ALL')
  const [auto, setAuto] = useState(true)
  const [open, setOpen] = useState(false)
  const bottomRef = useRef<HTMLDivElement>(null)

  function fetchLogs() {
    api.getLogs(jobId).then(setLogs).catch(() => {})
  }

  useEffect(() => {
    fetchLogs()
    if (!auto) return
    const t = setInterval(fetchLogs, 2500)
    return () => clearInterval(t)
  }, [jobId, auto])

  useEffect(() => {
    if (auto && open) bottomRef.current?.scrollIntoView({ behavior: 'smooth' })
  }, [logs, auto, open])

  const stages = ['ALL', ...Array.from(new Set(logs.map((l) => l.stage))).filter(Boolean)]
  const filtered = logs.filter((l) => (level === 'ALL' || l.level === level) && (stage === 'ALL' || l.stage === stage))

  const errors = logs.filter((l) => l.level === 'ERROR').length
  const warns = logs.filter((l) => l.level === 'WARN').length

  return (
    <div className="bg-panel rounded-2xl border border-white/5 overflow-hidden text-xs">
      <button
        onClick={() => setOpen(!open)}
        className="w-full p-4 flex items-center justify-between text-left hover:bg-white/[0.02]"
      >
        <div className="flex items-center gap-2">
          <Terminal className="w-4 h-4 text-neon" />
          <span className="font-semibold text-white">Live Logs</span>
          <span className="font-mono text-[11px] text-inkmuted">{logs.length} entries</span>
          {errors > 0 && (
            <span className="px-1.5 py-0.2 rounded bg-red-500/20 text-red-300 font-mono text-[10px]">
              {errors} errors
            </span>
          )}
          {warns > 0 && (
            <span className="px-1.5 py-0.2 rounded bg-amber-400/20 text-amber-300 font-mono text-[10px]">
              {warns} warns
            </span>
          )}
        </div>
        <div className="flex items-center gap-2 text-inkmuted">
          <span className="text-[11px] font-mono">{auto ? 'tailing' : 'paused'}</span>
          <ChevronRight className={`w-4 h-4 transition ${open ? 'rotate-90' : ''}`} />
        </div>
      </button>

      {open && (
        <div className="p-4 pt-0 space-y-3 border-t border-white/5">
          <div className="flex flex-wrap items-center justify-between gap-2 text-[11px]">
            <div className="flex items-center gap-1 font-mono">
              <span className="text-inkmuted">level:</span>
              {['ALL', 'INFO', 'WARN', 'ERROR'].map((lvl) => (
                <button
                  key={lvl}
                  onClick={() => setLevel(lvl)}
                  className={`px-2 py-0.5 rounded ${level === lvl ? 'bg-white/10 text-white font-semibold' : 'text-inkmuted'}`}
                >
                  {lvl}
                </button>
              ))}
            </div>
            <div className="flex items-center gap-2 font-mono">
              <select
                value={stage}
                onChange={(e) => setStage(e.target.value)}
                className="bg-panel2 border border-white/10 rounded px-2 py-0.5 text-ink"
              >
                {stages.map((s) => (
                  <option key={s} value={s}>
                    {s}
                  </option>
                ))}
              </select>
              <button
                onClick={() => setAuto(!auto)}
                className={`px-2 py-0.5 rounded ${auto ? 'bg-neon/15 text-neon font-semibold' : 'text-inkmuted'}`}
              >
                auto-scroll
              </button>
              <button onClick={fetchLogs} className="p-1 text-inkmuted hover:text-white" title="Refresh">
                <RefreshCw className="w-3 h-3" />
              </button>
            </div>
          </div>

          <div className="bg-bg rounded-xl p-3 max-h-72 overflow-y-auto font-mono space-y-1">
            {filtered.length === 0 ? (
              <div className="text-inkmuted text-[11px]">No logs yet.</div>
            ) : (
              filtered.map((l) => (
                <div key={l.id} className="flex items-start gap-2 leading-relaxed">
                  <span className="text-[10px] text-inkmuted shrink-0">
                    {l.created_at.slice(11, 19)}
                  </span>
                  <span
                    className={`shrink-0 px-1 rounded text-[9px] uppercase font-bold ${
                      l.level === 'ERROR'
                        ? 'bg-red-500/20 text-red-300'
                        : l.level === 'WARN'
                        ? 'bg-amber-400/20 text-amber-300'
                        : 'bg-white/5 text-inkmuted'
                    }`}
                  >
                    {l.level}
                  </span>
                  <span className="text-[10px] text-neon shrink-0">[{l.stage}]</span>
                  <span className={l.level === 'ERROR' ? 'text-red-200' : l.level === 'WARN' ? 'text-amber-200' : 'text-ink'}>
                    {l.message}
                  </span>
                </div>
              ))
            )}
            <div ref={bottomRef} />
          </div>
        </div>
      )}
    </div>
  )
}
