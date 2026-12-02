import { useEffect, useRef, useState } from 'react'
import { CloudRain, Loader2, Music, Sparkles, Upload, Wand2, X } from 'lucide-react'
import { api } from '../api'
import type { CharacterProfile, GenreStyle } from '../types'
import { useToast } from './Toast'

const VENUES = [
  { key: 'outdoor_festival', label: 'Outdoor festival · main stage' },
  { key: 'indoor_arena', label: 'Indoor arena · lasers & crowd' },
  { key: 'intimate_club', label: 'Intimate club · haze & strobes' },
  { key: 'stadium', label: 'Stadium · pyro & big screen' },
]

export default function ConcertModal({
  open,
  onClose,
  onCreated,
}: {
  open: boolean
  onClose: () => void
  onCreated: (jobId: string) => void
}) {
  const [genres, setGenres] = useState<GenreStyle[]>([])
  const [characters, setCharacters] = useState<CharacterProfile[]>([])
  const [genre, setGenre] = useState('country')
  const [venue, setVenue] = useState('outdoor_festival')
  const [performer, setPerformer] = useState('')
  const [drone, setDrone] = useState(true)
  const [sampleMode, setSampleMode] = useState(true)
  const [song, setSong] = useState<File | null>(null)
  const [submitting, setSubmitting] = useState(false)
  const fileRef = useRef<HTMLInputElement>(null)
  const { toast } = useToast()

  useEffect(() => {
    if (!open) return
    api.genres().then((gs) => {
      setGenres(gs)
      if (gs.length) setGenre(gs[0].key)
    }).catch(() => {})
    api.listCharacters().then(setCharacters).catch(() => {})
  }, [open])

  if (!open) return null

  const chosenGenre = genres.find((g) => g.key === genre)

  async function submit() {
    if (!song) {
      toast('Upload a song file first', 'err')
      return
    }
    setSubmitting(true)
    toast('Choreographing concert scenes…', 'info')
    try {
      const job = await api.createConcert({
        song,
        genre,
        venue,
        performer_character_id: performer || undefined,
        drone_intro: drone,
        sample: sampleMode,
      })
      toast('Concert video factory started', 'ok')
      onClose()
      onCreated(job.id)
    } catch (e: any) {
      toast(e.message, 'err')
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <div className="fixed inset-0 z-50 bg-black/70 backdrop-blur-sm flex items-center justify-center p-4">
      <div className="bg-panel rounded-3xl border border-white/10 max-w-xl w-full overflow-hidden flex flex-col shadow-2xl">
        <div className="p-5 border-b border-white/5 flex items-center justify-between">
          <div className="flex items-center gap-2">
            <Music className="w-5 h-5 text-neon" />
            <h3 className="font-semibold text-white">Concert / Music Video</h3>
          </div>
          <button onClick={onClose} className="p-1 rounded text-inkmuted hover:text-white">
            <X className="w-4 h-4" />
          </button>
        </div>

        <div className="p-5 space-y-4 text-xs overflow-y-auto max-h-[85vh]">
          <div className="rounded-2xl p-3 bg-fuchsia-500/10 border border-fuchsia-500/30 text-fuchsia-200 space-y-1">
            <div className="flex items-center gap-1.5 font-bold text-white text-sm">
              <Sparkles className="w-4 h-4 text-fuchsia-300" /> Upload a song — JimVids choreographs the rest
            </div>
            <div>
              Drone intro → stage reveal → performer under stage lights → singing cutaways → crowd shots → final frame. Your uploaded track replaces the narration audio, and the performer's lips sync with the song.
            </div>
          </div>

          {/* Song upload */}
          <div>
            <label className="text-inkmuted">Song file (mp3 / wav / aac / m4a / ogg — e.g. from Suno)</label>
            <input
              ref={fileRef}
              type="file"
              accept="audio/*"
              className="hidden"
              onChange={(e) => setSong(e.target.files?.[0] || null)}
            />
            <div
              onClick={() => fileRef.current?.click()}
              className="mt-1 border border-dashed border-white/20 rounded-2xl p-4 text-center cursor-pointer hover:border-accent transition bg-panel2 space-y-1"
            >
              <Upload className="w-5 h-5 mx-auto text-inkmuted" />
              <div className="font-bold text-white">{song ? song.name : 'Click to select song'}</div>
              <div className="text-[11px] font-mono text-inkmuted">
                {song ? `${(song.size / 1024 / 1024).toFixed(1)} MB` : 'drag & drop also works'}
              </div>
            </div>
          </div>

          {/* Genre */}
          <div>
            <label className="text-inkmuted">Genre vibe</label>
            <div className="grid grid-cols-2 gap-2 mt-1">
              {genres.map((g) => {
                const sel = g.key === genre
                return (
                  <button
                    key={g.key}
                    type="button"
                    onClick={() => setGenre(g.key)}
                    className={`rounded-2xl p-3 text-left border transition ${
                      sel ? 'bg-accent/20 border-accent glow-red' : 'bg-panel2 border-white/5 hover:border-white/15'
                    }`}
                  >
                    <div className="font-bold text-white text-xs">{g.label}</div>
                  </button>
                )
              })}
            </div>
            {chosenGenre && (
              <p className="text-[11px] font-mono text-inkmuted mt-1.5 line-clamp-2">
                {chosenGenre.style_suffix}
              </p>
            )}
          </div>

          {/* Venue */}
          <div>
            <label className="text-inkmuted">Venue</label>
            <div className="grid grid-cols-2 gap-2 mt-1">
              {VENUES.map((v) => {
                const sel = v.key === venue
                return (
                  <button
                    key={v.key}
                    type="button"
                    onClick={() => setVenue(v.key)}
                    className={`rounded-2xl p-2.5 text-left border text-[11px] font-mono transition ${
                      sel ? 'bg-neon/15 border-neon text-white' : 'bg-panel2 border-white/5 text-ink hover:text-white'
                    }`}
                  >
                    {v.label}
                  </button>
                )
              })}
            </div>
          </div>

          {/* Performer character */}
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="text-inkmuted">Performer (character)</label>
              <select
                value={performer}
                onChange={(e) => setPerformer(e.target.value)}
                className="w-full mt-1 bg-panel2 border border-white/10 rounded-xl px-3 py-2 text-white font-mono text-[11px]"
              >
                <option value="">Generic performer</option>
                {characters.map((c) => (
                  <option key={c.id} value={c.id}>
                    {c.name} {c.lora_filename ? '· trained LoRA' : ''}
                  </option>
                ))}
              </select>
            </div>
            <div>
              <label className="text-inkmuted">Lip-sync</label>
              <div className="mt-1 text-[11px] font-mono text-inkmuted rounded-xl p-2 bg-panel2 border border-white/5">
                Enabled when FaceFusion is installed on this machine (check Preflight)
              </div>
            </div>
          </div>

          {/* Sample / Test run */}
          <div className="rounded-2xl p-3 bg-neon/10 border border-neon/30 space-y-1.5">
            <label className="flex items-center gap-2 cursor-pointer">
              <input
                type="checkbox"
                checked={sampleMode}
                onChange={(e) => setSampleMode(e.target.checked)}
                className="w-4 h-4 accent-neon rounded"
              />
              <span className="text-white font-medium">Sample / Test run — first 30 seconds only</span>
            </label>
            <p className="text-[11px] text-inkmuted font-mono">
              Renders ~2–3 scenes to test if you like the visuals before committing to the full song. You can proceed to the full render right from the test screen.
            </p>
          </div>

          {/* Drone intro checkbox */}
          <label className="flex items-center gap-2 cursor-pointer pt-1">
            <input
              type="checkbox"
              checked={drone}
              onChange={(e) => setDrone(e.target.checked)}
              className="w-4 h-4 accent-neon rounded"
            />
            <span className="text-white">Start with a drone shot (sky push-in down into the venue)</span>
          </label>

          <p className="text-[11px] text-inkmuted font-mono italic">
            Each concert scene is a real LTX 2.5 render (≈28 min per clip on this 3090, or ~2–4 min per clip on RunPod). The song's total length determines the scene count.
          </p>
        </div>

        <div className="p-4 border-t border-white/5 flex items-center justify-between">
          <button onClick={onClose} className="px-3 py-1.5 rounded-lg text-inkmuted hover:text-white font-mono text-xs">
            Cancel
          </button>
          <button
            type="button"
            onClick={submit}
            disabled={submitting || !song}
            className="px-5 py-2.5 rounded-2xl bg-gradient-to-r from-neon via-fuchsia-500 to-accent text-white font-bold text-xs flex items-center gap-2 hover:brightness-110 disabled:opacity-40 shadow-xl"
          >
            {submitting ? <Loader2 className="w-4 h-4 animate-spin" /> : <Wand2 className="w-4 h-4" />}
            {submitting ? 'Choreographing…' : sampleMode ? 'Render 30s sample' : 'Generate full concert video'}
          </button>
        </div>
      </div>
    </div>
  )
}
