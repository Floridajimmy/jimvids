import { useEffect, useRef, useState } from 'react'
import {
  AlertCircle,
  ArrowDown,
  ArrowUp,
  Check,
  CheckCircle2,
  ChevronDown,
  ChevronUp,
  Cloud,
  Cpu,
  Film,
  Image as ImageIcon,
  Loader2,
  Mic,
  RefreshCw,
  Sparkles,
  Upload,
  X,
} from 'lucide-react'
import { api, mediaUrl } from '../api'
import type { ConfigData, Job, RenderResolution, Scene, SceneTarget } from '../types'
import { useToast } from './Toast'

const ENTERTAINING_MESSAGES = [
  'LTX 2.5 is painting frame by frame…',
  'Teaching pixels how to move…',
  'Cinematic magic in progress…',
  'GPU working hard so you don\'t have to…',
  'Clearing the stage for the next shot…',
  'Dialing in the lighting…',
  'Generating motion, not excuses…',
]

const NEGATIVE_PRESETS: Array<{ label: string; value: string }> = [
  { label: 'None', value: '' },
  { label: 'Clean corporate', value: 'dark, gritty, scary, grotesque, disturbing imagery, horror' },
  { label: 'Photorealistic', value: 'cartoon, anime, 3D render, over-saturated, CGI, painting' },
  { label: 'Dark cinematic', value: 'washed out, flat lighting, blown-out highlights, daytime' },
  { label: 'Low motion / static', value: 'shaky camera, warp artifacts, extreme zoom, blur' },
  { label: 'Presentation-safe', value: 'cluttered background, text overlay, logos, watermarks' },
]

const PROMPT_ENHANCERS = [
  'cinematic slow pan',
  'shallow depth of field, bokeh',
  'golden hour lighting',
  'macro lens, extreme close-up',
  'wide establishing shot',
]

