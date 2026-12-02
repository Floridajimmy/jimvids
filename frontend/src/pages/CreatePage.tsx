import { useEffect, useState } from 'react'
import { CheckCircle2, ChevronRight, Clock, Cloud, Flame, Layers, Loader2, Sparkles, TrendingUp, Wand2 } from 'lucide-react'
import { api } from '../api'
import type { CharacterProfile, ConfigData, DurationPreset, RenderResolution, StyleFormat, StylePreset, VoiceItem } from '../types'
import { useToast } from '../components/Toast'

const STYLE_PILLS = [
  '35mm film, shallow depth of field, anamorphic flares, teal & orange grade',
  'Drone aerials, sweeping landscape motion, 4K documentary',
  'Noir high contrast, neon edge lights, rain-slicked streets',
  'Clean corporate, bright natural light, subtle motion graphics',
  'Vintage VHS aesthetic, warm sepia, analog grain',
  'Hyperrealistic nature doc, slow push-in, golden hour',
]

interface Props {
  onCreated: (jobId: string) => void
  onOpenConcert?: () => void
  onOpenCharacters?: () => void
}

const INSPIRATION = [
  'Why we procrastinate (and how to stop)',
  'How GPUs actually work — explained simply',
  'The 2-minute morning habit that rewires focus',
  'Is coffee actually good for you?',
  'Why inflation keeps coming back',
  'The science of deep sleep',
]

const FORMATS: Array<{ key: StyleFormat; label: string; est: string; note: string }> = [
  { key: 'cinematic', label: 'Cinematic explainer', est: 'full GPU render', note: 'Every scene animated — best look, longest render' },
  { key: 'cartoon', label: 'Cartoon series', est: 'stylised & fast', note: 'Consistent character across episodes — pick your character below' },
  { key: 'slideshow', label: 'Slideshow + audio', est: '2–20 min total', note: 'One image per scene, gentle zoom — ~1 min per scene vs ~8 min for full animation' },
  { key: 'concert', label: 'Concert / music video', est: 'beat-synced', note: 'Crowd, lights, lip-sync performer — use the Concert tab for song upload' },
  { key: 'shorts_only', label: 'Shorts only', est: '~6–12 min', note: '6 vertical Shorts, no long video' },
]

