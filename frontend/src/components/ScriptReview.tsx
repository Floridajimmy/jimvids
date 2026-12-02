import { useMemo, useState } from 'react'
import {
  CheckCircle2,
  ChevronDown,
  ChevronRight,
  ExternalLink,
  Layers,
  Loader2,
  Plus,
  Save,
  Sparkles,
  Trash2,
} from 'lucide-react'
import { api } from '../api'
import type { Chapter, Job, Scene } from '../types'
import { useToast } from './Toast'

const MAX_WORDS = 28

export default function ScriptReview({ job, onRefresh }: { job: Job; onRefresh: () => void }) {
  const [scenes, setScenes] = useState<Scene[]>(job.scenes)
  const [chapters, setChapters] = useState<Chapter[]>(job.chapters || [])
  const [collapsed, setCollapsed] = useState<Record<number, boolean>>({})
  const [saving, setSaving] = useState(false)
  const [approving, setApproving] = useState(false)
  const [title, setTitle] = useState(job.title_text)
  const [desc, setDesc] = useState(job.description_text)
  const { toast } = useToast()

  useMemo(() => setScenes(job.scenes), [job.scenes])
  useMemo(() => setChapters(job.chapters || []), [job.chapters])
  useMemo(() => {
    setTitle(job.title_text)
    setDesc(job.description_text)
  }, [job.title_text, job.description_text])

  const totalWords = scenes.reduce((a, s) => a + s.narration.trim().split(/\s+/).filter(Boolean).length, 0)
  const estSeconds = Math.round(totalWords / 2.3)
  const targetSec = job.target_duration_seconds || 150

  function update(id: number, patch: Partial<Scene>) {
    setScenes((sc) => sc.map((s) => (s.id === id ? { ...s, ...patch } : s)))
  }

  function addScene(chapterId?: number) {
    const nextId = scenes.length ? Math.max(...scenes.map((s) => s.id)) + 1 : 1
    const cid = chapterId ?? (chapters[0]?.id)
    setScenes([
      ...scenes,
      { id: nextId, narration: '', visual_prompt: '', audio_duration: 0, video_duration: 0, status: 'ready', reroll_count: 0, approved: false, chapter_id: cid ?? null, target: 'local' },
    ])
    toast(`Scene #${nextId} added`, 'info')
  }

  function addChapter() {
    const nextId = chapters.length ? Math.max(...chapters.map((c) => c.id)) + 1 : 1
    const ch: Chapter = {
      id: nextId,
      title: `Chapter ${nextId}`,
      thesis: 'describe what happens here',
      visual_motif: '',
      target_scenes: 8,
      scene_start_id: scenes.length + 1,
      scene_count: 0,
    }
    setChapters([...chapters, ch])
    toast(`Chapter ${nextId} added`, 'info')
  }

  function removeScene(id: number) {
    setScenes(scenes.filter((s) => s.id !== id))
    toast(`Scene #${id} removed`, 'info')
  }

  function removeChapter(cid: number) {
    setChapters(chapters.filter((c) => c.id !== cid))
    setScenes(scenes.map((s) => (s.chapter_id === cid ? { ...s, chapter_id: null } : s)))
    toast(`Chapter ${cid} removed`, 'info')
  }

  function recomputeChapters(): Chapter[] {
    return chapters.map((c) => ({
      ...c,
      scene_count: scenes.filter((s) => s.chapter_id === c.id).length,
    }))
  }

  async function save() {
    setSaving(true)
    toast('Saving script edits…', 'info')
    try {
      await api.updateScript(job.id, {
        scenes,
        script_text: scenes.map((s) => `[${s.id}] ${s.narration}\nVISUAL: ${s.visual_prompt}`).join('\n\n'),
        chapters: recomputeChapters(),
      })
      toast('Script saved', 'ok')
      onRefresh()
    } catch (e: any) {
      toast(e.message || 'Save failed', 'err')
    } finally {
      setSaving(false)
    }
  }

  async function approve() {
    setApproving(true)
    toast('Approving script — rendering starts next…', 'info')
    try {
      await api.updateScript(job.id, {
        scenes,
        script_text: scenes.map((s) => `[${s.id}] ${s.narration}\nVISUAL: ${s.visual_prompt}`).join('\n\n'),
        chapters: recomputeChapters(),
      })
      await api.approveScript(job.id)
      toast('Script approved! Voice + video rendering…', 'ok')
      onRefresh()
    } catch (e: any) {
      toast(e.message || 'Approval failed', 'err')
    } finally {
      setApproving(false)
    }
  }

  const renderSceneCard = (s: Scene) => {
    const words = s.narration.trim().split(/\s+/).filter(Boolean).length
    const over = words > MAX_WORDS
    return (
      <div
        key={s.id}
        className={`rounded-2xl border p-4 space-y-3 bg-panel2 ${over ? 'border-amber-400/40' : 'border-white/5'}`}
      >
        <div className="flex items-center justify-between text-xs font-mono">
          <span className="text-white font-bold">Scene #{s.id}</span>
          <div className="flex items-center gap-2">
            <span className={over ? 'text-amber-300' : 'text-inkmuted'}>
              {words} words (~{Math.round(words / 2.3)}s)
            </span>
            <button
              type="button"
              onClick={() => removeScene(s.id)}
              className="text-inkmuted hover:text-red-300 transition"
              title="Delete scene"
            >
              <Trash2 className="w-3.5 h-3.5" />
            </button>
          </div>
        </div>
        <div className="grid grid-cols-1 md:grid-cols-2 gap-3 text-xs">
          <div>
            <label className="text-inkmuted block mb-1">Spoken narration (~8-11s)</label>
            <textarea
              rows={3}
              value={s.narration}
              onChange={(e) => update(s.id, { narration: e.target.value })}
              className="w-full bg-panel border border-white/10 rounded-xl p-2.5 text-white text-xs font-normal focus:outline-none focus:border-accent resize-y"
            />
          </div>
          <div>
            <label className="text-inkmuted block mb-1">LTX 2.5 visual prompt</label>
            <textarea
              rows={3}
              value={s.visual_prompt}
              onChange={(e) => update(s.id, { visual_prompt: e.target.value })}
              className="w-full bg-panel border border-white/10 rounded-xl p-2.5 text-ink text-xs font-normal focus:outline-none focus:border-neon resize-y font-mono text-[11px]"
            />
          </div>
        </div>
        {s.source_notes && (
          <p className="text-[11px] text-inkmuted font-mono italic">Fact note: {s.source_notes}</p>
        )}
      </div>
    )
  }

  const orphans = scenes.filter((s) => !s.chapter_id || !chapters.some((c) => c.id === s.chapter_id))
  const isChaptered = chapters.length > 0

  return (
    <div className="bg-panel rounded-2xl p-5 border border-white/5 space-y-5">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
        <div>
          <div className="flex items-center gap-2">
            <h3 className="font-semibold text-white">Script Review</h3>
            {job.script_approved ? (
              <span className="text-xs px-2 py-0.5 rounded-full bg-emerald-500/15 text-emerald-300 font-mono flex items-center gap-1">
                <CheckCircle2 className="w-3 h-3" /> approved
              </span>
            ) : (
              <span className="text-xs px-2 py-0.5 rounded-full bg-amber-400/15 text-amber-300 font-mono">
                awaiting approval
              </span>
            )}
            {isChaptered && (
              <span className="text-xs px-2 py-0.5 rounded-full bg-fuchsia-500/20 text-fuchsia-200 font-mono flex items-center gap-1">
                <Layers className="w-3 h-3" /> {chapters.length} chapters
              </span>
            )}
          </div>
          <p className="text-xs text-inkmuted mt-0.5">
            Qwen generated this script. Edit any narration or visual prompt, then approve to start voice & video rendering.
          </p>
        </div>
        <div className="flex items-center gap-2 font-mono text-xs text-inkmuted">
          <span>{scenes.length} scenes</span>
          <span>•</span>
          <span>{totalWords} words</span>
          <span>•</span>
          <span>~{estSeconds}s speech</span>
          <span>(target ~{targetSec}s)</span>
        </div>
      </div>

      {/* Title & description */}
      <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
        <div>
          <label className="text-xs text-inkmuted">YouTube title</label>
          <input
            value={title}
            onChange={(e) => setTitle(e.target.value)}
            className="w-full mt-1 bg-panel2 border border-white/10 rounded-lg px-3 py-2 text-sm text-white focus:outline-none focus:border-accent"
          />
        </div>
        <div>
          <label className="text-xs text-inkmuted">Description</label>
          <input
            value={desc}
            onChange={(e) => setDesc(e.target.value)}
            className="w-full mt-1 bg-panel2 border border-white/10 rounded-lg px-3 py-2 text-sm text-white focus:outline-none focus:border-accent"
          />
        </div>
      </div>

      {/* Opening hook highlight */}
      {scenes[0] && (
        <div className="rounded-xl border border-neon/30 bg-neon/5 p-3 flex items-start gap-3">
          <Sparkles className="w-5 h-5 text-neon shrink-0 mt-0.5" />
          <div className="text-xs space-y-0.5">
            <div className="font-semibold text-neon flex items-center gap-2">
              Opening Hook (first 5 seconds)
              <span className="font-mono text-[10px] text-inkmuted">scene #1</span>
            </div>
            <p className="text-ink">"{scenes[0].narration}"</p>
          </div>
        </div>
      )}

      {/* Factual sources */}
      {job.script_sources?.length > 0 && (
        <div>
          <span className="text-xs text-inkmuted font-mono uppercase tracking-wider">Factual sources included by Qwen</span>
          <div className="flex flex-wrap gap-2 mt-2">
            {job.script_sources.map((src, i) => (
              <a
                key={i}
                href={src}
                target="_blank"
                rel="noreferrer"
                className="text-xs px-2.5 py-1 rounded-lg bg-panel2 border border-white/5 text-neon hover:underline flex items-center gap-1 truncate max-w-xs"
              >
                <ExternalLink className="w-3 h-3 shrink-0" />
                <span className="truncate">{src}</span>
              </a>
            ))}
          </div>
        </div>
      )}

      {/* Chapter timeline bar */}
      {isChaptered && (
        <div className="space-y-2">
          <div className="flex items-center justify-between text-xs font-mono text-inkmuted">
            <span className="uppercase tracking-wider">Chapter roadmap</span>
            <button
              type="button"
              onClick={addChapter}
              className="text-xs text-fuchsia-300 hover:text-fuchsia-200 flex items-center gap-1"
            >
              <Plus className="w-3 h-3" /> Add chapter
            </button>
          </div>
          <div className="flex gap-1 h-3 rounded-full overflow-hidden bg-white/5">
            {chapters.map((c, i) => {
              const chScenes = scenes.filter((s) => s.chapter_id === c.id)
              const w = scenes.length ? Math.max(3, (chScenes.length / scenes.length) * 100) : 100 / chapters.length
              const hue = (i * 57) % 360
              return (
                <div
                  key={c.id}
                  style={{ width: `${w}%`, backgroundColor: `hsl(${hue} 70% 55%)` }}
                  title={`${c.title} • ${chScenes.length} scenes`}
                  className="h-full transition-all"
                />
              )
            })}
          </div>
        </div>
      )}

      {/* Chaptered scene view */}
      {isChaptered ? (
        <div className="space-y-4">
          {chapters.map((ch, i) => {
            const chScenes = scenes.filter((s) => s.chapter_id === ch.id)
            const chWords = chScenes.reduce((a, s) => a + s.narration.trim().split(/\s+/).filter(Boolean).length, 0)
            const chEst = Math.round(chWords / 2.3)
            const isCol = !!collapsed[ch.id]
            const hue = (i * 57) % 360
            return (
              <div key={ch.id} className="rounded-2xl border border-white/10 bg-panel2/60 overflow-hidden">
                <div
                  className="px-4 py-3 flex items-center justify-between gap-3 cursor-pointer select-none bg-panel2"
                  onClick={() => setCollapsed((c) => ({ ...c, [ch.id]: !c[ch.id] }))}
                >
                  <div className="flex items-center gap-2 min-w-0">
                    {isCol ? <ChevronRight className="w-4 h-4 text-inkmuted" /> : <ChevronDown className="w-4 h-4 text-inkmuted" />}
                    <span className="w-2.5 h-2.5 rounded-full" style={{ backgroundColor: `hsl(${hue} 70% 55%)` }} />
                    <span className="font-bold text-sm text-white truncate">{ch.title}</span>
                    <span className="text-xs font-mono text-inkmuted hidden md:inline truncate">— {ch.thesis}</span>
                  </div>
                  <div className="flex items-center gap-3 text-xs font-mono text-inkmuted shrink-0" onClick={(e) => e.stopPropagation()}>
                    <span>{chScenes.length} scenes</span>
                    <span>~{chEst}s</span>
                    <button
                      type="button"
                      onClick={() => addScene(ch.id)}
                      className="px-2 py-0.5 rounded-lg bg-panel border border-white/5 text-ink hover:text-white flex items-center gap-1"
                    >
                      <Plus className="w-3 h-3" /> scene
                    </button>
                    {chapters.length > 1 && (
                      <button
                        type="button"
                        onClick={() => removeChapter(ch.id)}
                        className="text-inkmuted hover:text-red-300"
                        title="Delete chapter"
                      >
                        <Trash2 className="w-3.5 h-3.5" />
                      </button>
                    )}
                  </div>
                </div>
                {!isCol && (
                  <div className="p-3 space-y-3 border-t border-white/5">
                    {chScenes.map(renderSceneCard)}
                  </div>
                )}
              </div>
            )
          })}
          {orphans.length > 0 && (
            <div className="rounded-2xl border border-white/10 p-3 space-y-3 bg-panel2/40">
              <div className="text-xs font-mono text-inkmuted uppercase">Other scenes</div>
              {orphans.map(renderSceneCard)}
            </div>
          )}
        </div>
      ) : (
        <div className="space-y-3">{scenes.map(renderSceneCard)}</div>
      )}

      {/* Actions */}
      <div className="flex flex-wrap items-center justify-between gap-3 pt-2 border-t border-white/5">
        <div className="flex gap-2">
          <button
            type="button"
            onClick={() => addScene()}
            className="px-3.5 py-2 rounded-xl bg-panel2 border border-white/5 text-xs text-ink hover:text-white hover:border-white/15 transition flex items-center gap-1.5"
          >
            <Plus className="w-3.5 h-3.5" /> Add scene
          </button>
          {!isChaptered && (
            <button
              type="button"
              onClick={() => {
                const n = Math.ceil(scenes.length / 3) || 8
                setChapters([
                  { id: 1, title: 'The Hook', thesis: 'introduce the tension', visual_motif: '', target_scenes: n, scene_start_id: 1, scene_count: 0 },
                  { id: 2, title: 'The Evidence', thesis: 'walk through the science', visual_motif: '', target_scenes: n, scene_start_id: n + 1, scene_count: 0 },
                  { id: 3, title: 'The Application', thesis: 'what the viewer should do', visual_motif: '', target_scenes: n, scene_start_id: 2 * n + 1, scene_count: 0 },
                ])
                setScenes(scenes.map((s, i) => ({ ...s, chapter_id: Math.min(3, Math.floor((3 * i) / Math.max(1, scenes.length)) + 1) })))
                toast('Converted to chapter mode', 'ok')
              }}
              className="px-3.5 py-2 rounded-xl bg-fuchsia-500/15 border border-fuchsia-500/30 text-xs text-fuchsia-200 hover:bg-fuchsia-500/25 transition flex items-center gap-1.5"
            >
              <Layers className="w-3.5 h-3.5" /> Group into 3 chapters
            </button>
          )}
        </div>
        <div className="flex gap-2">
          <button
            type="button"
            disabled={saving}
            onClick={save}
            className="px-4 py-2 rounded-xl bg-panel2 border border-white/10 text-xs text-white hover:border-white/25 transition flex items-center gap-1.5 disabled:opacity-40"
          >
            {saving ? <Loader2 className="w-3.5 h-3.5 animate-spin" /> : <Save className="w-3.5 h-3.5" />}
            {saving ? 'Saving…' : 'Save edits'}
          </button>
          <button
            type="button"
            disabled={approving || saving}
            onClick={approve}
            className="px-5 py-2 rounded-xl text-xs font-bold text-white bg-gradient-to-r from-accent to-fuchsia-600 hover:brightness-110 transition shadow-lg glow-red disabled:opacity-40 flex items-center gap-1.5"
          >
            {approving ? <Loader2 className="w-3.5 h-3.5 animate-spin" /> : null}
            {approving ? 'Approving…' : 'Approve script & render'}
          </button>
        </div>
      </div>
    </div>
  )
}