export default function SceneGrid({ job, onRefresh }: { job: Job; onRefresh: () => void }) {
  const scenes = job.scenes || []
  const done = scenes.filter((s) => s.status === 'done').length
  const approved = scenes.filter((s) => s.approved).length
  const [approvingAll, setApprovingAll] = useState(false)
  const [selected, setSelected] = useState<Set<number>>(new Set())
  const [batchBusy, setBatchBusy] = useState(false)
  const [cfg, setCfg] = useState<ConfigData | null>(null)
  const [reorderMode, setReorderMode] = useState(false)
  const [order, setOrder] = useState<number[]>([])
  const { toast } = useToast()
  const scenesKey = (job.scenes || []).map((s) => s.id).join(',')
  useEffect(() => { setOrder((job.scenes || []).map((s) => s.id)) }, [scenesKey])

  useEffect(() => {
    api.getConfig().then(setCfg).catch(() => {})
  }, [])

  function toggleSelect(id: number) {
    setSelected((prev) => {
      const next = new Set(prev)
      if (next.has(id)) next.delete(id)
      else next.add(id)
      return next
    })
  }
  function selectAll() {
    setSelected(new Set(scenes.map((s) => s.id)))
  }
  function clearSelection() {
    setSelected(new Set())
  }

  async function approveAll() {
    setApprovingAll(true)
    try {
      await api.approveAllScenes(job.id)
      toast('All scenes approved', 'ok')
      onRefresh()
    } catch (e: any) {
      toast(`Approve all failed: ${e.message}`, 'err')
    } finally {
      setApprovingAll(false)
    }
  }

  async function runBatch(action: 'approve' | 'unapprove' | 'reroll') {
    if (selected.size === 0) return
    setBatchBusy(true)
    const count = selected.size
    try {
      await api.batchScenes(job.id, { action, scene_ids: Array.from(selected) })
      if (action === 'approve') toast(`${count} scene(s) approved`, 'ok')
      if (action === 'unapprove') toast(`${count} scene(s) unapproved`, 'info')
      if (action === 'reroll') toast(`Batch reroll started (${count} scene(s))`, 'info')
      onRefresh()
    } catch (e: any) {
      toast(`Batch action failed: ${e.message}`, 'err')
    } finally {
      setBatchBusy(false)
    }
  }

  async function toggleMasterRunPod() {
    try {
      await api.setSendAllToRunpod(job.id, !job.send_all_to_runpod)
      toast(!job.send_all_to_runpod ? 'All scenes → RunPod cloud burst' : 'Scenes render on this GPU', 'ok')
      onRefresh()
    } catch (e: any) {
      toast(e.message, 'err')
    }
  }

  const runpodReady = !!(cfg?.runpod_api_key && cfg?.runpod_endpoint_id)

  return (
    <div className="space-y-4">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
        <div>
          <div className="flex items-center gap-2 flex-wrap">
            <h3 className="text-lg font-semibold text-white">Scene clips</h3>
            <span className="text-xs px-2 py-0.5 rounded-full bg-white/5 font-mono text-inkmuted">
              {done}/{scenes.length} ready
            </span>
            <span
              className={`text-xs px-2 py-0.5 rounded-full font-mono ${
                approved === scenes.length && scenes.length > 0
                  ? 'bg-emerald-500/15 text-emerald-300'
                  : 'bg-white/5 text-inkmuted'
              }`}
            >
              {approved}/{scenes.length} approved
            </span>
            {runpodReady && (
              <button
                type="button"
                onClick={toggleMasterRunPod}
                className={`text-xs px-2.5 py-0.5 rounded-full font-mono flex items-center gap-1 transition border ${
                  job.send_all_to_runpod
                    ? 'bg-sky-500/15 border-sky-400 text-sky-300'
                    : 'bg-white/5 border-white/10 text-inkmuted hover:text-white'
                }`}
                title="Override: render every scene on RunPod instead of this GPU"
              >
                <Cloud className="w-3 h-3" />
                {job.send_all_to_runpod ? 'All → RunPod' : 'Send all → RunPod'}
              </button>
            )}
          </div>
          <p className="text-xs text-inkmuted mt-0.5">
            Measured on this 3090: ≈28 min per 6-second clip. Live ETA above. Pick <strong>Local</strong> or <strong>RunPod</strong> per scene (cloud renders in ~2–4 min each).
          </p>
        </div>
        <div className="flex items-center gap-2 text-xs flex-wrap">
          <button
            onClick={approveAll}
            disabled={approvingAll}
            className="px-3 py-1.5 rounded-lg bg-panel2 border border-white/5 text-ink hover:text-white flex items-center gap-1.5 disabled:opacity-40"
          >
            {approvingAll ? <Loader2 className="w-3.5 h-3.5 animate-spin" /> : <Check className="w-3.5 h-3.5" />}
            Approve all scenes
          </button>
          <button
            onClick={async () => {
              if (reorderMode) {
                try {
                  await api.reorderScenes(job.id, order)
                  toast('Scene order saved', 'ok')
                  onRefresh()
                } catch (e: any) { toast(e.message || 'Reorder failed', 'err') }
              }
              setReorderMode(!reorderMode)
            }}
            className={`px-3 py-1.5 rounded-lg border text-xs font-mono flex items-center gap-1.5 transition ${reorderMode ? 'bg-amber-500/20 border-amber-400 text-amber-300' : 'bg-panel2 border-white/5 text-ink hover:text-white'}`}
          >
            {reorderMode ? 'Save order' : 'Reorder'}
          </button>
        </div>
      </div>

      {selected.size > 0 && (
        <div className="flex flex-wrap items-center justify-between gap-2 p-3 rounded-xl bg-accent/10 border border-accent/30 text-xs">
          <div className="flex items-center gap-2">
            <span className="font-mono text-white font-bold">{selected.size}</span>
            <span className="text-ink">scene(s) selected</span>
          </div>
          <div className="flex items-center gap-1.5 flex-wrap">
            <button
              onClick={() => runBatch('approve')}
              disabled={batchBusy}
              className="px-2.5 py-1 rounded bg-emerald-500/20 text-emerald-300 hover:bg-emerald-500/30 font-mono disabled:opacity-40 flex items-center gap-1"
            >
              <CheckCircle2 className="w-3 h-3" /> Approve
            </button>
            <button
              onClick={() => runBatch('unapprove')}
              disabled={batchBusy}
              className="px-2.5 py-1 rounded bg-panel2 border border-white/5 text-ink hover:text-white font-mono disabled:opacity-40"
            >
              Unapprove
            </button>
            <button
              onClick={() => runBatch('reroll')}
              disabled={batchBusy}
              className="px-2.5 py-1 rounded bg-panel2 border border-white/5 text-accent hover:border-accent/40 font-mono disabled:opacity-40 flex items-center gap-1"
            >
              {batchBusy ? <Loader2 className="w-3.5 h-3.5 animate-spin" /> : <RefreshCw className="w-3 h-3" />}
              Reroll
            </button>
            <button onClick={selectAll} className="px-2.5 py-1 rounded text-inkmuted hover:text-white font-mono">
              Select all
            </button>
            <button
              onClick={clearSelection}
              className="px-1.5 py-1 rounded text-inkmuted hover:text-white font-mono flex items-center gap-0.5"
            >
              <X className="w-3 h-3" /> Clear
            </button>
          </div>
        </div>
      )}

      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
        {scenes.map((sc, i) => (
          <SceneCard
            key={sc.id}
            scene={sc}
            index={i}
            jobId={job.id}
            runpodReady={runpodReady}
            selected={selected.has(sc.id)}
            onToggleSelect={() => toggleSelect(sc.id)}
            onRefresh={onRefresh}
            reorderMode={reorderMode}
            onMoveUp={() => {
              const ids = scenes.map((s) => s.id)
              const idx = ids.indexOf(sc.id)
              if (idx > 0) { const next = ids.slice(); ;[next[idx - 1], next[idx]] = [next[idx], next[idx - 1]]; setOrder(next) }
            }}
            onMoveDown={() => {
              const ids = scenes.map((s) => s.id)
              const idx = ids.indexOf(sc.id)
              if (idx < ids.length - 1) { const next = ids.slice(); ;[next[idx + 1], next[idx]] = [next[idx], next[idx + 1]]; setOrder(next) }
            }}
          />
        ))}
      </div>
    </div>
  )
}

