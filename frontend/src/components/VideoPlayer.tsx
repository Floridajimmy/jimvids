import { useState } from 'react'
import { Download, Film, RefreshCw, Subtitles, Trash2 } from 'lucide-react'
import { api, mediaUrl } from '../api'
import type { Job } from '../types'

export default function VideoPlayer({ job, onRefresh }: { job: Job; onRefresh: () => void }) {
  const [rebuilding, setRebuilding] = useState(false)
  const [deleting, setDeleting] = useState(false)
  const hasVideo = !!job.long_video_path

  async function rebuild() {
    setRebuilding(true)
    try {
      await api.rebuildFinal(job.id)
      onRefresh()
    } catch (e: any) {
      alert(`Rebuild failed: ${e.message}`)
    } finally {
      setRebuilding(false)
    }
  }

  return (
    <div className="bg-panel rounded-2xl p-5 border border-white/5 space-y-4">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
        <div>
          <div className="flex items-center gap-2">
            <Film className="w-5 h-5 text-accent" />
            <h3 className="font-semibold text-white">Long-Form Video</h3>
            <span className="text-xs font-mono px-2 py-0.5 rounded bg-white/5 text-inkmuted">16:9 • H.264</span>
          </div>
          <p className="text-xs text-inkmuted mt-0.5">
            Intro card + all approved scenes stitched with clean cuts, ducked background music, and burned captions.
          </p>
        </div>
        <div className="flex items-center gap-2">
          {hasVideo && (
            <a
              href={mediaUrl(job.long_video_path)}
              download={`${job.title_text || 'jimvids_long'}.mp4`}
              className="px-3.5 py-1.5 rounded-lg bg-accent hover:bg-accent-hot text-white text-xs font-bold glow-red flex items-center gap-1.5 shadow"
            >
              <Download className="w-3.5 h-3.5" /> Download MP4
            </a>
          )}
          {job.long_srt_path && (
            <a
              href={mediaUrl(job.long_srt_path)}
              download="captions.srt"
              className="px-3 py-1.5 rounded-lg bg-panel2 border border-white/5 text-xs text-ink hover:text-white flex items-center gap-1.5"
            >
              <Subtitles className="w-3.5 h-3.5" /> SRT
            </a>
          )}
          <button
            onClick={rebuild}
            disabled={rebuilding}
            className="px-3 py-1.5 rounded-lg bg-panel2 border border-white/5 text-xs text-inkmuted hover:text-white flex items-center gap-1.5"
          >
            <RefreshCw className={`w-3.5 h-3.5 ${rebuilding ? 'animate-spin' : ''}`} />
            {rebuilding ? 'Rebuilding…' : 'Re-stitch final'}
          </button>
          {hasVideo && (
            <button
              onClick={async () => {
                if (!confirm('Delete this render? The video files will be removed but scenes, audio and script are kept so you can re-stitch.')) return
                setDeleting(true)
                try { await api.deleteRender(job.id); onRefresh() }
                catch (e: any) { alert(`Delete failed: ${e.message}`) }
                finally { setDeleting(false) }
              }}
              disabled={deleting}
              className="px-3 py-1.5 rounded-lg bg-red-500/10 border border-red-500/20 text-xs text-red-300 hover:bg-red-500/20 flex items-center gap-1.5"
              title="Delete the assembled video files so you can re-render fresh"
            >
              <Trash2 className="w-3.5 h-3.5" /> {deleting ? 'Deleting…' : 'Delete render'}
            </button>
          )}
        </div>
      </div>

      <div className="relative aspect-video bg-black rounded-2xl overflow-hidden border border-white/5">
        {hasVideo ? (
          <video
            src={mediaUrl(job.long_video_path)}
            poster={mediaUrl(job.thumbnail_path)}
            controls
            playsInline
            preload="metadata"
            className="w-full h-full object-contain"
          />
        ) : (
          <div className="w-full h-full flex flex-col items-center justify-center text-xs font-mono text-inkmuted space-y-2 p-6 text-center">
            <Film className="w-8 h-8 text-inkmuted opacity-50" />
            <p>Video not assembled yet. Approve the script, render scenes, and JimVids will stitch everything automatically.</p>
          </div>
        )}
      </div>

      <div className="grid grid-cols-1 md:grid-cols-3 gap-3 text-xs">
        <div className="rounded-xl bg-panel2 p-3 border border-white/5">
          <div className="font-mono text-[11px] text-inkmuted">TITLE</div>
          <div className="text-white font-medium mt-1">{job.title_text || '—'}</div>
        </div>
        <div className="rounded-xl bg-panel2 p-3 border border-white/5 md:col-span-2">
          <div className="font-mono text-[11px] text-inkmuted">DESCRIPTION</div>
          <div className="text-white mt-1 line-clamp-3">{job.description_text || '—'}</div>
        </div>
      </div>
    </div>
  )
}
