import { useEffect, useState } from 'react'
import { Check, Palette, Plus, Sparkles, Trash2 } from 'lucide-react'
import { api, mediaUrl } from '../api'
import type { StylePreset } from '../types'

const BLANK: StylePreset = {
  id: '',
  name: '',
  description: '',
  character_prompt: '',
  visual_style_suffix: '',
  motion_prompt: '',
  character_anchor_path: null,
  ltx_steps: 25,
  ltx_cfg: 3.0,
  music_track: null,
  created_at: new Date().toISOString(),
}

export default function PresetsManager({ onSelect }: { onSelect?: (id: string) => void }) {
  const [presets, setPresets] = useState<StylePreset[]>([])
  const [editing, setEditing] = useState<StylePreset | null>(null)
  const [saved, setSaved] = useState(false)

  function load() {
    api.listPresets().then(setPresets).catch(() => {})
  }

  useEffect(load, [])

  async function save() {
    if (!editing || !editing.name.trim()) return
    const id = editing.id || editing.name.toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/(^-|-$)/g, '')
    const full = { ...editing, id }
    await api.savePreset(full)
    setEditing(null)
    setSaved(true)
    setTimeout(() => setSaved(false), 1800)
    load()
  }

  async function del(id: string) {
    if (!confirm(`Delete preset "${id}"?`)) return
    await api.deletePreset(id)
    load()
  }

  return (
    <div className="bg-panel rounded-2xl p-5 border border-white/5 space-y-4">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
        <div>
          <div className="flex items-center gap-2">
            <Palette className="w-5 h-5 text-neon" />
            <h3 className="font-semibold text-white">Style & Character Presets</h3>
            <span className="text-xs font-mono px-2 py-0.5 rounded bg-white/5 text-inkmuted">
              {presets.length} presets
            </span>
          </div>
          <p className="text-xs text-inkmuted mt-0.5">
            Presets lock your visual aesthetic, character prompt, motion, and anchor image across multiple videos.
          </p>
        </div>
        <button
          onClick={() => setEditing({ ...BLANK })}
          className="px-3.5 py-1.5 rounded-lg bg-accent hover:bg-accent-hot text-white text-xs font-bold glow-red flex items-center gap-1.5 self-start sm:self-auto"
        >
          <Plus className="w-3.5 h-3.5" /> New Preset
        </button>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-3">
        {presets.map((p) => (
          <div
            key={p.id}
            className="rounded-2xl bg-panel2 border border-white/5 p-3.5 space-y-2 flex flex-col justify-between hover:border-white/10 transition"
          >
            <div className="space-y-1.5 text-xs">
              <div className="flex items-center justify-between">
                <span className="font-bold text-white text-sm">{p.name}</span>
                <span className="text-[10px] font-mono text-neon">LTX steps: {p.ltx_steps}</span>
              </div>
              <p className="text-inkmuted line-clamp-2 text-[11px]">{p.description || '—'}</p>
              {p.character_anchor_path && (
                <div className="aspect-video rounded-lg overflow-hidden bg-black mt-2">
                  <img src={mediaUrl(p.character_anchor_path)} className="w-full h-full object-cover" alt="anchor" />
                </div>
              )}
            </div>
            <div className="pt-2 border-t border-white/5 flex items-center justify-between text-xs">
              <button
                onClick={() => setEditing({ ...p })}
                className="px-2.5 py-1 rounded-lg bg-white/5 hover:bg-white/10 text-white font-medium"
              >
                Edit
              </button>
              <div className="flex items-center gap-2">
                {onSelect && (
                  <button
                    onClick={() => onSelect(p.id)}
                    className="px-2.5 py-1 rounded-lg bg-neon/15 text-neon font-semibold text-[11px]"
                  >
                    Use
                  </button>
                )}
                <button onClick={() => del(p.id)} className="text-inkmuted hover:text-red-400 p-1">
                  <Trash2 className="w-3.5 h-3.5" />
                </button>
              </div>
            </div>
          </div>
        ))}
      </div>

      {editing && (
        <div className="rounded-2xl bg-panel2 border border-neon/30 p-4 space-y-3 text-xs">
          <div className="flex items-center justify-between font-mono">
            <span className="text-neon font-bold text-sm">{editing.name || 'New Preset'}</span>
            <button onClick={() => setEditing(null)} className="text-inkmuted hover:text-white">
              ✕
            </button>
          </div>
          <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
            <div>
              <label className="text-inkmuted">Name</label>
              <input
                value={editing.name}
                onChange={(e) => setEditing({ ...editing, name: e.target.value })}
                className="w-full mt-1 bg-panel border border-white/10 rounded-lg p-2 text-white"
              />
            </div>
            <div>
              <label className="text-inkmuted">Description</label>
              <input
                value={editing.description || ''}
                onChange={(e) => setEditing({ ...editing, description: e.target.value })}
                className="w-full mt-1 bg-panel border border-white/10 rounded-lg p-2 text-white"
              />
            </div>
          </div>
          <div>
            <label className="text-inkmuted">Character prompt (for anchor generation)</label>
            <textarea
              rows={2}
              value={editing.character_prompt || ''}
              onChange={(e) => setEditing({ ...editing, character_prompt: e.target.value })}
              className="w-full mt-1 bg-panel border border-white/10 rounded-lg p-2 text-white font-mono"
            />
          </div>
          <div>
            <label className="text-inkmuted">Visual style suffix (appended to every scene prompt)</label>
            <textarea
              rows={2}
              value={editing.visual_style_suffix || ''}
              onChange={(e) => setEditing({ ...editing, visual_style_suffix: e.target.value })}
              className="w-full mt-1 bg-panel border border-white/10 rounded-lg p-2 text-white font-mono"
            />
          </div>
          <div>
            <label className="text-inkmuted">Motion prompt</label>
            <input
              value={editing.motion_prompt || ''}
              onChange={(e) => setEditing({ ...editing, motion_prompt: e.target.value })}
              className="w-full mt-1 bg-panel border border-white/10 rounded-lg p-2 text-white font-mono"
            />
          </div>
          <div className="grid grid-cols-2 md:grid-cols-4 gap-3 font-mono">
            <div>
              <label className="text-inkmuted">LTX steps</label>
              <input
                type="number"
                value={editing.ltx_steps}
                onChange={(e) => setEditing({ ...editing, ltx_steps: parseInt(e.target.value) || 25 })}
                className="w-full mt-1 bg-panel border border-white/10 rounded-lg p-2 text-white"
              />
            </div>
            <div>
              <label className="text-inkmuted">CFG</label>
              <input
                type="number"
                step="0.1"
                value={editing.ltx_cfg}
                onChange={(e) => setEditing({ ...editing, ltx_cfg: parseFloat(e.target.value) || 3.0 })}
                className="w-full mt-1 bg-panel border border-white/10 rounded-lg p-2 text-white"
              />
            </div>
          </div>
          <div className="flex items-center justify-end gap-2 pt-2 border-t border-white/5">
            <button onClick={() => setEditing(null)} className="px-3 py-1.5 rounded-lg text-inkmuted hover:text-white">
              Cancel
            </button>
            <button
              onClick={save}
              className="px-4 py-1.5 rounded-lg bg-accent hover:bg-accent-hot text-white font-bold glow-red"
            >
              Save preset
            </button>
          </div>
        </div>
      )}
    </div>
  )
}
