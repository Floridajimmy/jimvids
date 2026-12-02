import { useRef, useState } from 'react'
import { Camera, Download, Flame, Image as ImageIcon, Loader2, RefreshCw, Sparkles, Upload } from 'lucide-react'
import { api, mediaUrl } from '../api'
import type { Job } from '../types'
import { useToast } from './Toast'

export default function TitleCardEditor({ job, onRefresh }: { job: Job; onRefresh: () => void }) {
  const [busy, setBusy] = useState(false)
  const [abBusy, setAbBusy] = useState(false)
  const fileRef = useRef<HTMLInputElement>(null)
  const tcFileRef = useRef<HTMLInputElement>(null)
  const { toast } = useToast()

  async function regenerate() {
    setBusy(true)
    toast('Generating title card + thumbnail…', 'info')
    try {
      await api.regenerateTitle(job.id)
      toast('Title card + thumbnail regenerated', 'ok')
      onRefresh()
    } catch (e: any) {
      toast(e.message || 'Generation failed', 'err')
    } finally {
      setBusy(false)
    }
  }

  async function onUpload(e: React.ChangeEvent<HTMLInputElement>) {
    const f = e.target.files?.[0]
    if (!f) return
    setBusy(true)
    toast('Uploading character anchor…', 'info')
    try {
      await api.uploadAnchor(job.id, f)
      toast('Character anchor saved — locked for I2V', 'ok')
      onRefresh()
    } catch (e: any) {
      toast(e.message || 'Upload failed', 'err')
    } finally {
      setBusy(false)
    }
  }

  async function onUploadTitleCard(e: React.ChangeEvent<HTMLInputElement>) {
    const f = e.target.files?.[0]
    if (!f) return
    setBusy(true)
    toast('Applying custom title card…', 'info')
    try {
      await api.uploadTitleCard(job.id, f)
      toast('Title card applied — click "Re-stitch final" to rebuild the video with it', 'ok')
      onRefresh()
    } catch (err: any) {
      toast(err.message || 'Upload failed', 'err')
    } finally {
      setBusy(false)
    }
  }

  async function generateThumbnailVariations() {
    setAbBusy(true)
    toast('Generating 3 thumbnail variations…', 'info')
    try {
      await api.thumbnailVariations(job.id)
      toast('3 thumbnail options ready below', 'ok')
      onRefresh()
    } catch (err: any) {
      toast(err.message || 'Generation failed', 'err')
    } finally {
      setAbBusy(false)
    }
  }

  return (
    <div className="bg-panel rounded-2xl p-5 border border-white/5 space-y-4">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
        <div>
          <div className="flex items-center gap-2">
            <ImageIcon className="w-5 h-5 text-fuchsia-400" />
            <h3 className="font-semibold text-white">Title Card, Thumbnail & Character Anchor</h3>
          </div>
          <p className="text-xs text-inkmuted mt-0.5">
            The intro card is animated into the first 5 seconds of the video. Regenerate artwork anytime after clips are done.
          </p>
        </div>
        <button
          onClick={regenerate}
          disabled={busy}
          className="px-3.5 py-1.5 rounded-lg bg-panel2 border border-white/10 hover:bg-white/10 text-xs text-white flex items-center gap-1.5 self-start sm:self-auto font-medium disabled:opacity-40"
        >
          {busy ? <Loader2 className="w-3.5 h-3.5 animate-spin" /> : <RefreshCw className="w-3.5 h-3.5" />}
          {busy ? 'Generating…' : 'Regenerate title + thumbnail'}
        </button>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
        {/* Intro card */}
        <div className="rounded-2xl bg-panel2 border border-white/5 p-3 space-y-2">
          <div className="flex items-center justify-between text-xs">
            <span className="font-mono text-inkmuted">INTRO / TITLE CARD</span>
            <span className="text-[10px] text-neon font-mono">16:9 • 1280×720</span>
          </div>
          <div className="aspect-video bg-black/60 rounded-xl overflow-hidden flex items-center justify-center">
            {job.intro_card_path ? (
              <img src={mediaUrl(job.intro_card_path)} alt="intro card" className="w-full h-full object-cover" />
            ) : (
              <span className="text-xs font-mono text-inkmuted">generated at stage 7</span>
            )}
          </div>
          {job.intro_card_path && (
            <a
              href={mediaUrl(job.intro_card_path)}
              download
              className="text-xs text-neon hover:underline flex items-center gap-1 font-mono"
            >
              <Download className="w-3 h-3" /> download intro_card.png
            </a>
          )}
          <div className="flex items-center justify-between text-xs pt-1">
            <button
              onClick={() => tcFileRef.current?.click()}
              className="text-xs text-neon hover:underline flex items-center gap-1 font-mono"
            >
              <Upload className="w-3 h-3" /> upload your own title card
            </button>
            <input ref={tcFileRef} type="file" accept="image/*" onChange={onUploadTitleCard} className="hidden" />
          </div>
        </div>

        {/* Thumbnail */}
        <div className="rounded-2xl bg-panel2 border border-white/5 p-3 space-y-2">
          <div className="flex items-center justify-between text-xs">
            <span className="font-mono text-inkmuted">YOUTUBE THUMBNAIL</span>
            <div className="flex items-center gap-1">
              <span className="text-[10px] text-amber-300 font-mono">clickable artwork</span>
              <button
                onClick={generateThumbnailVariations}
                disabled={abBusy}
                className="text-[10px] text-amber-300 hover:underline flex items-center gap-0.5 font-mono disabled:opacity-40"
              >
                {abBusy ? <Loader2 className="w-2.5 h-2.5 animate-spin" /> : <Flame className="w-2.5 h-2.5" />}
                {abBusy ? '…' : 'A/B test'}
              </button>
            </div>
          </div>
          <div className="aspect-video bg-black/60 rounded-xl overflow-hidden flex items-center justify-center">
            {job.thumbnail_path ? (
              <img src={mediaUrl(job.thumbnail_path)} alt="thumbnail" className="w-full h-full object-cover" />
            ) : (
              <span className="text-xs font-mono text-inkmuted">generated at stage 7</span>
            )}
          </div>
          {job.thumbnail_path && (
            <a
              href={mediaUrl(job.thumbnail_path)}
              download
              className="text-xs text-amber-300 hover:underline flex items-center gap-1 font-mono"
            >
              <Download className="w-3 h-3" /> download thumbnail.png
            </a>
          )}
          <button
            onClick={async () => {
              const t = prompt('Thumbnail timestamp in seconds (e.g. 1.5, 3.0):', '1.5')
              if (!t) return
              try {
                await api.generateThumbnailFromFrame(job.id, parseFloat(t))
                toast('New thumbnail saved from video', 'ok')
                onRefresh()
              } catch (e: any) { toast(e.message || 'Frame capture failed', 'err') }
            }}
            className="text-xs text-cyan-300 hover:underline flex items-center gap-1 font-mono"
            title="Snap any frame from the rendered video as your thumbnail"
          >
            <Camera className="w-3 h-3" /> pick thumbnail from video
          </button>
          {job.thumbnail_variations && job.thumbnail_variations.length > 0 && (
            <div className="pt-1 space-y-1">
              <span className="text-[10px] text-inkmuted font-mono">A/B variations:</span>
              <div className="grid grid-cols-3 gap-1">
                {job.thumbnail_variations.map((p, i) => (
                  <a key={p} href={mediaUrl(p)} download={`thumbnail_option_${'ABC'[i]}.png`} className="aspect-video rounded overflow-hidden bg-black/60 block hover:ring-2 hover:ring-amber-300">
                    <img src={mediaUrl(p)} alt="thumb option" className="w-full h-full object-cover" />
                  </a>
                ))}
              </div>
            </div>
          )}
        </div>

        {/* Character anchor */}
        <div className="rounded-2xl bg-panel2 border border-white/5 p-3 space-y-2">
          <div className="flex items-center justify-between text-xs">
            <span className="font-mono text-inkmuted">CHARACTER ANCHOR</span>
            <span className="text-[10px] text-fuchsia-300 font-mono">I2V consistency locked</span>
          </div>
          <div className="aspect-video bg-black/60 rounded-xl overflow-hidden flex items-center justify-center">
            {job.character_anchor_path ? (
              <img src={mediaUrl(job.character_anchor_path)} alt="character anchor" className="w-full h-full object-cover" />
            ) : (
              <span className="text-xs font-mono text-inkmuted">generated at stage 4</span>
            )}
          </div>
          <div className="flex items-center justify-between text-xs">
            <button
              onClick={() => fileRef.current?.click()}
              className="text-xs text-fuchsia-300 hover:underline flex items-center gap-1 font-mono"
            >
              <Upload className="w-3 h-3" /> upload your own image
            </button>
            <input ref={fileRef} type="file" accept="image/*" onChange={onUpload} className="hidden" />
          </div>
        </div>
      </div>
    </div>
  )
}