export default function CreatePage({ onCreated, onOpenConcert, onOpenCharacters }: Props) {
  const [topic, setTopic] = useState('')
  const [niche, setNiche] = useState('')
  const [format, setFormat] = useState<StyleFormat>('cinematic')
  const [presets, setPresets] = useState<StylePreset[]>([])
  const [stylePreset, setStylePreset] = useState('cinematic')
  const [characters, setCharacters] = useState<CharacterProfile[]>([])
  const [characterId, setCharacterId] = useState<string>('')
  const [characterPrompt, setCharacterPrompt] = useState('')
  const [duration, setDuration] = useState<number>(120)
  const [durations, setDurations] = useState<DurationPreset[]>([])
  const [resolution, setResolution] = useState<RenderResolution>('full')
  const [voices, setVoices] = useState<VoiceItem[]>([])
  const [voiceId, setVoiceId] = useState<string>('')
  const [runpodAll, setRunpodAll] = useState(false)
  const [cfg, setCfg] = useState<ConfigData | null>(null)
  const [autoApprove, setAutoApprove] = useState(false)
  const [autoApproveScenes, setAutoApproveScenes] = useState(false)
  const [generateShorts, setGenerateShorts] = useState<boolean>(true)
  const [skipIntro, setSkipIntro] = useState(false)
  const [visualStylePrompt, setVisualStylePrompt] = useState('')
  const [negativeSet, setNegativeSet] = useState('default')
  const [negativeCustom, setNegativeCustom] = useState('')
  const [negativeSets, setNegativeSets] = useState<Record<string, string>>({})
  const [introStyle, setIntroStyle] = useState('epic')
  const [introPrompt, setIntroPrompt] = useState('')
  const [introStyles, setIntroStyles] = useState<Record<string, { label: string; description: string }>>({})
  const [polishing, setPolishing] = useState(false)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [trendIdeas, setTrendIdeas] = useState<string[]>([])
  const [trendBusy, setTrendBusy] = useState(false)
  const { toast } = useToast()

  useEffect(() => {
    api.listPresets().then((ps) => {
      setPresets(ps)
      if (ps.length) setStylePreset(ps[0].id)
    }).catch(() => {})
    api.durationPresets().then(setDurations).catch(() => {})
    api.listCharacters().then(setCharacters).catch(() => {})
    api.getConfig().then(setCfg).catch(() => {})
    api.getNegativePromptSets().then(setNegativeSets).catch(() => {})
    api.getIntroStyles().then(setIntroStyles).catch(() => {})
    api.voices().then((vs) => {
      setVoices(vs)
      const rec = vs.find((v) => v.recommended_female)
      if (rec) setVoiceId(rec.voice_id)
      else if (vs.length) setVoiceId(vs[0].voice_id)
    }).catch(() => {})
  }, [])

  useEffect(() => {
    const onCfg = (e: Event) => {
      const detail = (e as CustomEvent).detail
      if (detail) setCfg(detail)
      else api.getConfig().then(setCfg).catch(() => {})
    }
    const onFocus = () => api.getConfig().then(setCfg).catch(() => {})
    window.addEventListener('config:changed', onCfg)
    window.addEventListener('focus', onFocus)
    return () => {
      window.removeEventListener('config:changed', onCfg)
      window.removeEventListener('focus', onFocus)
    }
  }, [])

  useEffect(() => {
    if (cfg?.generate_shorts !== undefined) setGenerateShorts(cfg.generate_shorts)
  }, [cfg?.generate_shorts])
  useEffect(() => {
    if (cfg?.skip_intro_card !== undefined) setSkipIntro(cfg.skip_intro_card)
  }, [cfg?.skip_intro_card])
  useEffect(() => {
    if (format === 'cartoon') {
      const p = presets.find((x) => x.id.includes('cartoon') || x.name.toLowerCase().includes('cartoon'))
      if (p) setStylePreset(p.id)
    }
  }, [format, presets])

  async function handlePolish() {
    if (!visualStylePrompt.trim()) return
    setPolishing(true)
    try {
      const p = await api.polishPrompt(visualStylePrompt)
      setVisualStylePrompt(p)
      toast('Prompt enhanced for LTX 2.5', 'ok')
    } catch (e: any) {
      toast(e.message || 'Polish failed — check local LLM in Preflight', 'err')
    } finally {
      setPolishing(false)
    }
  }

  async function submit(e: React.FormEvent) {
    e.preventDefault()
    if (!topic.trim()) return
    setLoading(true)
    setError(null)
    toast('Starting your video factory…', 'info')
    try {
      const job = await api.createJob({
        topic: topic.trim(),
        niche: niche.trim() || undefined,
        style_preset: stylePreset,
        style_format: format,
        character_id: characterId || undefined,
        character_prompt: characterPrompt.trim() || undefined,
        target_duration_seconds: duration,
        render_resolution: resolution,
        voice_id: voiceId || undefined,
        send_all_to_runpod: runpodAll,
        auto_approve_script: autoApprove,
        auto_approve_scenes: autoApproveScenes,
        generate_shorts: format === 'shorts_only' ? true : generateShorts,
        skip_intro_card: skipIntro,
        visual_style_prompt: visualStylePrompt.trim() || undefined,
        negative_prompt_set: negativeSet,
        negative_prompt_custom: negativeSet === 'custom' ? negativeCustom.trim() || undefined : undefined,
        intro_style: introStyle,
        intro_prompt: introPrompt.trim() || undefined,
      })
      toast('Job queued — research starting now', 'ok')
      onCreated(job.id)
    } catch (err: any) {
      setError(err.message || 'Creation failed')
      toast(err.message || 'Creation failed', 'err')
    } finally {
      setLoading(false)
    }
  }

  const chosenPreset = presets.find((p) => p.id === stylePreset)
  const chosenDuration = durations.find((d) => d.seconds === duration)
  const chosenChar = characters.find((c) => c.id === characterId)
  const isShorts = chosenDuration?.category === 'shorts'
  const isChaptered = !!chosenDuration?.chapter_mode
  const shortsGroup = durations.filter((d) => d.category === 'shorts')
  const longGroup = durations.filter((d) => d.category === 'long')
  const runpodReady = !!(cfg?.runpod_api_key && cfg?.runpod_endpoint_id)

  return (
    <div className="max-w-4xl mx-auto px-4 py-8 space-y-8">
      {/* Hero */}
      <div className="text-center space-y-3">
        <div className="inline-flex items-center gap-2 px-3 py-1 rounded-full bg-panel2 border border-white/5 text-xs font-mono text-neon">
          <Sparkles className="w-3.5 h-3.5" /> local • RTX 3090 • LTX 2.5 • Qwen • ElevenLabs • optional RunPod cloud burst
        </div>
        <h1 className="text-4xl sm:text-5xl font-extrabold tracking-tight text-white">
          One topic. <span className="text-accent glow-red">Full video factory.</span>
        </h1>
        <p className="text-inkmuted text-sm sm:text-base max-w-xl mx-auto">
          Type a topic and JimVids will research, script, voice, animate, and assemble a YouTube long-form video plus 6 vertical Shorts — entirely on your machine.
        </p>
      </div>

      <form onSubmit={submit} className="bg-panel rounded-3xl p-6 sm:p-8 border border-white/10 space-y-6 shadow-2xl">
        {/* Topic */}
        <div className="space-y-2">
          <label className="text-sm font-semibold text-white flex items-center justify-between">
            <span>Video topic or niche *</span>
            <span className="text-xs font-mono text-inkmuted font-normal">be specific</span>
          </label>
          <input
            type="text"
            required
            placeholder="e.g. Why we procrastinate — the neuroscience explained"
            value={topic}
            onChange={(e) => setTopic(e.target.value)}
            className="w-full bg-panel2 border border-white/10 rounded-2xl px-4 py-3.5 text-base sm:text-lg text-white placeholder-inkmuted/60 focus:outline-none focus:border-accent font-medium shadow-inner"
          />
        </div>

        {/* Inspiration */}
        <div className="space-y-2">
          <div className="flex items-center justify-between">
            <span className="text-xs text-inkmuted font-mono flex items-center gap-1.5">
              <Flame className="w-3.5 h-3.5 text-amber-300" /> Or try one of these:
            </span>
            <button
              type="button"
              disabled={trendBusy}
              onClick={async () => {
                setTrendBusy(true)
                try {
                  const ideas = await api.trendingIdeas(niche || topic, 8)
                  setTrendIdeas(ideas)
                  toast('8 trending hooks ready below', 'ok')
                } catch (e: any) { toast(e.message || 'Scout failed', 'err') }
                finally { setTrendBusy(false) }
              }}
              className="text-xs font-mono text-neon hover:underline flex items-center gap-1 disabled:opacity-40"
            >
              {trendBusy ? <Loader2 className="w-3 h-3 animate-spin" /> : <TrendingUp className="w-3 h-3" />}
              {trendBusy ? 'Scouting…' : '⚡ Trending ideas'}
            </button>
          </div>
          {trendIdeas.length > 0 && (
            <div className="flex flex-wrap gap-2 pb-1">
              {trendIdeas.map((t) => (
                <button
                  key={t}
                  type="button"
                  onClick={() => setTopic(t)}
                  className="text-xs px-3 py-1.5 rounded-xl bg-neon/10 border border-neon/30 text-neon hover:bg-neon/20 transition text-left"
                >
                  {t}
                </button>
              ))}
            </div>
          )}
          <div className="flex flex-wrap gap-2">
            {INSPIRATION.map((t) => (
              <button
                key={t}
                type="button"
                onClick={() => setTopic(t)}
                className="text-xs px-3 py-1.5 rounded-xl bg-panel2 border border-white/5 text-ink hover:text-white hover:border-white/15 transition text-left"
              >
                {t}
              </button>
            ))}
          </div>
        </div>

        {/* Video format chips */}
        <div className="space-y-3">
          <label className="text-xs font-semibold text-white">Video format</label>
          <div className="grid grid-cols-2 sm:grid-cols-5 gap-2">
            {FORMATS.map((f) => {
              const sel = format === f.key
              return (
                <button
                  key={f.key}
                  type="button"
                  onClick={() => {
                    if (f.key === 'concert' && onOpenConcert) {
                      onOpenConcert()
                    } else {
                      setFormat(f.key)
                    }
                  }}
                  className={`rounded-2xl p-3 text-left border transition ${
                    sel ? 'bg-accent/20 border-accent glow-red' : 'bg-panel2 border-white/5 hover:border-white/15'
                  }`}
                >
                  <div className="font-bold text-xs text-white">{f.label}</div>
                  <div className="text-[10px] font-mono text-inkmuted mt-0.5">{f.est}</div>
                  <p className="text-[10px] text-inkmuted/80 mt-1 line-clamp-2">{f.note}</p>
                </button>
              )
            })}
          </div>
        </div>

        {/* Duration selector */}
        <div className="space-y-3">
          <div className="flex items-center justify-between">
            <label className="text-xs font-semibold text-white flex items-center gap-2">
              <Clock className="w-3.5 h-3.5 text-accent" /> Target video length
            </label>
            <span className="text-xs font-mono text-inkmuted">
              {chosenDuration?.estimated_scenes} scenes
            </span>
          </div>
          <div className="space-y-2">
            <div className="text-[11px] font-mono text-inkmuted">Short-form (fast single-scene script)</div>
            <div className="grid grid-cols-4 gap-2">
              {shortsGroup.map((d) => {
                const sel = d.seconds === duration
                return (
                  <button
                    key={d.seconds}
                    type="button"
                    onClick={() => setDuration(d.seconds)}
                    className={`rounded-2xl p-2.5 text-left border transition ${
                      sel ? 'bg-accent/20 border-accent glow-red' : 'bg-panel2 border-white/5 hover:border-white/15'
                    }`}
                  >
                    <div className="font-bold text-xs text-white">{d.label}</div>
                  </button>
                )
              })}
            </div>
          </div>
          <div className="space-y-2 pt-1">
            <div className="text-[11px] font-mono text-inkmuted">YouTube long-form (explainer + 6 Shorts) — measured ≈28 min per clip on this 3090</div>
            <div className="grid grid-cols-3 md:grid-cols-6 gap-2">
              {longGroup.map((d) => {
                const sel = d.seconds === duration
                return (
                  <button
                    key={d.seconds}
                    type="button"
                    onClick={() => setDuration(d.seconds)}
                    className={`rounded-2xl p-2.5 text-left border transition relative ${
                      sel ? 'bg-accent/20 border-accent glow-red' : 'bg-panel2 border-white/5 hover:border-white/15'
                    }`}
                  >
                    {d.badge && (
                      <span className="absolute -top-1.5 -right-1 text-[9px] font-mono px-1.5 py-0.2 rounded-full bg-fuchsia-500/25 border border-fuchsia-400 text-fuchsia-200">
                        {d.badge}
                      </span>
                    )}
                    <div className="font-bold text-xs text-white">{d.label}</div>
                    <div className="text-[10px] font-mono text-inkmuted mt-0.5">{d.estimated_scenes} scenes</div>
                  </button>
                )
              })}
            </div>
          </div>
          {isChaptered && (
            <div className="rounded-2xl p-3 bg-fuchsia-500/10 border border-fuchsia-500/30 text-xs text-fuchsia-200 flex items-start gap-2.5">
              <Layers className="w-4 h-4 mt-0.5 shrink-0 text-fuchsia-300" />
              <div>
                <strong className="text-white">Chapter mode on:</strong> videos 8 minutes and longer are scripted in chapters (outline → per-chapter scenes) so the script stays coherent end-to-end.
              </div>
            </div>
          )}
          {isShorts && (
            <div className="rounded-2xl p-3 bg-cyan-500/10 border border-cyan-500/30 text-xs text-cyan-200 flex items-start gap-2.5">
              <Sparkles className="w-4 h-4 mt-0.5 shrink-0 text-cyan-300" />
              <div>
                <strong className="text-white">Shorts mode:</strong> one punchy hook-first scene only — this is the Short itself.
              </div>
            </div>
          )}
        </div>

        {/* Character consistency (same face in every video) */}
        <div className="space-y-3">
          <div className="flex items-center justify-between">
            <label className="text-xs font-semibold text-white">Consistent character (same face every video)</label>
            <button
              type="button"
              onClick={onOpenCharacters}
              className="text-xs font-mono text-neon hover:underline inline-flex items-center gap-1"
            >
              Manage characters <ChevronRight className="w-3 h-3" />
            </button>
          </div>
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
            <select
              value={characterId}
              onChange={(e) => setCharacterId(e.target.value)}
              className="bg-panel2 border border-white/10 rounded-xl px-3 py-2.5 text-sm text-white focus:outline-none focus:border-accent"
            >
              <option value="">No fixed character (per-job prompt only)</option>
              {characters.map((c) => (
                <option key={c.id} value={c.id}>
                  {c.name} {c.lora_filename ? '· trained LoRA' : c.anchor_image_url ? '· anchor image' : ''}
                </option>
              ))}
            </select>
            <input
              type="text"
              placeholder="Or one-off vibe: enthusiastic educator, natural expressions…"
              value={characterPrompt}
              onChange={(e) => setCharacterPrompt(e.target.value)}
              className="bg-panel2 border border-white/10 rounded-xl px-3 py-2.5 text-xs text-white font-mono focus:outline-none focus:border-neon"
            />
          </div>
          {chosenChar && (
            <div className="text-[11px] font-mono text-inkmuted rounded-xl p-2.5 bg-panel2 border border-white/5 flex items-center justify-between flex-wrap gap-2">
              <span>
                Using <strong className="text-white">{chosenChar.name}</strong>
                {chosenChar.lora_filename && ' · LoRA loads per scene for identical face'}
                {chosenChar.anchor_image_url && ' · anchor image'}
              </span>
              <span className="text-emerald-300 flex items-center gap-1"><CheckCircle2 className="w-3 h-3" /> identity locked</span>
            </div>
          )}
        </div>

        {/* Niche + voice */}
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          <div>
            <label className="text-xs font-semibold text-white">Target niche / channel theme</label>
            <input
              type="text"
              placeholder="e.g. science documentary, personal growth, finance"
              value={niche}
              onChange={(e) => setNiche(e.target.value)}
              className="w-full mt-1.5 bg-panel2 border border-white/10 rounded-xl px-3.5 py-2.5 text-sm text-white focus:outline-none focus:border-accent"
            />
          </div>
          <div>
            <label className="text-xs font-semibold text-white">Narration voice (female default recommended)</label>
            <select
              value={voiceId}
              onChange={(e) => setVoiceId(e.target.value)}
              className="w-full mt-1.5 bg-panel2 border border-white/10 rounded-xl px-3.5 py-2.5 text-sm text-white focus:outline-none focus:border-accent"
            >
              {voices.map((v) => (
                <option key={v.voice_id} value={v.voice_id}>
                  {v.name} {v.recommended_female ? '★ female' : ''}
                </option>
              ))}
            </select>
          </div>
        </div>

        {/* Style presets */}
        <div className="space-y-3">
          <label className="text-xs font-semibold text-white flex items-center justify-between">
            <span>Visual style preset</span>
            <span className="text-xs font-mono text-neon">{chosenPreset?.name}</span>
          </label>
          <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
            {presets.map((p) => {
              const sel = p.id === stylePreset
              return (
                <button
                  key={p.id}
                  type="button"
                  onClick={() => setStylePreset(p.id)}
                  className={`rounded-2xl p-3.5 text-left border transition flex flex-col justify-between ${
                    sel ? 'bg-accent/15 border-accent shadow glow-red' : 'bg-panel2 border-white/5 hover:border-white/15'
                  }`}
                >
                  <div className="space-y-1">
                    <div className="font-bold text-sm text-white">{p.name}</div>
                    <p className="text-[11px] text-inkmuted line-clamp-2">{p.description}</p>
                  </div>
                  <span className="text-[10px] font-mono text-inkmuted mt-3">LTX {p.ltx_steps} steps</span>
                </button>
              )
            })}
          </div>
        </div>

        {/* Prompt studio — custom cinematic prompt + negative sets */}
        <div className="space-y-3 rounded-2xl bg-panel2/60 border border-white/5 p-4">
          <div className="flex items-center justify-between">
            <label className="text-xs font-semibold text-white flex items-center gap-1.5">
              <Sparkles className="w-3.5 h-3.5 text-accent" /> Custom style prompt (cinematic explainer)
            </label>
            <button
              type="button"
              onClick={handlePolish}
              disabled={polishing || !visualStylePrompt.trim()}
              className="text-[11px] font-semibold text-accent hover:text-accent/80 disabled:opacity-30 disabled:cursor-not-allowed flex items-center gap-1 transition"
              title="Enhance the prompt for the LTX 2.5 model using your local LLM"
            >
              {polishing ? <Loader2 className="w-3 h-3 animate-spin" /> : <Wand2 className="w-3 h-3" />} AI polish
            </button>
          </div>
          <textarea
            rows={2}
            value={visualStylePrompt}
            onChange={(e) => setVisualStylePrompt(e.target.value)}
            placeholder={"e.g. shot on 35mm film, anamorphic flares, teal & orange grade — appended to every scene's LTX prompt"}
            className="w-full bg-panel border border-white/10 rounded-xl px-3 py-2 text-xs text-white focus:outline-none focus:border-accent resize-y font-mono"
          />
          <div className="flex flex-wrap gap-1.5">
            {STYLE_PILLS.map((pill) => (
              <button
                key={pill}
                type="button"
                onClick={() => setVisualStylePrompt((prev) => (prev ? prev + ', ' + pill : pill))}
                className="text-[10px] font-mono rounded-lg px-2 py-1 bg-white/5 hover:bg-white/10 text-inkmuted hover:text-white border border-white/5 transition"
              >
                + {pill.slice(0, 36)}…
              </button>
            ))}
          </div>
          {/* Negative prompt sets */}
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 pt-2 border-t border-white/5">
            <div>
              <label className="text-xs font-semibold text-white">Negative prompt (what to avoid)</label>
              <select
                value={negativeSet}
                onChange={(e) => setNegativeSet(e.target.value)}
                className="w-full mt-1.5 bg-panel border border-white/10 rounded-xl px-3 py-2 text-xs text-white font-mono focus:outline-none focus:border-accent"
              >
                {Object.keys(negativeSets).map((k) => (
                  <option key={k} value={k}>{k}</option>
                ))}
                <option value="custom">custom (type your own)</option>
              </select>
              <p className="text-[10px] text-inkmuted font-mono mt-1">Applies to RunPod/ComfyUI scene rendering.</p>
            </div>
            <div>
              <label className="text-xs font-semibold text-white">
                {negativeSet === 'custom' ? 'Custom negative text' : 'Excludes'}
              </label>
              {negativeSet === 'custom' ? (
                <input
                  type="text"
                  value={negativeCustom}
                  onChange={(e) => setNegativeCustom(e.target.value)}
                  placeholder="blurry, watermark, text…"
                  className="w-full mt-1.5 bg-panel border border-white/10 rounded-xl px-3 py-2 text-xs text-white font-mono focus:outline-none focus:border-accent"
                />
              ) : (
                <p className="mt-1.5 text-[10px] font-mono text-inkmuted line-clamp-3 bg-panel/50 rounded-xl px-3 py-2 border border-white/5">
                  {negativeSets[negativeSet] || '—'}
                </p>
              )}
            </div>
          </div>
        </div>

        {/* Cinematic intro scene */}
        <div className="bg-panel2/60 border border-white/5 rounded-2xl p-4 space-y-3">
          <div className="flex items-center justify-between">
            <span className="text-xs font-semibold text-white">Cinematic intro scene</span>
            <span className="text-[10px] text-inkmuted">sets the movie-quality hook for scene 1</span>
          </div>
          <div>
            <label className="text-[11px] text-inkmuted block mb-1.5">Intro style preset</label>
            <div className="flex flex-wrap gap-1.5">
              {Object.entries(introStyles).map(([key, info]) => {
                const active = introStyle === key
                return (
                  <button
                    key={key}
                    type="button"
                    onClick={() => setIntroStyle(key)}
                    className={`px-3 py-1.5 rounded-xl text-xs font-semibold transition ${
                      active ? 'bg-accent text-white shadow' : 'bg-panel border border-white/10 text-inkmuted hover:text-white'
                    }`}
                  >
                    {info.label}
                  </button>
                )
              })}
            </div>
          </div>
          <div>
            <label className="text-[11px] text-inkmuted block mb-1.5">
              Custom intro prompt (optional) — describe exactly how the opening shot should look
            </label>
            <textarea
              rows={2}
              value={introPrompt}
              onChange={(e) => setIntroPrompt(e.target.value)}
              placeholder="e.g. A stormy ocean at dawn, a 17th-century galleon sailing into a blood-red sunrise, title fading up in bold gold cinematic typography"
              className="w-full bg-panel border border-white/10 rounded-xl px-3 py-2 text-xs text-ink font-mono focus:outline-none focus:border-accent resize-none placeholder:text-inkmuted/60"
            />
          </div>
        </div>
        {/* Resolution + RunPod burst */}
        <div className="grid grid-cols-1 sm:grid-cols-2 gap-4 pt-2 border-t border-white/5">
          <div>
            <label className="text-xs font-semibold text-white">Render resolution</label>
            <select
              value={resolution}
              onChange={(e) => setResolution(e.target.value as RenderResolution)}
              className="w-full mt-1.5 bg-panel2 border border-white/10 rounded-xl px-3 py-2 text-xs text-white font-mono focus:outline-none focus:border-accent"
            >
              <option value="full">full 1024×576 (AiVidHub profile) · best quality · ~8 min/clip</option>
              <option value="preview">preview 768×512 · faster draft pass</option>
              <option value="draft">draft 512×320 · fastest concept pass</option>
            </select>
            <p className="text-[10px] text-inkmuted font-mono mt-1">Render preview first; rerender keeper scenes at full quality any time.</p>
          </div>
          <div>
            <label className="text-xs font-semibold text-white flex items-center gap-1.5">
              <Cloud className="w-3.5 h-3.5 text-sky-400" /> RunPod cloud burst
            </label>
            <label className="mt-2.5 flex items-start gap-2 text-xs text-ink cursor-pointer">
              <input
                type="checkbox"
                checked={runpodAll}
                onChange={(e) => setRunpodAll(e.target.checked)}
                disabled={!runpodReady}
                className="mt-0.5 rounded bg-panel2 border-white/20 text-sky-500 focus:ring-0 disabled:opacity-30"
              />
              <span>
                Send ALL scenes to RunPod (cloud renders in ~2–4 min each).
                {!runpodReady && <span className="block text-[10px] text-inkmuted font-mono mt-0.5">Add RunPod key + endpoint in Settings first.</span>}
              </span>
            </label>
          </div>
        </div>

        {/* Options */}
        <div className="pt-2 border-t border-white/5 flex flex-wrap items-center justify-between gap-3 text-xs">
          <label className="flex items-center gap-2 text-ink cursor-pointer">
            <input
              type="checkbox"
              checked={autoApprove}
              onChange={(e) => setAutoApprove(e.target.checked)}
              className="rounded bg-panel2 border-white/20 text-accent focus:ring-0"
            />
            Auto-approve script (skip the review gate)
          </label>
          <label className="flex items-center gap-2 text-ink cursor-pointer">
            <input
              type="checkbox"
              checked={autoApproveScenes}
              onChange={(e) => setAutoApproveScenes(e.target.checked)}
              className="rounded bg-panel2 border-white/20 text-accent focus:ring-0"
            />
            Auto-approve scenes for assembly (skip the scene review pause)
          </label>
          <label className="flex items-center gap-2 text-ink cursor-pointer">
            <input
              type="checkbox"
              checked={skipIntro}
              onChange={(e) => setSkipIntro(e.target.checked)}
              className="rounded bg-panel2 border-white/20 text-accent focus:ring-0"
            />
            Skip intro title card (start video immediately on scene 1)
          </label>
          <label className="flex items-center gap-2 text-ink cursor-pointer">
            <input
              type="checkbox"
              checked={format === 'shorts_only' ? true : generateShorts}
              disabled={format === 'shorts_only'}
              onChange={(e) => setGenerateShorts(e.target.checked)}
              className="rounded bg-panel2 border-white/20 text-accent focus:ring-0 disabled:opacity-40"
            />
            Include 6 vertical Shorts
            {format === 'shorts_only' && <span className="text-inkmuted font-mono text-[10px]">(required for shorts-only)</span>}
          </label>
          <span className="text-inkmuted font-mono text-[11px]">live ETA countdowns • crash-resumable</span>
        </div>

        {cfg?.mock_mode && (
          <div className="flex flex-col sm:flex-row items-start sm:items-center justify-between gap-3 p-4 rounded-2xl bg-amber-500/15 border border-amber-400/40 text-amber-200 text-xs">
            <div>
              <span className="font-extrabold tracking-wide uppercase text-amber-300">SIMULATION MODE ON</span>
              <p className="text-inkmuted text-[11px] mt-0.5">Videos render instantly as illustrated preview slides (no GPU). Turn OFF for real LTX 2.5 renders.</p>
            </div>
            <button
              type="button"
              onClick={async () => {
                try {
                  const c = await api.setMockMode(false)
                  setCfg(c)
                  toast('Simulation mode OFF — next videos will render with real AI', 'ok')
                } catch (e: any) {
                  toast('Could not update: ' + (e?.message || 'try again'), 'err')
                }
              }}
              className="px-3 py-1.5 rounded-xl font-bold bg-amber-400 text-black hover:bg-amber-300 whitespace-nowrap text-xs"
            >
              Turn OFF for real renders
            </button>
          </div>
        )}

        {error && <div className="text-sm text-red-300 bg-red-500/10 rounded-2xl p-3 border border-red-500/30">{error}</div>}

        <button
          type="submit"
          disabled={loading || !topic.trim()}
          className="w-full py-4 rounded-2xl font-extrabold text-base text-white tracking-wide transition shadow-xl bg-gradient-to-r from-accent via-fuchsia-600 to-indigo-600 hover:brightness-110 disabled:opacity-40 disabled:cursor-not-allowed flex items-center justify-center gap-2"
        >
          {loading ? (
            <>
              <Loader2 className="w-5 h-5 animate-spin" /> Starting your video factory…
            </>
          ) : (
            <>
              <Wand2 className="w-5 h-5" /> Generate Video
            </>
          )}
        </button>
      </form>
    </div>
  )
}
