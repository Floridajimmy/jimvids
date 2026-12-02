import { Download, Sparkles, Smartphone } from 'lucide-react'
import { mediaUrl } from '../api'
import type { Job } from '../types'

export default function ShortsGrid({ job }: { job: Job }) {
  const shorts = job.shorts || []

  return (
    <div className="bg-panel rounded-2xl p-5 border border-white/5 space-y-4">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
        <div>
          <div className="flex items-center gap-2">
            <Smartphone className="w-5 h-5 text-neon" />
            <h3 className="font-semibold text-white">6 Vertical Shorts</h3>
            <span className="text-xs font-mono px-2 py-0.5 rounded bg-white/5 text-inkmuted">9:16 • 1080×1920</span>
          </div>
          <p className="text-xs text-inkmuted mt-0.5">
            Qwen picked the 6 best standalone hooks — intentional crops with hook captions, not random cutouts.
          </p>
        </div>
      </div>

      <div className="grid grid-cols-2 md:grid-cols-3 lg:grid-cols-6 gap-3">
        {shorts.map((s) => (
          <div
            key={s.id}
            className="rounded-2xl bg-panel2 border border-white/5 hover:border-white/10 overflow-hidden flex flex-col transition"
          >
            <div className="relative aspect-[9/16] bg-black flex items-center justify-center">
              {s.video_path ? (
                <video
                  src={mediaUrl(s.video_path)}
                  controls
                  playsInline
                  preload="metadata"
                  className="w-full h-full object-cover"
                />
              ) : (
                <span className="text-[11px] font-mono text-inkmuted">rendering…</span>
              )}
              <span className="absolute top-2 left-2 text-[10px] font-mono px-1.5 py-0.5 rounded bg-black/70 text-white font-semibold">
                Short #{s.id}
              </span>
              <span className="absolute top-2 right-2 text-[10px] font-mono px-1.5 py-0.5 rounded bg-black/70 text-neon">
                {s.duration?.toFixed(0)}s
              </span>
            </div>

            <div className="p-2.5 text-xs space-y-1.5 flex-1 flex flex-col justify-between">
              <div>
                <p className="font-medium text-white line-clamp-2 text-[11px]">{s.title}</p>
                {s.hook && (
                  <p className="text-[10px] text-inkmuted italic line-clamp-2 mt-1">"{s.hook}"</p>
                )}
              </div>
              <div className="pt-1 flex items-center justify-between text-[11px] font-mono">
                {s.video_path && (
                  <a
                    href={mediaUrl(s.video_path)}
                    download={`short_${String(s.id).padStart(2, '0')}.mp4`}
                    className="text-neon hover:underline flex items-center gap-1 font-sans"
                  >
                    <Download className="w-3 h-3" /> download
                  </a>
                )}
                {s.source_scene_ids?.length > 0 && (
                  <span className="text-inkmuted">src: {s.source_scene_ids.join(',')}</span>
                )}
              </div>
            </div>
          </div>
        ))}
      </div>
    </div>
  )
}
