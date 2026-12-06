import { useEffect, useRef, useState } from 'react'
import { Cloud, Save, Settings, Upload, X } from 'lucide-react'
import { api, mediaUrl } from '../api'
import { useToast } from './Toast'
import type { ConfigData, VoiceItem } from '../types'

// Bring-your-own-LLM presets. Every endpoint below is OpenAI-compatible, so
// any self-hosted server (LM Studio, vLLM, llama.cpp) works — paste the base URL.
const LLM_PRESETS = [
  { name: 'Local Ollama', base: 'http://127.0.0.1:11434/v1', model: 'qwen2.5:14b-instruct', key: 'ollama' },
  { name: 'OpenRouter', base: 'https://openrouter.ai/api/v1', model: 'google/gemini-2.5-flash', key: '' },
  { name: 'OpenAI', base: 'https://api.openai.com/v1', model: 'gpt-4o-mini', key: '' },
]

export default function SettingsModal({ open, onClose }: { open: boolean; onClose: () => void }) {
  const [cfg, setCfg] = useState<ConfigData | null>(null)
  const [voices, setVoices] = useState<VoiceItem[]>([])
  const [models, setModels] = useState<string[]>([])
  const [saving, setSaving] = useState(false)
  const [saved, setSaved] = useState(false)
  const [error, setError] = useState('')
  const wmFileRef = useRef<HTMLInputElement>(null)
  const { toast } = useToast()

  useEffect(() => {
    if (!open) return
    api.getConfig().then(setCfg).catch(() => {})
    api.voices().then(setVoices).catch(() => {})
    api.llmModels().then(setModels).catch(() => {})
  }, [open])

  if (!open || !cfg) return null

  function set<K extends keyof ConfigData>(key: K, value: ConfigData[K]) {
    setCfg((c) => (c ? { ...c, [key]: value } : c))
  }

  async function save() {
    setSaving(true)
    setError('')
    try {
      const updated = await api.saveConfig(cfg!)
      setCfg(updated)
      setSaved(true)
      toast('Settings saved', 'ok')
      setTimeout(() => setSaved(false), 2000)
    } catch (e: any) {
      const msg = e?.message || 'Save failed'
      setError(msg)
      toast('Save failed: ' + msg, 'err')
    } finally {
      setSaving(false)
    }
  }

  async function toggleMock(value: boolean) {
    set('mock_mode', value)
    setError('')
    try {
      const updated = await api.saveConfig({ ...cfg!, mock_mode: value })
      setCfg(updated)
      toast(
        value
          ? 'Simulation mode ON — fast mock renders for testing'
          : 'Simulation mode OFF — real renders on next video',
        'ok',
      )
    } catch (e: any) {
      const msg = e?.message || 'Failed to update'
      setError(msg)
      toast(msg, 'err')
    }
  }

  async function applyLlmPreset(p: (typeof LLM_PRESETS)[number]) {
    setError('')
    try {
      const updated = await api.saveConfig({
        ...cfg!,
        llm_api_base: p.base,
        llm_model: p.model,
        llm_api_key: p.key,
      })
      setCfg(updated)
      const ms = await api.llmModels().catch(() => [] as string[])
      setModels(ms)
      toast(`${p.name} preset applied — ${p.key ? 'ready' : 'paste your API key below'}`, 'ok')
    } catch (e: any) {
      const msg = e?.message || 'Preset failed'
      setError(msg)
      toast(msg, 'err')
    }
  }

  return (
    <div className="fixed inset-0 z-50 bg-black/70 backdrop-blur-sm flex items-center justify-center p-4">
      <div className="bg-panel rounded-3xl border border-white/10 max-w-2xl w-full max-h-[90vh] overflow-hidden flex flex-col shadow-2xl">
        <div className="p-5 border-b border-white/5 flex items-center justify-between">
          <div className="flex items-center gap-2">
            <Settings className="w-5 h-5 text-neon" />
            <h3 className="font-semibold text-white">Settings</h3>
            <span className="text-[11px] font-mono text-inkmuted">jimvids_config.json</span>
          </div>
          <button onClick={onClose} className="p-1 rounded text-inkmuted hover:text-white">
            <X className="w-4 h-4" />
          </button>
        </div>

        <div className="p-5 space-y-4 overflow-y-auto flex-1 text-xs">
          {/* Render engine */}
          <section className="space-y-2">
            <h4 className="font-mono text-inkmuted uppercase tracking-wider text-[11px]">Render Engine</h4>
            <div>
              <label className="text-inkmuted">Engine</label>
              <select
                value={cfg.render_engine || 'native_ltx'}
                onChange={(e) => set('render_engine', e.target.value as any)}
                className="w-full mt-1 bg-panel2 border border-white/10 rounded-lg px-3 py-2 text-white font-mono"
              >
                <option value="native_ltx">Native LTX 2.5 (verified installed & measured on this machine)</option>
                <option value="comfy">ComfyUI (custom workflow mode)</option>
                <option value="minimax_h3">MiniMax H3 — open weights, runs from 8 GB VRAM (ComfyUI 0.30+)</option>
              </select>
            </div>
            <div className="rounded-xl p-2.5 bg-panel2 border border-white/5 text-[11px] font-mono text-inkmuted space-y-1">
              <div>Measured speed on this 3090: <span className="text-neon font-bold">212.5 s/step</span> × 8 steps = <span className="text-white font-bold">~28.3 min</span> per 6-second clip.</div>
              <div>Countdown timers and ETAs across the app are calibrated from this measurement. Native renders now run with CPU offload (the AiVidHub winning setting), which can run significantly faster — your next render automatically recalibrates the estimate.</div>
            </div>
            <div>
              <label className="text-inkmuted font-mono">LTX-2.5 checkpoint tier</label>
              <select
                value={cfg.ltx_model_tier || '22b'}
                onChange={(e) => set('ltx_model_tier', e.target.value)}
                className="w-full mt-1 bg-panel2 border border-white/10 rounded-lg px-3 py-2 text-white font-mono text-xs focus:outline-none focus:border-neon"
              >
                <option value="22b">22B distilled (original BF16 — verified working)</option>
                <option value="22b_w4a8">22B W4A8 fast (INT8 quantized — ~1.95× speedup)</option>
              </select>
              <span className="text-[10px] text-inkmuted font-mono block mt-1">Both are LTX 2.5. Install the fast one anytime: scripts\install_ltx25_w4a8.ps1</span>
            </div>
            {cfg.render_engine === 'comfy' && (
              <div>
                <label className="text-inkmuted">ComfyUI Server URL</label>
                <input
                  value={cfg.comfyui_url}
                  onChange={(e) => set('comfyui_url', e.target.value)}
                  className="w-full mt-1 bg-panel2 border border-white/10 rounded-lg px-3 py-2 text-white font-mono"
                />
              </div>
            )}
            {cfg.render_engine === 'minimax_h3' && (
              <div className="rounded-xl p-3 bg-panel2 border border-white/5 space-y-2">
                <div>
                  <label className="text-inkmuted">ComfyUI Server URL</label>
                  <input
                    value={cfg.comfyui_url}
                    onChange={(e) => set('comfyui_url', e.target.value)}
                    className="w-full mt-1 bg-panel2 border border-white/10 rounded-lg px-3 py-2 text-white font-mono"
                  />
                </div>
                <div className="grid grid-cols-2 gap-3">
                  <div>
                    <label className="text-inkmuted">Diffusion model (models/diffusion_models)</label>
                    <input
                      value={cfg.h3_unet || ''}
                      onChange={(e) => set('h3_unet', e.target.value)}
                      className="w-full mt-1 bg-panel2 border border-white/10 rounded-lg px-3 py-2 text-white font-mono text-[11px]"
                    />
                  </div>
                  <div>
                    <label className="text-inkmuted">Text encoder (models/text_encoders)</label>
                    <input
                      value={cfg.h3_clip || ''}
                      onChange={(e) => set('h3_clip', e.target.value)}
                      className="w-full mt-1 bg-panel2 border border-white/10 rounded-lg px-3 py-2 text-white font-mono text-[11px]"
                    />
                  </div>
                </div>
                <label className="flex items-center gap-2 text-inkmuted">
                  <input
                    type="checkbox"
                    checked={!!cfg.h3_turbo}
                    onChange={(e) => set('h3_turbo', e.target.checked)}
                    className="accent-neon"
                  />
                  Turbo mode — 8-step LoRA, about 2.5x faster (needs the minimax_h3_fl2v_turbo_8step LoRA)
                </label>
                <div>
                  <label className="text-inkmuted">H3 clip soundtrack</label>
                  <select
                    value={cfg.h3_audio || 'muted'}
                    onChange={(e) => set('h3_audio', e.target.value)}
                    className="w-full mt-1 bg-panel2 border border-white/10 rounded-lg px-3 py-2 text-white font-mono text-xs"
                  >
                    <option value="muted">muted — narration only (identical to the LTX pipeline)</option>
                    <option value="ambience">ambience — mix clip sound under narration at -12 dB</option>
                  </select>
                </div>
                <p className="text-[11px] text-inkmuted leading-relaxed">
                  8 GB VRAM: works with the w6a8 / fp8_scaled weights plus system-RAM offload (slower).
                  12-16 GB: int8_convrot build. 24 GB+: headroom for turbo mode and bigger resolutions.
                  Models: huggingface.co/Comfy-Org/MiniMax-H3. H3 clips include native stereo audio.
                </p>
              </div>
            )}
          </section>

          {/* RunPod cloud burst */}
          <section className="space-y-2">
            <h4 className="font-mono text-inkmuted uppercase tracking-wider text-[11px] flex items-center gap-1.5">
              <Cloud className="w-3.5 h-3.5 text-sky-400" /> RunPod cloud burst (optional)
            </h4>
            <p className="text-[11px] text-inkmuted">
              Sends scene renders to a RunPod serverless ComfyUI endpoint — cloud clips render in ~2–4 min each. You can pick Local or RunPod per scene, or flip a master switch to send all scenes.
            </p>
            <div className="grid grid-cols-2 gap-3">
              <div>
                <label className="text-inkmuted">API key {cfg.runpod_api_key_masked && `(${cfg.runpod_api_key_masked})`}</label>
                <input
                  type="password"
                  placeholder={cfg.runpod_api_key ? '••••••••' : 'paste rpa_… key'}
                  onChange={(e) => set('runpod_api_key', e.target.value)}
                  className="w-full mt-1 bg-panel2 border border-white/10 rounded-lg px-3 py-2 text-white font-mono"
                />
              </div>
              <div>
                <label className="text-inkmuted">Endpoint ID</label>
                <input
                  value={cfg.runpod_endpoint_id || ''}
                  onChange={(e) => set('runpod_endpoint_id', e.target.value)}
                  placeholder="e.g. abc123def456"
                  className="w-full mt-1 bg-panel2 border border-white/10 rounded-lg px-3 py-2 text-white font-mono"
                />
              </div>
            </div>
            <div>
              <label className="text-inkmuted">Worker type</label>
              <select
                value={cfg.runpod_worker_type || 'auto'}
                onChange={(e) => set('runpod_worker_type', e.target.value)}
                className="w-full mt-1 bg-panel2 border border-white/10 rounded-lg px-3 py-2 text-white font-mono text-xs"
              >
                <option value="auto">auto — workflow first, retries prompt on worker error</option>
                <option value="prompt">LTX-2 worker (prompt-based, e.g. 199-biotechnologies)</option>
                <option value="workflow">ComfyUI worker (workflow-based, official runpod/worker-comfyui)</option>
              </select>
            </div>
          </section>

          {/* LLM — local or bring-your-own-key */}
          <section className="space-y-2">
            <h4 className="font-mono text-inkmuted uppercase tracking-wider text-[11px]">LLM (scripts) — local or bring your own key</h4>
            <div className="flex flex-wrap gap-2">
              {LLM_PRESETS.map((p) => (
                <button
                  key={p.name}
                  onClick={() => applyLlmPreset(p)}
                  className={`text-xs px-3 py-1.5 rounded-lg border transition-colors ${
                    cfg.llm_api_base === p.base
                      ? 'border-neon/60 bg-neon/10 text-white'
                      : 'border-white/10 text-inkmuted hover:text-white hover:border-white/25'
                  }`}
                >
                  {p.name}
                </button>
              ))}
            </div>
            <div>
              <label className="text-inkmuted">OpenAI-compatible API base</label>
              <input
                value={cfg.llm_api_base}
                onChange={(e) => set('llm_api_base', e.target.value)}
                placeholder="http://127.0.0.1:11434/v1 or https://openrouter.ai/api/v1"
                className="w-full mt-1 bg-panel2 border border-white/10 rounded-lg px-3 py-2 text-white font-mono"
              />
            </div>
            <div className="grid grid-cols-2 gap-3">
              <div>
                <label className="text-inkmuted">API key {cfg.llm_api_key_masked ? `(${cfg.llm_api_key_masked})` : ''}</label>
                <input
                  type="password"
                  onChange={(e) => set('llm_api_key', e.target.value)}
                  placeholder={cfg.llm_api_key ? '••••••••' : 'sk-or-… / your own key'}
                  className="w-full mt-1 bg-panel2 border border-white/10 rounded-lg px-3 py-2 text-white font-mono"
                />
              </div>
              <div>
                <label className="text-inkmuted">Model name</label>
                <input
                  value={cfg.llm_model}
                  onChange={(e) => set('llm_model', e.target.value)}
                  className="w-full mt-1 bg-panel2 border border-white/10 rounded-lg px-3 py-2 text-white font-mono"
                />
              </div>
            </div>
            <div>
              <label className="text-inkmuted">Models at this endpoint (pick)</label>
              <select
                value={models.includes(cfg.llm_model) ? cfg.llm_model : ''}
                onChange={(e) => {
                  const m = e.target.value
                  if (!m) return
                  set('llm_model', m)
                  api.saveConfig({ ...cfg, llm_model: m })
                    .then((cc) => { setCfg(cc); toast('LLM model saved', 'ok') })
                    .catch((err) => toast('Save failed: ' + (err?.message || ''), 'err'))
                }}
                className="w-full mt-1 bg-panel2 border border-white/10 rounded-lg px-3 py-2 text-white font-mono text-xs"
              >
                <option value="">{models.length ? 'choose a model…' : 'no endpoint reachable'}</option>
                {models.map((m) => (
                  <option key={m} value={m}>
                    {m}
                  </option>
                ))}
              </select>
            </div>
            <p className="text-[11px] text-inkmuted leading-relaxed">
              Any OpenAI-compatible endpoint works: local Ollama / LM Studio / vLLM, or a cloud key you own
              (OpenRouter, OpenAI, …). Your key stays on this machine in <span className="font-mono">jimvids_config.json</span> and <span className="font-mono">.env</span> — it is only ever sent to the endpoint above.
            </p>
          </section>

          {/* ElevenLabs */}
          <section className="space-y-2">
            <h4 className="font-mono text-inkmuted uppercase tracking-wider text-[11px]">ElevenLabs</h4>
            <div>
              <label className="text-inkmuted">API Key {cfg.elevenlabs_api_key_masked && `(${cfg.elevenlabs_api_key_masked})`}</label>
              <input
                type="password"
                placeholder={cfg.elevenlabs_api_key ? '••••••••' : 'paste xi-api-key'}
                onChange={(e) => set('elevenlabs_api_key', e.target.value)}
                className="w-full mt-1 bg-panel2 border border-white/10 rounded-lg px-3 py-2 text-white font-mono"
              />
            </div>
            <div>
              <label className="text-inkmuted">Default voice (female recommended)</label>
              <select
                value={cfg.elevenlabs_voice_id}
                onChange={(e) => set('elevenlabs_voice_id', e.target.value)}
                className="w-full mt-1 bg-panel2 border border-white/10 rounded-lg px-3 py-2 text-white font-mono"
              >
                {voices.map((v) => (
                  <option key={v.voice_id} value={v.voice_id}>
                    {v.name} {v.recommended_female ? '★ female' : ''} ({v.voice_id})
                  </option>
                ))}
              </select>
            </div>
          </section>

          {/* Pipeline constraints */}
          <section className="space-y-2">
            <h4 className="font-mono text-inkmuted uppercase tracking-wider text-[11px]">Pipeline Constraints</h4>
            <div className="grid grid-cols-2 gap-3">
              <div>
                <label className="text-inkmuted">Max clip length: {cfg.max_clip_seconds}s (enforced rule)</label>
                <input
                  type="range"
                  min={6}
                  max={12}
                  step={0.5}
                  value={cfg.max_clip_seconds}
                  onChange={(e) => set('max_clip_seconds', parseFloat(e.target.value))}
                  className="w-full mt-2"
                />
              </div>
              <div>
                <label className="text-inkmuted">Target scene speech: {cfg.target_scene_speech_seconds}s</label>
                <input
                  type="range"
                  min={6}
                  max={11}
                  step={0.5}
                  value={cfg.target_scene_speech_seconds}
                  onChange={(e) => set('target_scene_speech_seconds', parseFloat(e.target.value))}
                  className="w-full mt-2"
                />
              </div>
            </div>
            <div className="grid grid-cols-2 gap-3">
              <div>
                <label className="text-inkmuted">Music duck level: {cfg.music_duck_db} dB</label>
                <input
                  type="range"
                  min={-36}
                  max={-12}
                  step={1}
                  value={cfg.music_duck_db}
                  onChange={(e) => set('music_duck_db', parseInt(e.target.value))}
                  className="w-full mt-2"
                />
              </div>
              <div>
                <label className="text-inkmuted">VRAM headroom guard: {cfg.vram_headroom_gb} GB</label>
                <input
                  type="range"
                  min={2}
                  max={10}
                  step={0.5}
                  value={cfg.vram_headroom_gb}
                  onChange={(e) => set('vram_headroom_gb', parseFloat(e.target.value))}
                  className="w-full mt-2"
                />
              </div>
            </div>
          </section>

          {/* Authentication */}
          <section className="space-y-2">
            <h4 className="font-mono text-inkmuted uppercase tracking-wider text-[11px]">Private instance sign-in</h4>
            <label className="flex items-center gap-2 cursor-pointer">
              <input
                type="checkbox"
                checked={cfg.auth_required ?? true}
                onChange={(e) => set('auth_required', e.target.checked)}
                className="w-4 h-4 accent-accent"
              />
              <span className="text-white font-medium">Require sign-in</span>
              <span className="text-inkmuted font-mono text-[11px]">
                (recommended on for any remote access via app.jimvids.com)
              </span>
            </label>
            <p className="text-[11px] text-inkmuted font-mono">
              Username <code>admin</code> — default password stored in <code>auth_credentials.json</code> on the server. Change it anytime from your account menu.
            </p>
          </section>

          {/* Default workflow */}
          <section className="space-y-2">
            <h4 className="font-mono text-inkmuted uppercase tracking-wider text-[11px]">Default Workflow</h4>
            <label className="flex items-center gap-2 cursor-pointer">
              <input
                type="checkbox"
                checked={cfg.auto_approve_scenes ?? false}
                onChange={(e) => set('auto_approve_scenes', e.target.checked)}
                className="w-4 h-4 accent-accent"
              />
              <span className="text-white font-medium">Auto-approve scenes by default</span>
              <span className="text-inkmuted font-mono text-[11px]">
                (skip the scene-review pause and stitch everything automatically)
              </span>
            </label>
            <label className="flex items-center gap-2 cursor-pointer">
              <input
                type="checkbox"
                checked={cfg.generate_shorts ?? true}
                onChange={(e) => set('generate_shorts', e.target.checked)}
                className="w-4 h-4 accent-accent"
              />
              <span className="text-white font-medium">Generate vertical Shorts by default</span>
              <span className="text-inkmuted font-mono text-[11px]">
                (6 Shorts per long-form video — uncheck to produce only the long video)
              </span>
            </label>
            <label className="flex items-center gap-2 cursor-pointer">
              <input
                type="checkbox"
                checked={cfg.skip_intro_card ?? false}
                onChange={(e) => set('skip_intro_card', e.target.checked)}
                className="w-4 h-4 accent-accent"
              />
              <span className="text-white font-medium">Skip intro title card by default</span>
              <span className="text-inkmuted font-mono text-[11px]">
                (start videos immediately on scene 1 — no 5-second intro)
              </span>
            </label>
            <label className="block text-xs space-y-1 pt-1">
              <span className="text-inkmuted font-mono">Intro title-card duration</span>
              <div className="flex items-center gap-2">
                <input
                  type="number"
                  min="1"
                  max="10"
                  step="0.5"
                  value={cfg.intro_card_duration ?? 5}
                  onChange={(e) => set('intro_card_duration', parseFloat(e.target.value) || 5)}
                  className="w-24 bg-panel2 border border-white/10 rounded-lg px-3 py-1.5 text-white font-mono text-xs focus:outline-none focus:border-neon"
                />
                <span className="text-inkmuted font-mono text-[11px]">seconds (ignored if intro card is skipped)</span>
              </div>
            </label>
          </section>

          {/* Direct AI images (slideshows without ComfyUI) */}
          <section className="space-y-3">
            <div className="flex items-center justify-between">
              <h4 className="font-mono text-inkmuted uppercase tracking-wider text-[11px]">Direct AI Images (no ComfyUI)</h4>
              <span className="text-[10px] font-mono text-cyan-400">slideshows · title cards · thumbnails</span>
            </div>
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 text-xs">
              <label className="block space-y-1">
                <span className="text-inkmuted font-mono">Image engine</span>
                <select
                  value={cfg.image_engine || 'direct'}
                  onChange={(e) => set('image_engine', e.target.value)}
                  className="w-full bg-panel2 border border-white/10 rounded-lg px-3 py-2 text-white font-mono text-xs focus:outline-none focus:border-neon"
                >
                  <option value="direct">Direct AI (FLUX/SDXL, no ComfyUI)</option>
                  <option value="comfyui">ComfyUI (FLUX workflow)</option>
                  <option value="gradient">Gradient cards only</option>
                </select>
              </label>
              <label className="block space-y-1">
                <span className="text-inkmuted font-mono">Image model</span>
                <select
                  value={cfg.image_model || 'flux-schnell'}
                  onChange={(e) => set('image_model', e.target.value)}
                  className="w-full bg-panel2 border border-white/10 rounded-lg px-3 py-2 text-white font-mono text-xs focus:outline-none focus:border-neon"
                >
                  <option value="flux-schnell">FLUX.1-schnell (4-step, fastest quality)</option>
                  <option value="juggernaut-xl">Juggernaut XL Ragnarok (SDXL, realistic humans &amp; skin)</option>
                  <option value="cyberrealistic-pony">CyberRealistic Pony V14.1 (SDXL + adult LoRA ecosystem)</option>
                  <option value="realvisxl">RealVisXL V5 (SDXL photoreal baseline)</option>
                  <option value="z-image-turbo">Z-Image Turbo 6B (Apache-2.0, ultra fast)</option>
                  <option value="sdxl-turbo">SDXL Turbo (1-step, ultra-fast)</option>
                  <option value="sdxl-base">SDXL Base (25-step, classic)</option>
                </select>
              </label>
            </div>
            <label className="block space-y-1 text-xs">
              <span className="text-inkmuted font-mono">Image engine Python (optional)</span>
              <input
                type="text"
                placeholder="auto-detect (JimVids venv → Native-LTX Python)"
                value={cfg.image_engine_python || ''}
                onChange={(e) => set('image_engine_python', e.target.value)}
                className="w-full bg-panel2 border border-white/10 rounded-lg px-3 py-1.5 text-white font-mono text-xs focus:outline-none focus:border-neon"
              />
              <span className="text-[10px] text-inkmuted font-mono block">Point to a Python with torch+diffusers installed (leave blank to auto-detect)</span>
            </label>
            <p className="text-[11px] text-inkmuted font-mono">
              First FLUX generation downloads the model (~12 GB) once; after that ~6 s per image. SDXL checkpoints (Juggernaut XL, CyberRealistic Pony, RealVisXL) work offline once downloaded with scripts\install_sdxl_models.ps1. Z-Image Turbo installs with scripts\install_zimage.ps1.
            </p>
          </section>
          {/* Wan 2.2 video testbed */}
          <section className="space-y-3">
            <div className="flex items-center justify-between">
              <h4 className="font-mono text-inkmuted uppercase tracking-wider text-[11px]">Wan 2.2 Video (testbed)</h4>
              <span className="text-[10px] font-mono text-fuchsia-400">WanGP browser UI</span>
            </div>
            <p className="text-[11px] text-inkmuted font-mono">
              The community's top video upgrade. Install with <code>scripts\install_wan.ps1</code>, then launch <code>start_wangp.bat</code> to open the browser test UI at http://127.0.0.1:7860. Drop in any still image from the new SDXL models to render your first Wan clip.
            </p>
          </section>

          {/* Community stack install cheat sheet */}
          <section className="space-y-3">
            <h4 className="font-mono text-inkmuted uppercase tracking-wider text-[11px]">One-click installers (PowerShell)</h4>
            <div className="rounded-2xl p-3 bg-panel2 border border-white/5 space-y-1 font-mono text-[11px]">
              <div><span className="text-neon">scripts\install_sdxl_models.ps1</span> — Juggernaut XL + CyberRealistic Pony + RealVisXL (~17 GB)</div>
              <div><span className="text-neon">scripts\install_wan.ps1</span> — WanGP + Wan 2.2 5B (~15 GB)</div>
              <div><span className="text-neon">scripts\install_zimage.ps1</span> — Z-Image Turbo 6B (~12 GB)</div>
              <div><span className="text-neon">scripts\install_ltx25_w4a8.ps1</span> — LTX-2.5 W4A8 fast (~13 GB)</div>
              <div className="text-white pt-1">Or all-in-one: <span className="text-accent font-bold">scripts\install_all.ps1</span> (menu, ~56 GB total, all downloads resume)</div>
            </div>
          </section>

          {/* FaceFusion lip-sync */}
          <section className="space-y-3">
            <div className="flex items-center justify-between">
              <h4 className="font-mono text-inkmuted uppercase tracking-wider text-[11px]">FaceFusion Lip-Sync (Concert mode)</h4>
              <span className="text-[10px] font-mono text-cyan-400">performer lip-sync for music videos</span>
            </div>
            <div className="space-y-2 text-xs">
              <label className="block space-y-1">
                <span className="text-inkmuted font-mono">FaceFusion runtime folder</span>
                <input
                  type="text"
                  placeholder="D:\AiVidHub-LTX25-verify\FaceFusion
untime"
                  value={cfg.facefusion_runtime || ''}
                  onChange={(e) => set('facefusion_runtime', e.target.value)}
                  className="w-full bg-panel2 border border-white/10 rounded-lg px-3 py-1.5 text-white font-mono text-xs focus:outline-none focus:border-neon"
                />
              </label>
              <label className="block space-y-1">
                <span className="text-inkmuted font-mono">FaceFusion Python (optional)</span>
                <input
                  type="text"
                  placeholder="auto-detected next to facefusion.py"
                  value={cfg.facefusion_python || ''}
                  onChange={(e) => set('facefusion_python', e.target.value)}
                  className="w-full bg-panel2 border border-white/10 rounded-lg px-3 py-1.5 text-white font-mono text-xs focus:outline-none focus:border-neon"
                />
              </label>
            </div>
            <p className="text-[11px] text-inkmuted font-mono">
              To install: <code>powershell -ExecutionPolicy Bypass -File scripts\install_facefusion.ps1</code>
            </p>
          </section>
          {/* Video AI model tier */}
          <section className="space-y-3">
            <h4 className="font-mono text-inkmuted uppercase tracking-wider text-[11px]">Video AI Model Tier</h4>
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 text-xs">
              <label className="block space-y-1">
                <span className="text-inkmuted font-mono">Model</span>
                <select
                  value={cfg.video_model_tier || '22b'}
                  onChange={(e) => set('video_model_tier', e.target.value)}
                  className="w-full bg-panel2 border border-white/10 rounded-lg px-3 py-2 text-white font-mono text-xs focus:outline-none focus:border-neon"
                >
                  <option value="22b">22B — LTX 2.5 distilled (installed, best quality)</option>
                  <option value="distilled-lora">Distilled + LoRA (faster motion)</option>
                  <option value="2b">2B basic (draft speed, lowest quality)</option>
                  <option value="wan22">Wan2.2 (via ComfyUI)</option>
                </select>
              </label>
            </div>
            <p className="text-[11px] text-inkmuted font-mono">
              Your 22B native LTX 2.5 is the verified tier on this machine. Other tiers switch checkpoints when installed.
            </p>
          </section>
          {/* Personal watermark overlay */}
          <section className="space-y-3">
            <h4 className="font-mono text-inkmuted uppercase tracking-wider text-[11px]">Personal watermark (bottom-right)</h4>
            <div className="bg-panel2 rounded-xl border border-white/5 p-3 space-y-3">
              <label className="flex items-center justify-between cursor-pointer">
                <div>
                  <div className="text-sm font-medium text-white">Show my photo &amp; contact info on videos</div>
                  <p className="text-[11px] text-inkmuted font-mono">TV-lower-third style pill in the bottom-right corner during playback</p>
                </div>
                <input
                  type="checkbox"
                  checked={cfg.watermark?.enabled ?? false}
                  onChange={(e) => set('watermark' as any, { ...(cfg.watermark || {}), enabled: e.target.checked })}
                  className="w-4 h-4 accent-accent"
                />
              </label>
              <div className="flex items-center gap-3">
                <div className="w-16 h-16 rounded-full overflow-hidden bg-black/60 border border-white/10 shrink-0 flex items-center justify-center">
                  {cfg.watermark?.photo_path ? (
                    <img src={mediaUrl(cfg.watermark.photo_path)} alt="watermark photo" className="w-full h-full object-cover" />
                  ) : (
                    <span className="text-[10px] text-inkmuted font-mono">photo</span>
                  )}
                </div>
                <button
                  type="button"
                  onClick={() => wmFileRef.current?.click()}
                  className="px-3 py-1.5 rounded-lg border border-white/10 hover:border-white/20 text-ink text-xs font-mono flex items-center gap-1.5 hover:text-white"
                >
                  <Upload className="w-3.5 h-3.5" /> Upload photo
                </button>
                <input
                  ref={wmFileRef}
                  type="file"
                  accept="image/*"
                  onChange={async (e) => {
                    const f = e.target.files?.[0]
                    if (!f) return
                    try {
                      const r = await api.uploadWatermarkPhoto(f)
                      set('watermark' as any, { ...(cfg.watermark || {}), photo_path: r.photo_path })
                      toast('Photo uploaded', 'ok')
                    } catch (err: any) {
                      toast(err.message || 'Upload failed', 'err')
                    }
                  }}
                  className="hidden"
                />
              </div>
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-2 text-xs font-mono">
                <input
                  placeholder="Your name"
                  value={cfg.watermark?.name || ''}
                  onChange={(e) => set('watermark' as any, { ...(cfg.watermark || {}), name: e.target.value })}
                  className="bg-panel border border-white/10 rounded-lg p-2 text-ink focus:border-neon focus:outline-none"
                />
                <input
                  placeholder="Title line (e.g. Creator &amp; Host)"
                  value={cfg.watermark?.title_line || ''}
                  onChange={(e) => set('watermark' as any, { ...(cfg.watermark || {}), title_line: e.target.value })}
                  className="bg-panel border border-white/10 rounded-lg p-2 text-ink focus:border-neon focus:outline-none"
                />
              </div>
              <input
                placeholder="Contact line (e.g. @jimvids · jimvids.com)"
                value={cfg.watermark?.contact || ''}
                onChange={(e) => set('watermark' as any, { ...(cfg.watermark || {}), contact: e.target.value })}
                className="w-full bg-panel border border-white/10 rounded-lg p-2 text-ink text-xs font-mono focus:border-neon focus:outline-none"
              />
            </div>
          </section>

          {/* Reusable affiliate / promo block */}
          <section className="space-y-2">
            <h4 className="font-mono text-inkmuted uppercase tracking-wider text-[11px]">Affiliate / promo description block</h4>
            <textarea
              rows={3}
              placeholder="These paragraphs are automatically appended to every video description (affiliate links, socials, disclaimer)…"
              value={cfg.affiliate_block || ''}
              onChange={(e) => set('affiliate_block' as any, e.target.value)}
              className="w-full bg-panel border border-white/10 rounded-lg p-2 text-ink text-xs font-mono focus:border-neon focus:outline-none"
            />
          </section>

          {/* Sound effects */}
          <section className="space-y-2">
            <h4 className="font-mono text-inkmuted uppercase tracking-wider text-[11px]">Audio polish</h4>
            <label className="flex items-center justify-between cursor-pointer">
              <div>
                <div className="text-sm font-medium text-white">Scene-transition sound effects</div>
                <p className="text-[11px] text-inkmuted font-mono">Subtle whoosh mixed under cuts between scenes</p>
              </div>
              <input
                type="checkbox"
                checked={cfg.sfx_enabled ?? true}
                onChange={(e) => set('sfx_enabled' as any, e.target.checked)}
                className="w-4 h-4 accent-accent"
              />
            </label>
          </section>

          {/* Testing */}
          <section className="space-y-2">
            <h4 className="font-mono text-inkmuted uppercase tracking-wider text-[11px]">Testing &amp; Simulation</h4>
            <div className={`rounded-xl p-3 border flex flex-col sm:flex-row sm:items-center justify-between gap-3 ${cfg.mock_mode ? 'bg-amber-500/10 border-amber-500/30' : 'bg-panel2 border-white/5'}`}>
              <div>
                <div className="flex items-center gap-2">
                  <span className={`w-2 h-2 rounded-full ${cfg.mock_mode ? 'bg-amber-400 animate-pulse' : 'bg-emerald-400'}`} />
                  <span className="text-white font-medium">
                    {cfg.mock_mode ? 'Simulation mode is ON' : 'Simulation mode is OFF'}
                  </span>
                </div>
                <p className="text-[11px] text-inkmuted mt-1">
                  {cfg.mock_mode
                    ? 'Videos render fast mock placeholders without using your GPU — good for testing the pipeline.'
                    : 'Videos render with real AI (LTX + ElevenLabs + Qwen) on your machine.'}
                </p>
              </div>
              <div className="flex items-center gap-2 self-start sm:self-auto shrink-0">
                {cfg.mock_mode ? (
                  <button
                    type="button"
                    onClick={() => toggleMock(false)}
                    className="px-3.5 py-2 rounded-xl bg-amber-500 hover:bg-amber-400 text-black font-bold text-xs"
                  >
                    Turn OFF (real renders)
                  </button>
                ) : (
                  <button
                    type="button"
                    onClick={() => toggleMock(true)}
                    className="px-3 py-1.5 rounded-xl border border-white/10 hover:border-white/20 text-inkmuted hover:text-white text-[11px]"
                  >
                    Turn ON for testing
                  </button>
                )}
              </div>
            </div>
            <label className="flex items-center gap-2 cursor-pointer pt-1">
              <input
                type="checkbox"
                checked={cfg.mock_mode}
                onChange={(e) => toggleMock(e.target.checked)}
                className="w-4 h-4 accent-accent"
              />
              <span className="text-inkmuted font-mono text-[11px]">
                also toggled by the checkbox (updates immediately without clicking Save)
              </span>
            </label>
          </section>
        </div>

        <div className="p-4 border-t border-white/5 flex items-center justify-between">
          <div className="flex items-center gap-3">
            {saved && <span className="text-xs text-emerald-300 font-mono">Saved!</span>}
            {error && <span className="text-xs text-rose-400 font-mono max-w-xs truncate">{error}</span>}
          </div>
          <div className="flex items-center gap-2">
            <button onClick={onClose} className="px-3 py-1.5 rounded-lg text-xs text-inkmuted hover:text-white">
              Close
            </button>
            <button
              onClick={save}
              disabled={saving}
              className="px-4 py-2 rounded-lg bg-accent hover:bg-accent-hot text-white text-xs font-bold glow-red flex items-center gap-1.5"
            >
              <Save className="w-3.5 h-3.5" /> {saving ? 'Saving…' : 'Save'}
            </button>
          </div>
        </div>
      </div>
    </div>
  )
}
