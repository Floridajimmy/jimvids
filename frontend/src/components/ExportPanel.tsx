import { useState } from 'react'
import {
  Archive,
  Check,
  Copy,
  Download,
  FileText,
  Film,
  Image as ImageIcon,
  Smartphone,
  Subtitles,
} from 'lucide-react'
import { mediaUrl } from '../api'
import type { Job } from '../types'
import { useToast } from './Toast'

export default function ExportPanel({ job }: { job: Job }) {
  const [copied, setCopied] = useState(false)
  const ready = job.status === 'completed' && job.export_dir
  const { toast } = useToast()

  const youtubeCopy = `TITLE:
${job.title_text}

DESCRIPTION:
${job.description_text}

SOURCES:
${(job.script_sources || []).join('\n')}

CHAPTERS:
${(job.chapters || []).map((c) => `[${c.id}] ${c.title} — ${c.thesis}`).join('\n')}

SHORTS:
${(job.shorts || []).map((s) => `[${s.id}] ${s.title} — "${s.hook}"`).join('\n')}`

  function copyText() {
    navigator.clipboard.writeText(youtubeCopy)
    setCopied(true)
    toast('YouTube metadata copied to clipboard', 'ok')
    setTimeout(() => setCopied(false), 2000)
  }

  return (
    <div className="bg-panel rounded-2xl p-5 border border-white/5 space-y-4">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
        <div>
          <div className="flex items-center gap-2">
            <Archive className="w-5 h-5 text-accent" />
            <h3 className="font-semibold text-white">Export Package</h3>
            <span
              className={`text-xs px-2 py-0.5 rounded-full font-mono ${
                ready ? 'bg-emerald-500/15 text-emerald-300' : 'bg-white/5 text-inkmuted'
              }`}
            >
              {ready ? 'ready' : 'in progress'}
            </span>
          </div>
          <p className="text-xs text-inkmuted mt-0.5">
            Everything needed to publish: long MP4, 6 Shorts, SRTs, titles, descriptions, thumbnail, and intro card.
          </p>
        </div>
        {ready && (
          <a
            href={`/media/export/${job.id}/zip`}
            onClick={() => toast('Export zip download starting…', 'info')}
            className="px-4 py-2 rounded-lg bg-accent hover:bg-accent-hot text-white text-xs font-bold glow-red shadow flex items-center gap-1.5 self-start sm:self-auto active:scale-95 transition"
          >
            <Download className="w-4 h-4" /> Download jimvids_{job.id}.zip
          </a>
        )}
      </div>

      <div className="grid grid-cols-2 md:grid-cols-4 gap-3 text-xs font-mono">
        <div className="rounded-xl bg-panel2 p-3 border border-white/5 flex items-center gap-2.5">
          <Film className="w-5 h-5 text-accent shrink-0" />
          <div>
            <div className="text-white font-semibold">1 long video</div>
            <div className="text-inkmuted text-[11px]">{job.long_video_path ? 'long.mp4' : 'pending'}</div>
          </div>
        </div>
        <div className="rounded-xl bg-panel2 p-3 border border-white/5 flex items-center gap-2.5">
          <Smartphone className="w-5 h-5 text-neon shrink-0" />
          <div>
            <div className="text-white font-semibold">{job.shorts?.length || 6} Shorts</div>
            <div className="text-inkmuted text-[11px]">9:16 vertical MP4s</div>
          </div>
        </div>
        <div className="rounded-xl bg-panel2 p-3 border border-white/5 flex items-center gap-2.5">
          <Subtitles className="w-5 h-5 text-amber-300 shrink-0" />
          <div>
            <div className="text-white font-semibold">SRT captions</div>
            <div className="text-inkmuted text-[11px]">word-timed</div>
          </div>
        </div>
        <div className="rounded-xl bg-panel2 p-3 border border-white/5 flex items-center gap-2.5">
          <ImageIcon className="w-5 h-5 text-fuchsia-300 shrink-0" />
          <div>
            <div className="text-white font-semibold">Thumb + intro</div>
            <div className="text-inkmuted text-[11px]">1280×720 PNGs</div>
          </div>
        </div>
      </div>

      <div className="space-y-1.5">
        <div className="flex items-center justify-between text-xs font-mono text-inkmuted">
          <span className="flex items-center gap-1.5">
            <FileText className="w-3.5 h-3.5" /> youtube_copy.txt (title, description, sources, chapters, shorts list)
          </span>
          <button
            onClick={copyText}
            className="flex items-center gap-1 hover:text-white px-2 py-0.5 rounded bg-panel2 border border-white/5"
          >
            {copied ? <Check className="w-3 h-3 text-emerald-300" /> : <Copy className="w-3 h-3" />}
            {copied ? 'Copied' : 'Copy'}
          </button>
        </div>
        <pre className="bg-panel2 border border-white/5 rounded-xl p-3 text-[11px] font-mono text-ink overflow-x-auto whitespace-pre-wrap max-h-56">
          {youtubeCopy}
        </pre>
      </div>

      {ready && (
        <p className="text-[11px] font-mono text-inkmuted">
          Export folder on disk:{' '}
          <code className="text-neon">{job.export_dir}</code>
        </p>
      )}
    </div>
  )
}
