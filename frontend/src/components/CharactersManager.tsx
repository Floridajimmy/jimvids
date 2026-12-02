import { useEffect, useRef, useState } from 'react'
import { CheckCircle2, ChevronRight, Loader2, Plus, Sparkles, Trash2, Upload, User, X } from 'lucide-react'
import { api, mediaUrl } from '../api'
import type { CharacterProfile, LoRAItem } from '../types'
import { useToast } from './Toast'

export default function CharactersManager({ open, onClose }: { open: boolean; onClose: () => void }) {
  const [chars, setChars] = useState<CharacterProfile[]>([])
  const [loras, setLoras] = useState<LoRAItem[]>([])
  const [selected, setSelected] = useState<CharacterProfile | null>(null)
  const [creating, setCreating] = useState(false)
  const [name, setName] = useState('')
  const [lora, setLora] = useState('')
  const [trigger, setTrigger] = useState('')
  const [style, setStyle] = useState('')
  const [negative, setNegative] = useState('')
  const [notes, setNotes] = useState('')
  const [saving, setSaving] = useState(false)
  const fileRef = useRef<HTMLInputElement>(null)
  const { toast } = useToast()

  function reload() {
    api.listCharacters().then((cs) => {
      setChars(cs)
      if (cs.length && !selected) setSelected(cs[0])
    }).catch(() => {})
    api.localLoras().then(setLoras).catch(() => {})
  }

  useEffect(() => {
    if (open) reload()
  }, [open])

  function startCreate() {
    setSelected(null)
    setName('')
    setLora('')
    setTrigger('')
    setStyle('')
    setNegative('')
    setNotes('')
    setCreating(true)
  }

  function pick(c: CharacterProfile) {
    setSelected(c)
    setName(c.name)
    setLora(c.lora_filename || '')
    setTrigger(c.trigger_word || '')
    setStyle(c.style || '')
    setNegative(c.negative_prompt || '')
    setNotes(c.notes || '')
    setCreating(false)
  }

  async function save() {
    if (!name.trim()) return
    setSaving(true)
    try {
      const saved = await api.saveCharacter({
        name: name.trim(),
        lora_filename: lora.trim() || undefined,
        trigger_word: trigger.trim() || undefined,
        style: style.trim() || undefined,
        negative_prompt: negative.trim() || undefined,
        notes: notes.trim() || undefined,
      })
      toast(`Character "${saved.name}" saved`, 'ok')
      reload()
      setSelected(saved)
      setCreating(false)
    } catch (e: any) {
      toast(e.message, 'err')
    } finally {
      setSaving(false)
    }
  }

  async function del(c: CharacterProfile) {
    if (!confirm(`Delete character "${c.name}"?`)) return
    try {
      await api.deleteCharacter(c.id)
      toast(`Deleted "${c.name}"`, 'info')
      reload()
      setSelected(null)
    } catch (e: any) {
      toast(e.message, 'err')
    }
  }

  async function onAvatarUpload(file: File) {
    if (!selected) return
    try {
      const res = await api.characterAvatar(selected.id, file)
      setSelected({ ...selected, anchor_image_url: res.url })
      toast('Anchor image updated', 'ok')
      reload()
    } catch (e: any) {
      toast(e.message, 'err')
    }
  }

  if (!open) return null

  return (
    <div className="fixed inset-0 z-50 bg-black/70 backdrop-blur-sm flex items-center justify-center p-4">
      <div className="bg-panel rounded-3xl border border-white/10 max-w-4xl w-full max-h-[92vh] overflow-hidden flex flex-col shadow-2xl">
        <div className="p-5 border-b border-white/5 flex items-center justify-between">
          <div className="flex items-center gap-2">
            <User className="w-5 h-5 text-accent" />
            <h3 className="font-semibold text-white">Characters</h3>
            <span className="text-[11px] font-mono text-inkmuted">same face in every video</span>
          </div>
          <button onClick={onClose} className="p-1 rounded text-inkmuted hover:text-white">
            <X className="w-4 h-4" />
          </button>
        </div>

        <div className="p-4 bg-accent/10 border-b border-white/5 text-xs text-ink space-y-1">
          <div>
            <strong>How consistency works:</strong> pick a character when creating any video — its trained LoRA + trigger word + anchor image load for every scene prompt, so the same character (dog, mascot, host) looks identical episode after episode.
          </div>
          <div className="text-[11px] font-mono text-inkmuted">
            Train LoRAs in Kohya on this machine → place the <code className="text-white">.safetensors</code> file in your ComfyUI <code className="text-white">models/loras</code> folder → pick it from the dropdown below.
          </div>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-3 flex-1 overflow-hidden text-xs">
          {/* Character list */}
          <div className="p-4 border-r border-white/5 space-y-2 overflow-y-auto max-h-[60vh] md:max-h-full">
            <button
              type="button"
              onClick={startCreate}
              className="w-full py-2.5 rounded-xl border border-dashed border-white/20 text-inkmuted hover:text-white hover:border-accent flex items-center justify-center gap-1.5 font-mono text-xs transition"
            >
              <Plus className="w-3.5 h-3.5" /> New character
            </button>
            {chars.map((c) => {
              const sel = selected?.id === c.id
              return (
                <div
                  key={c.id}
                  onClick={() => pick(c)}
                  className={`p-3 rounded-2xl border cursor-pointer transition flex items-center justify-between gap-2 ${
                    sel ? 'bg-accent/15 border-accent shadow glow-red' : 'bg-panel2 border-white/5 hover:border-white/15'
                  }`}
                >
                  <div className="flex items-center gap-2.5 min-w-0">
                    <div className="w-9 h-9 rounded-xl bg-black/40 overflow-hidden shrink-0 flex items-center justify-center text-inkmuted font-mono text-xs">
                      {c.anchor_image_url ? (
                        <img src={mediaUrl(c.anchor_image_url)} alt="" className="w-full h-full object-cover" />
                      ) : (
                        c.name.slice(0, 2).toUpperCase()
                      )}
                    </div>
                    <div className="min-w-0">
                      <div className="font-bold text-white truncate">{c.name}</div>
                      <div className="text-[10px] font-mono text-inkmuted truncate">
                        {c.lora_filename ? c.lora_filename : c.trigger_word ? `@${c.trigger_word}` : 'anchor image only'}
                      </div>
                    </div>
                  </div>
                  <ChevronRight className="w-3.5 h-3.5 text-inkmuted shrink-0" />
                </div>
              )
            })}
          </div>

          {/* Editor */}
          <div className="p-5 md:col-span-2 space-y-4 overflow-y-auto max-h-[60vh] md:max-h-full">
            <div className="flex items-center justify-between">
              <h4 className="font-bold text-white text-sm">
                {creating ? 'Create character' : selected ? `Edit ${selected.name}` : 'Select a character'}
              </h4>
              {selected && !creating && (
                <button
                  type="button"
                  onClick={() => del(selected)}
                  className="px-2.5 py-1 rounded-lg text-inkmuted hover:text-red-300 font-mono text-[11px] flex items-center gap-1"
                >
                  <Trash2 className="w-3 h-3" /> Delete
                </button>
              )}
            </div>

            <div className="grid grid-cols-2 gap-3">
              <div>
                <label className="text-inkmuted">Name *</label>
                <input
                  value={name}
                  onChange={(e) => setName(e.target.value)}
                  placeholder="e.g. Rusty the Dog"
                  className="w-full mt-1 bg-panel2 border border-white/10 rounded-lg px-3 py-2 text-white font-medium"
                />
              </div>
              <div>
                <label className="text-inkmuted">Trained LoRA file</label>
                <select
                  value={lora}
                  onChange={(e) => {
                    setLora(e.target.value)
                    if (!trigger && e.target.value) setTrigger(e.target.value.replace(/\.safetensors$/i, ''))
                  }}
                  className="w-full mt-1 bg-panel2 border border-white/10 rounded-lg px-3 py-2 text-white font-mono text-[11px]"
                >
                  <option value="">No LoRA (anchor-only mode)</option>
                  {loras.map((l) => (
                    <option key={l.name} value={l.name}>
                      {l.name} ({l.size_mb} MB)
                    </option>
                  ))}
                </select>
              </div>
            </div>

            <div className="grid grid-cols-2 gap-3">
              <div>
                <label className="text-inkmuted">Trigger word (inserted into every scene prompt)</label>
                <input
                  value={trigger}
                  onChange={(e) => setTrigger(e.target.value)}
                  placeholder="e.g. rusty, a golden retriever with a red bandanna"
                  className="w-full mt-1 bg-panel2 border border-white/10 rounded-lg px-3 py-2 text-white font-mono text-[11px]"
                />
              </div>
              <div>
                <label className="text-inkmuted">Series style (appended to every prompt)</label>
                <input
                  value={style}
                  onChange={(e) => setStyle(e.target.value)}
                  placeholder="e.g. bold line cartoon, vibrant saturated colours, children's TV series"
                  className="w-full mt-1 bg-panel2 border border-white/10 rounded-lg px-3 py-2 text-white font-mono text-[11px]"
                />
              </div>
            </div>

            <div>
              <label className="text-inkmuted">Negative prompt (always appended for this character)</label>
              <input
                value={negative}
                onChange={(e) => setNegative(e.target.value)}
                placeholder="e.g. photorealistic, gritty, dark, CGI"
                className="w-full mt-1 bg-panel2 border border-white/10 rounded-lg px-3 py-2 text-white font-mono text-[11px]"
              />
            </div>

            <div>
              <label className="text-inkmuted">Notes / backstory (for your own reference)</label>
              <textarea
                rows={2}
                value={notes}
                onChange={(e) => setNotes(e.target.value)}
                placeholder="Episode ideas, voice notes, personality…"
                className="w-full mt-1 bg-panel2 border border-white/10 rounded-lg px-3 py-2 text-white font-mono text-[11px] resize-y"
              />
            </div>

            {/* Anchor image upload */}
            {selected && !creating && (
              <div className="pt-2 border-t border-white/5 space-y-2">
                <label className="text-inkmuted">Anchor image (for ComfyUI image-to-video consistency)</label>
                <div className="flex items-center gap-3">
                  <div className="w-16 h-16 rounded-2xl bg-black/40 overflow-hidden shrink-0 flex items-center justify-center font-mono text-inkmuted text-[10px]">
                    {selected.anchor_image_url ? (
                      <img src={mediaUrl(selected.anchor_image_url)} alt="" className="w-full h-full object-cover" />
                    ) : (
                      'no anchor'
                    )}
                  </div>
                  <input
                    ref={fileRef}
                    type="file"
                    accept="image/*"
                    className="hidden"
                    onChange={(e) => e.target.files?.[0] && onAvatarUpload(e.target.files[0])}
                  />
                  <button
                    type="button"
                    onClick={() => fileRef.current?.click()}
                    className="px-3 py-2 rounded-xl bg-panel2 border border-white/5 text-ink hover:text-white font-mono text-xs flex items-center gap-1.5"
                  >
                    <Upload className="w-3.5 h-3.5" /> Upload anchor image
                  </button>
                </div>
              </div>
            )}

            <div className="flex items-center justify-end gap-2 pt-2 border-t border-white/5">
              <button
                type="button"
                onClick={onClose}
                className="px-3 py-1.5 rounded-lg text-inkmuted hover:text-white font-mono text-xs"
              >
                Close
              </button>
              <button
                type="button"
                onClick={save}
                disabled={saving || !name.trim()}
                className="px-4 py-2 rounded-xl bg-accent hover:bg-accent-hot text-white text-xs font-bold glow-red flex items-center gap-1.5 disabled:opacity-40"
              >
                {saving ? <Loader2 className="w-3.5 h-3.5 animate-spin" /> : <CheckCircle2 className="w-3.5 h-3.5" />}
                {saving ? 'Saving…' : 'Save character'}
              </button>
            </div>
          </div>
        </div>
      </div>
    </div>
  )
}
