import { useEffect, useRef, useState } from 'react'
import {
  AlertCircle,
  ArrowLeft,
  ChevronRight,
  Copy,
  CopyPlus,
  FileText,
  Layers,
  Loader2,
  Mic,
  Pause,
  Play,
  RefreshCw,
  Send,
  Sparkles,
  Trash2,
  Upload,
  X,
} from 'lucide-react'
import { api, mediaUrl } from '../api'
import ExportPanel from '../components/ExportPanel'
import LogsViewer from '../components/LogsViewer'
import SceneGrid from '../components/SceneGrid'
import ScriptReview from '../components/ScriptReview'
import ShortsGrid from '../components/ShortsGrid'
import StageProgress from '../components/StageProgress'
import TitleCardEditor from '../components/TitleCardEditor'
import VideoPlayer from '../components/VideoPlayer'
import type { Job } from '../types'
import { useToast } from '../components/Toast'

interface Props {
  jobId: string
  onBack: () => void
}

export default function JobPage({ jobId, onBack }: Props) {
  const [job, setJob] = useState<Job | null>(null)
  const [showScript, setShowScript] = useState(false)
  const [acting, setActing] = useState<string | null>(null)
  const [rewriting, setRewriting] = useState(false)
  const [voUploading, setVoUploading] = useState(false)
  const [ytOpen, setYtOpen] = useState(false)
  const [cloning, setCloning] = useState(false)
  const [proceedingFull, setProceedingFull] = useState(false)

  async function proceedToFull() {
    if (!job) return
    setProceedingFull(true)
    toast('Preparing full concert render…', 'info')
    try {
      const res = await api.proceedToFullConcert(job.id)
      toast('Full concert render started', 'ok')
      location.hash = `#/job/${res.id}`
      location.reload()
    } catch (e: any) { toast(e.message || 'Proceed failed', 'err') }
    finally { setProceedingFull(false) }
  }

  async function rerunFull() {
    setCloning(true)
    toast('Cloning job for full-resolution re-render…', 'info')
    try {
      const res = await api.cloneJob(job.id, { render_resolution: 'full' })
      toast('Full-resolution job queued — starting now', 'ok')
      location.hash = `#/job/${res.id}`
      location.reload()
    } catch (e: any) { toast(e.message || 'Clone failed', 'err') }
    finally { setCloning(false) }
  }

  async function duplicate() {
    setCloning(true)
    toast('Duplicating video…', 'info')
    try {
      const res = await api.cloneJob(job.id)
      toast('Duplicated — opening new job', 'ok')
      location.hash = `#/job/${res.id}`
      location.reload()
    } catch (e: any) { toast(e.message || 'Duplicate failed', 'err') }
    finally { setCloning(false) }
  }
  const [chaptersText, setChaptersText] = useState('')
  const [copied, setCopied] = useState(false)
  const voRef = useRef<HTMLInputElement>(null)
  const { toast } = useToast()
  useEffect(() => {
    if (job?.chapters_text_path) {
      fetch(mediaUrl(job.chapters_text_path)).then((r) => r.text()).then(setChaptersText).catch(() => {})
    }
  }, [job?.chapters_text_path])

  function refresh() {
    api.getJob(jobId).then(setJob).catch(() => {})
  }

  useEffect(() => {
    refresh()
    let ws: WebSocket | null = null
    try {
      const proto = location.protocol === 'https:' ? 'wss' : 'ws'
      ws = new WebSocket(`${proto}://${location.host}/ws/jobs/${jobId}`)
      ws.onmessage = (e) => {
        try {
          setJob(JSON.parse(e.data))
        } catch {}
      }
    } catch {}
    const t = setInterval(refresh, 3500)
    return () => {
      ws?.close()
      clearInterval(t)
    }
  }, [jobId])

  if (!job) {
    return (
      <div className="max-w-7xl mx-auto px-4 py-16 text-center text-xs font-mono text-inkmuted flex items-center justify-center gap-2">
        <RefreshCw className="w-4 h-4 animate-spin text-neon" /> Loading job {jobId}…
      </div>
    )
  }

  async function start() {
    setActing('start')
    toast('Resuming pipeline…', 'info')
    try {
      await api.startJob(job.id)
      toast('Pipeline running', 'ok')
      refresh()
    } catch (e: any) {
      toast(e.message || 'Resume failed', 'err')
    } finally {
      setActing(null)
    }
  }

  async function pause() {
    setActing('pause')
    toast('Pausing pipeline…', 'info')
    try {
      await api.pauseJob(job.id)
      toast('Pipeline paused — resume anytime', 'info')
      refresh()
    } catch (e: any) {
      toast(e.message || 'Pause failed', 'err')
    } finally {
      setActing(null)
    }
  }

  async function del() {
    if (!confirm('Delete this job?')) return
    setActing('delete')
    toast('Deleting job…', 'info')
    try {
      await api.deleteJob(job.id)
      toast('Job deleted', 'ok')
      onBack()
    } catch (e: any) {
      toast(e.message || 'Delete failed', 'err')
    } finally {
      setActing(null)
    }
  }

  const needsApproval = job.current_stage === 'script' && job.status === 'paused' && !job.script_approved
  const needsSceneApproval =
    job.current_stage === 'review' &&
    job.status === 'paused' &&
    !job.scenes_approved &&
    !job.auto_approve_scenes
  const approvedCount = (job.scenes || []).filter((sc) => sc.approved).length
  const totalCount = (job.scenes || []).length

  async function assemble() {
    setActing('assemble')
    toast('Starting final assembly…', 'info')
    try {
      await api.approveScenesAndContinue(job.id)
      toast('Assembly started — title, captions, stitch, shorts, export', 'ok')
      refresh()
    } catch (e: any) {
      toast(e.message || 'Assembly failed', 'err')
    } finally {
      setActing(null)
    }
  }

  async function toggleAutoApproveScenes(nextVal: boolean) {
    try {
      await api.patchJob(job.id, { auto_approve_scenes: nextVal })
      toast(nextVal ? 'Auto-approve scenes enabled' : 'Scene-by-scene approval required', 'ok')
      refresh()
    } catch (e: any) {
      toast(e.message || 'Update failed', 'err')
    }
  }

  const isChaptered = (job.chapters || []).length > 0
  const isShortsOnly = job.target_duration_seconds <= 60
  const durationLabel = job.target_duration_seconds < 60
    ? `${job.target_duration_seconds}s`
    : `${Math.round(job.target_duration_seconds / 60)} min`

  return (
    <div className="max-w-7xl mx-auto px-4 py-6 space-y-6">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
        <div className="flex items-start gap-3">
          <button
            onClick={onBack}
            className="p-2 rounded-xl bg-panel border border-white/5 text-inkmuted hover:text-white shrink-0"
            title="Back to all videos"
          >
            <ArrowLeft className="w-4 h-4" />
          </button>
          <div>
            <div className="flex flex-wrap items-center gap-2">
              <h1 className="text-xl sm:text-2xl font-bold text-white tracking-tight">{job.topic}</h1>
              <span className="text-xs px-2 py-0.5 rounded-full bg-panel border border-white/5 font-mono text-neon">
                {job.style_preset}
              </span>
              <span className="text-xs px-2 py-0.5 rounded-full bg-panel border border-white/5 font-mono text-inkmuted">
                ~{durationLabel}
              </span>
              {isChaptered && (
                <span className="text-xs px-2 py-0.5 rounded-full bg-fuchsia-500/20 border border-fuchsia-400/40 font-mono text-fuchsia-200 flex items-center gap-1">
                  <Layers className="w-3 h-3" /> {job.chapters!.length} chapters
                </span>
              )}
            </div>
            <p className="text-xs text-inkmuted mt-0.5 font-mono">job id: {job.id}</p>
          </div>
        </div>

        <div className="flex items-center gap-2">
          {job.status === 'running' ? (
            <button
              onClick={pause}
              disabled={acting === 'pause'}
              className="px-3.5 py-1.5 rounded-lg bg-panel border border-white/10 hover:bg-white/10 text-xs text-white font-medium flex items-center gap-1.5 disabled:opacity-40"
            >
              {acting === 'pause' ? <Loader2 className="w-3.5 h-3.5 animate-spin" /> : <Pause className="w-3.5 h-3.5" />} Pause
            </button>
          ) : job.status === 'paused' || job.status === 'failed' ? (
            <button
              onClick={start}
              disabled={acting === 'start'}
              className="px-3.5 py-1.5 rounded-lg bg-accent text-white text-xs font-bold glow-red flex items-center gap-1.5 disabled:opacity-40"
            >
              {acting === 'start' ? <Loader2 className="w-3.5 h-3.5 animate-spin" /> : <Play className="w-3.5 h-3.5" />} {job.status === 'failed' ? 'Retry' : 'Resume'}
            </button>
          ) : null}
          <button
            onClick={rerunFull}
            disabled={cloning}
            className="px-3.5 py-1.5 rounded-lg bg-neon text-bg font-bold text-xs flex items-center gap-1.5 hover:brightness-110 disabled:opacity-40"
            title="Create a new job with the exact same script/prompts but full render resolution"
          >
            {cloning ? <Loader2 className="w-3.5 h-3.5 animate-spin" /> : <Play className="w-3.5 h-3.5" />} Rerun at full res
          </button>
          <button
            onClick={duplicate}
            disabled={cloning}
            className="px-3.5 py-1.5 rounded-lg bg-panel border border-white/10 hover:bg-white/10 text-xs text-white font-medium flex items-center gap-1.5 disabled:opacity-40"
            title="Make a new editable copy of this entire video setup"
          >
            <CopyPlus className="w-3.5 h-3.5" /> Duplicate
          </button>
          <button
            onClick={() => { refresh(); toast('Job refreshed', 'info') }}
            className="p-1.5 rounded-lg bg-panel border border-white/5 text-inkmuted hover:text-white"
            title="Refresh"
          >
            <RefreshCw className="w-4 h-4" />
          </button>
          <button onClick={del} disabled={acting === 'delete'} className="p-1.5 rounded-lg bg-panel border border-white/5 text-inkmuted hover:text-red-300 disabled:opacity-40" title="Delete job">
            {acting === 'delete' ? <Loader2 className="w-4 h-4 animate-spin" /> : <Trash2 className="w-4 h-4" />}
          </button>
        </div>
      </div>

      {/* Mid-job scene-approval mode toggle */}
      <div className="flex flex-wrap items-center justify-between gap-3 text-xs bg-panel2/60 border border-white/5 rounded-2xl px-4 py-2.5">
        <label className="flex items-center gap-2 text-ink cursor-pointer">
          <input
            type="checkbox"
            checked={job.auto_approve_scenes ?? false}
            onChange={(e) => toggleAutoApproveScenes(e.target.checked)}
            className="w-4 h-4 rounded accent-accent cursor-pointer"
          />
          <span className="text-white font-medium">Auto-approve scenes for assembly</span>
          <span className="text-inkmuted font-mono text-[11px] hidden sm:inline">
            (off = pipeline pauses after clips render so you approve scenes before stitching)
          </span>
        </label>
        <span className="font-mono text-inkmuted text-[11px]">
          {approvedCount}/{totalCount} scenes approved
        </span>
        {job.long_video_path && (
          <button
            onClick={() => setYtOpen(true)}
            className="px-3 py-1.5 rounded-lg bg-panel2 border border-white/5 text-xs text-ink hover:text-white font-mono flex items-center gap-1.5"
          >
            <Send className="w-3 h-3 text-red-400" /> Publish to YouTube
          </button>
        )}
      </div>

      {/* Review gate banner */}
      {needsApproval && (
        <div className="rounded-2xl p-4 bg-amber-400/10 border border-amber-400/30 text-amber-200 text-xs flex flex-col sm:flex-row sm:items-center justify-between gap-3">
          <div className="flex items-center gap-2">
            <AlertCircle className="w-4 h-4 text-amber-300 shrink-0" />
            <span>
              <strong>Script review gate:</strong> Qwen finished the script. Review & approve below before voice + video rendering begin.
            </span>
          </div>
          <button
            onClick={() => setShowScript(true)}
            className="px-3.5 py-1.5 rounded-xl bg-amber-400 text-black font-bold text-xs shrink-0 hover:bg-amber-300"
          >
            Review script →
          </button>
        </div>
      )}

      {/* Scene-review gate banner (Option A) */}
      {needsSceneApproval && (
        <div className="rounded-2xl p-4 bg-fuchsia-500/10 border border-fuchsia-400/40 text-fuchsia-100 text-xs flex flex-col sm:flex-row sm:items-center justify-between gap-3">
          <div className="flex items-center gap-2">
            <AlertCircle className="w-4 h-4 text-fuchsia-300 shrink-0" />
            <span>
              <strong>Scene-review gate:</strong> all clips are rendered. Review the scene grid below, tick <strong>Approve</strong> on the scenes you want (or use batch approve), then assemble.
            </span>
          </div>
          <button
            onClick={assemble}
            disabled={acting === 'assemble'}
            className="px-4 py-2 rounded-xl bg-accent hover:bg-accent-hot text-white font-bold text-xs shrink-0 glow-red disabled:opacity-40 flex items-center gap-1.5"
          >
            {acting === 'assemble' ? <Loader2 className="w-3.5 h-3.5 animate-spin" /> : null}
            Assemble approved scenes ({approvedCount}/{totalCount}) →
          </button>
        </div>
      )}

      {/* Concert sample banner */}
      {job.is_sample && (
        <div className="rounded-2xl p-4 bg-gradient-to-r from-neon/15 via-fuchsia-500/15 to-accent/15 border border-neon/40 flex flex-col sm:flex-row sm:items-center justify-between gap-3 shadow-xl">
          <div className="space-y-1">
            <div className="flex items-center gap-2">
              <span className="text-xs font-mono px-2 py-0.5 rounded-full bg-neon/20 text-neon font-bold uppercase tracking-wider">
                Concert Sample · 30 s
              </span>
              <span className="text-xs text-inkmuted font-mono">first {job.sample_seconds || 30} seconds only</span>
            </div>
            <p className="text-xs text-ink font-medium">
              Test run to preview the visuals. Like what you see? Render the full song below — or go back to adjust genre, venue, or performer.
            </p>
          </div>
          <div className="flex items-center gap-2 shrink-0">
            <a
              href="#/"
              className="px-3 py-1.5 rounded-xl border border-white/10 hover:border-white/30 text-ink hover:text-white text-xs font-mono transition"
            >
              Back to setup
            </a>
            <button
              type="button"
              onClick={proceedToFull}
              disabled={proceedingFull}
              className="px-4 py-1.5 rounded-xl bg-gradient-to-r from-neon via-fuchsia-500 to-accent text-white font-bold text-xs flex items-center gap-1.5 hover:brightness-110 disabled:opacity-40 shadow-lg"
            >
              {proceedingFull ? <Loader2 className="w-3.5 h-3.5 animate-spin" /> : <Play className="w-3.5 h-3.5" />}
              Proceed to full render
            </button>
          </div>
        </div>
      )}

      {/* Pipeline progress */}
      <StageProgress job={job} />

      {/* Script doctor toolbar */}
      <div className="bg-panel rounded-2xl p-4 border border-white/5 space-y-2">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="flex items-center gap-2">
            <Sparkles className="w-4 h-4 text-neon" />
            <span className="text-sm font-semibold text-white">Script Doctor</span>
            <span className="text-[11px] font-mono text-inkmuted">one-click AI rewrites</span>
          </div>
          <div className="flex items-center gap-1.5 flex-wrap">
            {([['punchier', 'Punchier'], ['dramatic', 'Dramatic'], ['simplify', '5th-grade'], ['hook', 'Stronger hook']] as const).map(([k, label]) => (
              <button
                key={k}
                type="button"
                disabled={rewriting}
                onClick={async () => {
                  setRewriting(true)
                  try { await api.rewriteScript(job.id, k); toast('Rewritten (' + label + ')', 'ok'); setShowScript(true); refresh() }
                  catch (e: any) { toast(e.message || 'Rewrite failed', 'err') }
                  finally { setRewriting(false) }
                }}
                className="px-2.5 py-1 rounded-lg bg-panel2 border border-white/5 hover:border-neon/40 text-[11px] font-mono text-ink hover:text-neon disabled:opacity-40"
              >
                {label}
              </button>
            ))}
          </div>
        </div>
        <div className="flex flex-wrap items-center justify-between gap-2 text-xs pt-1 border-t border-white/5 font-mono">
          <span className="text-inkmuted">or supply your own full-video voiceover (replaces narration at stitch):</span>
          <button
            type="button"
            onClick={() => voRef.current?.click()}
            className="text-fuchsia-300 hover:underline flex items-center gap-1"
          >
            <Mic className="w-3 h-3" /> {job.voiceover_upload_path ? 'replace voiceover track' : '+ upload voiceover (MP3)'}
          </button>
          <input ref={voRef} type="file" accept="audio/*" className="hidden" onChange={async (e) => {
            const f = e.target.files?.[0]; if (!f) return
            setVoUploading(true)
            try { await api.uploadVoiceover(job.id, f); toast('Voiceover attached — click "Re-stitch final"', 'ok'); refresh() }
            catch (err: any) { toast(err.message || 'Upload failed', 'err') }
            finally { setVoUploading(false) }
          }} />
        </div>
      </div>

      {/* Script review (always accessible; prominent during review gate) */}
      {(showScript || needsApproval || job.current_stage === 'script') && (
        <ScriptReview job={job} onRefresh={refresh} />
      )}
      {!needsApproval && job.current_stage !== 'script' && (
        <button
          onClick={() => setShowScript(!showScript)}
          className="text-xs font-mono text-neon hover:underline flex items-center gap-1"
        >
          <ChevronRight className={`w-3.5 h-3.5 transition ${showScript ? 'rotate-90' : ''}`} />
          {showScript ? 'Hide' : 'View / edit'} script {isChaptered ? `(${job.chapters!.length} chapters)` : ''}
        </button>
      )}

      {/* Long-form video player */}
      <VideoPlayer job={job} onRefresh={refresh} />

      {/* Chapters (auto-generated timestamps for YouTube description) */}
      {chaptersText && (
        <div className="bg-panel rounded-2xl p-4 border border-white/5 space-y-2">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-2">
              <FileText className="w-4 h-4 text-neon" />
              <h4 className="text-sm font-semibold text-white">Chapters (auto-generated)</h4>
            </div>
            <button
              onClick={() => { navigator.clipboard.writeText(chaptersText); setCopied(true); setTimeout(() => setCopied(false), 2000) }}
              className="text-xs font-mono text-neon hover:underline flex items-center gap-1"
            >
              <Copy className="w-3 h-3" /> {copied ? 'Copied!' : 'Copy for YouTube description'}
            </button>
          </div>
          <pre className="text-[11px] font-mono text-inkmuted whitespace-pre-wrap max-h-36 overflow-y-auto bg-black/40 rounded p-2">{chaptersText}</pre>
        </div>
      )}

      {/* Scene clips grid */}
      <SceneGrid job={job} onRefresh={refresh} />

      {/* 6 vertical shorts (long-form jobs) */}
      {!isShortsOnly && <ShortsGrid job={job} />}

      {/* Title card, thumbnail, character anchor */}
      <TitleCardEditor job={job} onRefresh={refresh} />

      {/* Export package */}
      <ExportPanel job={job} />

      {/* Logs */}
      <LogsViewer jobId={job.id} />

      {/* YouTube publish scaffold modal */}
      {ytOpen && (
        <div className="fixed inset-0 z-50 bg-black/70 flex items-center justify-center p-4" onClick={() => setYtOpen(false)}>
          <div className="bg-panel2 rounded-2xl border border-white/10 max-w-lg w-full p-5 space-y-3" onClick={(e) => e.stopPropagation()}>
            <div className="flex items-center justify-between">
              <div className="flex items-center gap-2">
                <Send className="w-4 h-4 text-red-400" />
                <h3 className="font-semibold text-white">Publish to YouTube</h3>
              </div>
              <button onClick={() => setYtOpen(false)} className="text-inkmuted hover:text-white"><X className="w-4 h-4" /></button>
            </div>
            <p className="text-xs text-inkmuted font-mono">Prefilled metadata ready to copy, or download everything as a publish package.</p>
            <div className="space-y-1 text-xs font-mono">
              <span className="text-inkmuted">Title:</span>
              <p className="text-white bg-black/40 p-2 rounded">{job.title_text || job.topic}</p>
            </div>
            <div className="space-y-1 text-xs font-mono">
              <span className="text-inkmuted">Description (chapters auto-included):</span>
              <textarea rows={5} readOnly value={job.description_text} className="w-full bg-black/40 p-2 rounded text-ink text-[11px] focus:outline-none" />
            </div>
            <div className="flex items-center justify-between pt-2 border-t border-white/5 text-xs font-mono">
              <button
                onClick={() => { navigator.clipboard.writeText(job.title_text + '\n\n' + job.description_text + (chaptersText ? '\n\nChapters:\n' + chaptersText : '')); toast('Copied title + description + chapters', 'ok') }}
                className="text-neon hover:underline flex items-center gap-1"
              >
                <Copy className="w-3 h-3" /> Copy metadata
              </button>
              <button
                onClick={async () => {
                  try {
                    await api.publishYouTube({ job_id: job.id })
                    toast('Publish package scaffolded — see guide below', 'ok')
                  } catch (e: any) { toast(e.message, 'err') }
                }}
                className="px-3 py-1.5 rounded-lg bg-red-500 hover:bg-red-400 text-white font-bold text-xs"
              >
                Scaffold publish package
              </button>
            </div>
            <p className="text-[10px] text-inkmuted font-mono italic">One-click direct publish: connect your Google API credentials in Settings → Publishing once.</p>
          </div>
        </div>
      )}
    </div>
  )
}
