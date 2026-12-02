import { useEffect, useState } from 'react'
import { AlertCircle, CheckCircle2, RefreshCw, ShieldCheck, X, XCircle } from 'lucide-react'
import { api } from '../api'
import type { PreflightCheck } from '../types'

export default function PreflightModal({ open, onClose }: { open: boolean; onClose: () => void }) {
  const [checks, setChecks] = useState<PreflightCheck[]>([])
  const [ok, setOk] = useState(false)
  const [loading, setLoading] = useState(false)

  function run() {
    setLoading(true)
    api
      .preflight()
      .then((r) => {
        setChecks(r.checks)
        setOk(r.ok)
      })
      .finally(() => setLoading(false))
  }

  useEffect(() => {
    if (open) run()
  }, [open])

  if (!open) return null

  return (
    <div className="fixed inset-0 z-50 bg-black/70 backdrop-blur-sm flex items-center justify-center p-4">
      <div className="bg-panel rounded-3xl border border-white/10 max-w-2xl w-full max-h-[90vh] overflow-hidden flex flex-col shadow-2xl">
        <div className="p-5 border-b border-white/5 flex items-center justify-between">
          <div className="flex items-center gap-2">
            <ShieldCheck className="w-5 h-5 text-neon" />
            <h3 className="font-semibold text-white">Preflight Checks</h3>
            <span
              className={`text-xs px-2 py-0.5 rounded-full font-mono ${
                ok ? 'bg-emerald-500/15 text-emerald-300' : 'bg-amber-400/15 text-amber-300'
              }`}
            >
              {ok ? 'all systems go' : 'attention needed'}
            </span>
          </div>
          <button onClick={onClose} className="p-1 rounded text-inkmuted hover:text-white">
            <X className="w-4 h-4" />
          </button>
        </div>

        <div className="p-5 space-y-3 overflow-y-auto flex-1 text-xs">
          {loading ? (
            <div className="p-8 text-center text-inkmuted font-mono flex items-center justify-center gap-2">
              <RefreshCw className="w-4 h-4 animate-spin text-neon" /> Running checks…
            </div>
          ) : (
            checks.map((c) => (
              <div
                key={c.id}
                className="rounded-2xl bg-panel2 p-3.5 border border-white/5 space-y-1 font-mono"
              >
                <div className="flex items-center justify-between">
                  <span className="font-semibold text-white font-sans text-sm flex items-center gap-2">
                    {c.status === 'ok' ? (
                      <CheckCircle2 className="w-4 h-4 text-emerald-400" />
                    ) : c.status === 'warn' ? (
                      <AlertCircle className="w-4 h-4 text-amber-300" />
                    ) : (
                      <XCircle className="w-4 h-4 text-red-400" />
                    )}
                    {c.name}
                  </span>
                  <span
                    className={`text-[10px] uppercase px-2 py-0.2 rounded ${
                      c.status === 'ok'
                        ? 'bg-emerald-500/15 text-emerald-300'
                        : c.status === 'warn'
                        ? 'bg-amber-400/15 text-amber-300'
                        : 'bg-red-500/15 text-red-300'
                    }`}
                  >
                    {c.status}
                  </span>
                </div>
                <p className="text-ink text-[11px] leading-relaxed">{c.message}</p>
                {c.hint && <p className="text-[10px] text-neon italic">→ {c.hint}</p>}
              </div>
            ))
          )}
        </div>

        <div className="p-4 border-t border-white/5 flex items-center justify-between">
          <button
            onClick={run}
            disabled={loading}
            className="px-3 py-1.5 rounded-lg bg-panel2 border border-white/10 hover:bg-white/10 text-xs text-white font-medium flex items-center gap-1.5"
          >
            <RefreshCw className={`w-3.5 h-3.5 ${loading ? 'animate-spin' : ''}`} /> Re-run checks
          </button>
          <button
            onClick={onClose}
            className="px-4 py-1.5 rounded-lg bg-accent hover:bg-accent-hot text-white text-xs font-bold glow-red"
          >
            Done
          </button>
        </div>
      </div>
    </div>
  )
}
