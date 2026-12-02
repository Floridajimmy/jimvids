import { useEffect, useState } from 'react'
import { Cpu, Loader2, Trash2 } from 'lucide-react'
import { api } from '../api'
import type { GPUStatus } from '../types'
import { useToast } from './Toast'

export default function GPUStatusBadge() {
  const [st, setSt] = useState<GPUStatus>({
    available: false,
    name: '—',
    vram_total_gb: 24,
    vram_used_gb: 0,
    vram_free_gb: 24,
    busy: false,
    busy_reason: 'idle',
  })
  const [clearing, setClearing] = useState(false)
  const { toast } = useToast()

  useEffect(() => {
    let ws: WebSocket | null = null
    try {
      const proto = location.protocol === 'https:' ? 'wss' : 'ws'
      ws = new WebSocket(`${proto}://${location.host}/ws/gpu`)
      ws.onmessage = (e) => {
        try {
          setSt(JSON.parse(e.data))
        } catch {}
      }
    } catch {}
    const t = setInterval(() => api.getGPU().then(setSt).catch(() => {}), 4000)
    return () => {
      ws?.close()
      clearInterval(t)
    }
  }, [])

  const ratio = st.vram_total_gb ? Math.min(100, Math.round((st.vram_used_gb / st.vram_total_gb) * 100)) : 0

  async function clearNow() {
    setClearing(true)
    toast('Unloading ComfyUI models & freeing VRAM…', 'info')
    try {
      const r = await api.clearGPU()
      setSt(r.gpu)
      toast('VRAM freed — ComfyUI models unloaded', 'ok')
    } catch {
      toast('Could not reach ComfyUI memory endpoint', 'err')
    } finally {
      setClearing(false)
    }
  }

  return (
    <div
      className="flex items-center gap-2 px-2.5 py-1.5 rounded-lg bg-panel2 border border-white/5 text-xs font-mono"
      title={`${st.name} — ${st.busy_reason}`}
    >
      <div className="flex items-center gap-1.5">
        <Cpu className={`w-3.5 h-3.5 ${st.busy ? 'text-accent animate-pulse' : 'text-neon'}`} />
        <span className="text-[11px] font-sans font-medium text-white hidden lg:inline">
          {st.available ? st.name.replace('NVIDIA GeForce ', '').replace('NVIDIA ', '') : 'GPU (sim)'}
        </span>
      </div>
      <div className="hidden sm:flex items-center gap-1.5">
        <div className="w-16 h-1.5 bg-white/10 rounded-full overflow-hidden">
          <div
            className={`h-full transition-all ${
              ratio > 90 ? 'bg-accent' : ratio > 75 ? 'bg-amber-400' : 'bg-neon'
            }`}
            style={{ width: `${ratio}%` }}
          />
        </div>
        <span className="text-[11px] text-inkmuted">{ratio}%</span>
      </div>
      <span
        className={`px-1.5 py-0.2 rounded text-[10px] uppercase tracking-wide font-sans ${
          st.busy ? 'bg-accent/20 text-accent font-semibold' : 'bg-emerald-500/15 text-emerald-300'
        }`}
      >
        {st.busy ? 'busy' : 'idle'}
      </span>
      <button
        onClick={clearNow}
        disabled={clearing}
        title="Unload ComfyUI models & free VRAM"
        className="p-1 rounded hover:bg-white/5 text-inkmuted hover:text-white disabled:opacity-40"
      >
        {clearing ? <Loader2 className="w-3 h-3 animate-spin" /> : <Trash2 className="w-3 h-3" />}
      </button>
    </div>
  )
}