function SceneCard({
  scene: sc,
  index,
  jobId,
  runpodReady,
  selected,
  onToggleSelect,
  onRefresh,
  reorderMode,
  onMoveUp,
  onMoveDown,
}: {
  scene: Scene
  index: number
  jobId: string
  runpodReady: boolean
  selected: boolean
  onToggleSelect: () => void
  onRefresh: () => void
  reorderMode?: boolean
  onMoveUp?: () => void
  onMoveDown?: () => void
}) {
  const [openPrompt, setOpenPrompt] = useState(false)
  const [override, setOverride] = useState(sc.visual_prompt)
  const [rerolling, setRerolling] = useState(false)
  const [negative, setNegative] = useState('')
  const [msgIdx, setMsgIdx] = useState(index % ENTERTAINING_MESSAGES.length)
  const startImgRef = useRef<HTMLInputElement>(null)
  const vidRef = useRef<HTMLInputElement>(null)
  const audRef = useRef<HTMLInputElement>(null)
  const { toast } = useToast()

  useEffect(() => {
    if (sc.status !== 'rendering') return
    const id = setInterval(() => setMsgIdx((i) => (i + 1) % ENTERTAINING_MESSAGES.length), 4200)
    return () => clearInterval(id)
  }, [sc.status])

  function buildPrompt(): string {
    const base = override.trim()
    if (!negative.trim()) return base
    return `${base} --negative ${negative.trim()}`
  }

  function applyEnhancer(chip: string) {
    setOverride((prev) => (prev ? `${prev}, ${chip}` : chip))
  }

  async function reroll() {
    setRerolling(true)
    toast(`Scene #${sc.id}: render queued…`, 'info')
    try {
      const finalPrompt = buildPrompt()
      await api.rerollScene(jobId, sc.id, finalPrompt !== sc.visual_prompt ? finalPrompt : undefined)
      toast(`Scene #${sc.id} reroll finished`, 'ok')
      onRefresh()
    } catch (e: any) {
      toast(`Reroll failed: ${e.message}`, 'err')
    } finally {
      setRerolling(false)
    }
  }

  async function toggleApprove() {
    if (sc.approved) {
      await api.unapproveScene(jobId, sc.id)
      toast(`Scene #${sc.id} unapproved`, 'info')
    } else {
      await api.approveScene(jobId, sc.id)
      toast(`Scene #${sc.id} approved`, 'ok')
    }
    onRefresh()
  }

  async function cycleTarget() {
    if (!runpodReady) {
      toast('Add RunPod API key + endpoint in Settings first', 'info')
      return
    }
    const next: SceneTarget = sc.target === 'runpod' ? 'local' : 'runpod'
    try {
      await api.setSceneTarget(jobId, sc.id, next)
      toast(`Scene #${sc.id} → ${next === 'runpod' ? 'RunPod cloud' : 'local GPU'}`, 'ok')
      onRefresh()
    } catch (e: any) {
      toast(e.message, 'err')
    }
  }

  async function changeResolution(res: string) {
    const value = (res || null) as RenderResolution | null
    try {
      await api.setSceneResolution(jobId, sc.id, value)
      toast(`Scene #${sc.id} resolution: ${res || 'default'}`, 'ok')
      onRefresh()
    } catch (e: any) {
      toast(e.message, 'err')
    }
  }

  const statusColor =
    sc.status === 'done'
      ? 'bg-emerald-500/15 text-emerald-300'
      : sc.status === 'rendering'
      ? 'bg-accent/20 text-accent animate-pulse'
      : sc.status === 'failed'
      ? 'bg-red-500/20 text-red-300'
      : 'bg-white/5 text-inkmuted'

  const dur = sc.video_duration || sc.audio_duration
  const compliant = dur > 0 && dur <= 12.1

  return (
    <div
      className={`rounded-2xl overflow-hidden border bg-panel2 flex flex-col transition ${
        selected ? 'border-accent shadow glow-red' : sc.status === 'rendering' ? 'border-accent shadow glow-red' : 'border-white/5 hover:border-white/10'
      }`}
    >
      <div className="relative aspect-video bg-black flex items-center justify-center">
        {sc.video_path ? (
          <video
            src={mediaUrl(sc.video_path)}
            controls
            playsInline
            preload="metadata"
            className="w-full h-full object-cover"
          />
        ) : (
          <div className="text-center text-xs text-inkmuted font-mono p-4 space-y-1">
            {sc.status === 'rendering' ? (
              <>
                <div className="flex items-center justify-center gap-1.5 text-accent">
                  <Loader2 className="w-4 h-4 animate-spin" />
                  <span className="font-bold">Rendering clip #{sc.id}</span>
                </div>
                <div className="text-[11px] text-inkmuted italic max-w-xs">{ENTERTAINING_MESSAGES[msgIdx]}</div>
              </>
            ) : sc.status === 'failed' ? (
              <span className="text-red-300">Render failed</span>
            ) : (
              'Pending render'
            )}
          </div>
        )}
        <label className="absolute top-2 left-2 flex items-center gap-1 cursor-pointer z-10">
          <input
            type="checkbox"
            checked={selected}
            onChange={onToggleSelect}
            className="w-4 h-4 rounded accent-accent cursor-pointer"
          />
          <span className="text-[11px] font-mono font-semibold px-1.5 py-0.5 rounded bg-black/70 text-white">
            #{sc.id}
          </span>
          {reorderMode && (
            <span className="flex items-center gap-0.5" onClick={(e) => e.stopPropagation()}>
              <button type="button" onClick={onMoveUp} className="px-1 py-0.5 rounded bg-black/80 hover:bg-white/20 text-ink text-[10px] font-mono">▲</button>
              <button type="button" onClick={onMoveDown} className="px-1 py-0.5 rounded bg-black/80 hover:bg-white/20 text-ink text-[10px] font-mono">▼</button>
            </span>
          )}
        </label>
        <div className="absolute top-2 right-2 flex items-center gap-1 z-10">
          <button
            type="button"
            onClick={cycleTarget}
            className={`text-[10px] font-mono px-1.5 py-0.5 rounded flex items-center gap-0.5 border ${
              sc.target === 'runpod'
                ? 'bg-sky-500/20 border-sky-400 text-sky-300'
                : 'bg-black/70 border-white/10 text-inkmuted hover:text-white'
            }`}
            title="Toggle between this GPU and RunPod cloud for this scene"
          >
            {sc.target === 'runpod' ? <Cloud className="w-2.5 h-2.5" /> : <Cpu className="w-2.5 h-2.5" />}
            {sc.target === 'runpod' ? 'RunPod' : 'Local'}
          </button>
          <span className={`text-[10px] font-mono uppercase px-2 py-0.5 rounded ${statusColor}`}>
            {sc.status}
          </span>
        </div>
      </div>

      <div className="p-3 space-y-2 flex-1 flex flex-col justify-between text-xs">
        <div>
          <p className="text-white line-clamp-3 leading-relaxed">"{sc.narration}"</p>
          {sc.error && (
            <p className="text-red-300 text-[11px] mt-1 flex items-center gap-1 font-mono">
              <AlertCircle className="w-3 h-3 shrink-0" /> {sc.error}
            </p>
          )}
        </div>
        <div className="space-y-2 pt-2 border-t border-white/5">
          <div className="flex items-center justify-between text-[11px] font-mono text-inkmuted">
            <span className={compliant ? 'text-emerald-300' : 'text-amber-300'}>
              {dur.toFixed(1)}s ({compliant ? '≤12s ✓' : '>12s'})
            </span>
            <div className="flex items-center gap-1">
              <span>rerolls: {sc.reroll_count}</span>
              <span>·</span>
              <select
                value={sc.render_resolution || ''}
                onChange={(e) => changeResolution(e.target.value)}
                className="bg-panel border border-white/10 rounded px-1 text-[10px] text-ink font-mono focus:outline-none"
                title="Scene resolution override"
              >
                <option value="">res: default</option>
                <option value="full">full 768p</option>
                <option value="preview">preview 360p (~2× faster)</option>
                <option value="draft">draft 320p (~3×)</option>
              </select>
            </div>
          </div>
          <div className="flex items-center justify-between gap-2">
            <button
              onClick={toggleApprove}
              className={`text-xs px-2.5 py-1 rounded-lg border font-mono transition flex items-center gap-1 ${
                sc.approved
                  ? 'border-emerald-500/40 text-emerald-300 bg-emerald-500/10'
                  : 'border-white/5 text-ink hover:text-white'
              }`}
            >
              <CheckCircle2 className="w-3 h-3" />
              {sc.approved ? 'Approved' : 'Approve'}
            </button>
            <button
              onClick={reroll}
              disabled={rerolling || sc.status === 'rendering'}
              className="text-xs px-2.5 py-1 rounded-lg bg-panel border border-white/5 text-ink hover:text-white disabled:opacity-40 flex items-center gap-1 font-mono transition hover:border-accent/40"
            >
              {rerolling ? <Loader2 className="w-3 h-3 animate-spin" /> : <RefreshCw className="w-3 h-3" />}
              {rerolling ? 'Queueing…' : 'Reroll this clip'}
            </button>
          </div>
          <div className="flex items-center gap-2 flex-wrap text-[11px] font-mono">
            <button
              onClick={() => startImgRef.current?.click()}
              className="text-inkmuted hover:text-neon hover:underline flex items-center gap-1"
              title="First frame to animate from (image-to-video)"
            >
              <ImageIcon className="w-3 h-3 text-neon" /> {sc.start_image_path ? 'replace start img' : '+ start image'}
            </button>
            <input ref={startImgRef} type="file" accept="image/*" className="hidden" onChange={async (e) => {
              const f = e.target.files?.[0]; if (!f) return
              try { await api.uploadSceneStartImage(jobId, sc.id, f); toast(`Scene #${sc.id} start image set`, 'ok'); onRefresh() } catch (err: any) { toast(err.message || 'Upload failed', 'err') }
            }} />
            <button
              onClick={() => vidRef.current?.click()}
              className="text-inkmuted hover:text-white hover:underline flex items-center gap-1"
              title="Replace this scene with your own video clip"
            >
              <Film className="w-3 h-3" /> + own video
            </button>
            <input ref={vidRef} type="file" accept="video/mp4,video/*" className="hidden" onChange={async (e) => {
              const f = e.target.files?.[0]; if (!f) return
              try { await api.uploadSceneVideo(jobId, sc.id, f); toast(`Scene #${sc.id} replaced with video`, 'ok'); onRefresh() } catch (err: any) { toast(err.message || 'Upload failed', 'err') }
            }} />
            <button
              onClick={() => audRef.current?.click()}
              className="text-inkmuted hover:text-white hover:underline flex items-center gap-1"
              title="Replace narration with your own voiceover"
            >
              <Mic className="w-3 h-3" /> + own voice
            </button>
            <input ref={audRef} type="file" accept="audio/*" className="hidden" onChange={async (e) => {
              const f = e.target.files?.[0]; if (!f) return
              try { await api.uploadSceneAudio(jobId, sc.id, f); toast(`Scene #${sc.id} voiceover replaced`, 'ok'); onRefresh() } catch (err: any) { toast(err.message || 'Upload failed', 'err') }
            }} />
          </div>
          <div>
            <div className="flex items-center justify-between">
              <button
                onClick={() => setOpenPrompt(!openPrompt)}
                className="text-[11px] text-neon hover:underline flex items-center gap-1 font-mono"
              >
                Visual prompt {openPrompt ? <ChevronUp className="w-3 h-3" /> : <ChevronDown className="w-3 h-3" />}
              </button>
              {sc.start_image_path && (
                <span className="text-[10px] font-mono text-neon">start img OK</span>
              )}
            </div>
            {openPrompt && (
              <div className="mt-2 space-y-2">
                <textarea
                  rows={3}
                  value={override}
                  onChange={(e) => setOverride(e.target.value)}
                  className="w-full bg-panel border border-white/10 rounded-lg p-2 text-ink text-[11px] font-mono focus:outline-none focus:border-neon resize-y"
                />
                <div className="space-y-1.5 text-[10px]">
                  <div className="flex items-center gap-1 text-inkmuted font-mono">
                    <Sparkles className="w-3 h-3 text-neon" /> AI prompt helper — add an enhancer:
                  </div>
                  <div className="flex flex-wrap gap-1">
                    {PROMPT_ENHANCERS.map((chip) => (
                      <button
                        key={chip}
                        type="button"
                        onClick={() => applyEnhancer(chip)}
                        className="px-2 py-0.5 rounded bg-panel border border-white/5 text-ink hover:text-neon font-mono transition"
                      >
                        +{chip}
                      </button>
                    ))}
                  </div>
                  <div className="flex items-center gap-2 pt-1 font-mono">
                    <span className="text-inkmuted">Negative preset:</span>
                    <select
                      value={negative}
                      onChange={(e) => setNegative(e.target.value)}
                      className="bg-panel border border-white/10 rounded px-2 py-0.5 text-ink text-[10px] focus:outline-none font-mono"
                    >
                      {NEGATIVE_PRESETS.map((np) => (
                        <option key={np.label} value={np.value}>
                          {np.label}
                        </option>
                      ))}
                    </select>
                  </div>
                  <p className="text-[10px] text-inkmuted italic font-mono">
                    LTX 2.5 tip: one sentence — subject + motion + camera; avoid text/logos. Negatives append as --negative …
                  </p>
                </div>
                <button
                  onClick={reroll}
                  disabled={rerolling || sc.status === 'rendering'}
                  className="text-[11px] px-2.5 py-1 rounded bg-panel border border-neon/40 text-neon hover:bg-neon/10 font-mono disabled:opacity-40"
                >
                  {rerolling ? 'Queueing…' : 'Reroll with new prompt'}
                </button>
              </div>
            )}
          </div>
        </div>
      </div>
    </div>
  )
}
