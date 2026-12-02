import type {
  AuthStatus,
  AuthUser,
  Chapter,
  CharacterProfile,
  CharacterProfileCreate,
  ConfigData,
  DurationPreset,
  GenreStyle,
  GPUStatus,
  Job,
  JobCreate,
  LoRAItem,
  LogEntry,
  PreflightCheck,
  RenderResolution,
  Scene,
  SceneTarget,
  StylePreset,
  VoiceItem,
} from './types'

const TOKEN_KEY = 'jv_token'

export function getAuthToken(): string | null {
  try {
    return localStorage.getItem(TOKEN_KEY)
  } catch {
    return null
  }
}

export function setAuthToken(token: string | null): void {
  try {
    if (token) localStorage.setItem(TOKEN_KEY, token)
    else localStorage.removeItem(TOKEN_KEY)
  } catch {}
}

async function reqForm<T>(path: string, fd: FormData): Promise<T> {
  const headers: Record<string, string> = {}
  const tok = getAuthToken()
  if (tok) headers['Authorization'] = `Bearer ${tok}`
  const r = await fetch(path, { method: 'POST', body: fd, credentials: 'same-origin', headers })
  if (!r.ok) {
    if (r.status === 401 && !path.startsWith('/api/auth/login')) {
      setAuthToken(null)
      window.dispatchEvent(new CustomEvent('auth:required'))
    }
    const txt = await r.text()
    throw new Error(txt || `HTTP ${r.status}`)
  }
  return r.json()
}

async function req<T>(path: string, init?: RequestInit): Promise<T> {
  const headers: Record<string, string> = { 'Content-Type': 'application/json' }
  const tok = getAuthToken()
  if (tok) headers['Authorization'] = `Bearer ${tok}`
  const r = await fetch(path, {
    credentials: 'same-origin',
    ...init,
    headers: { ...headers, ...(init?.headers as Record<string, string> | undefined) },
  })
  if (!r.ok) {
    if (r.status === 401 && !path.startsWith('/api/auth/login')) {
      setAuthToken(null)
      window.dispatchEvent(new CustomEvent('auth:required'))
    }
    const txt = await r.text()
    throw new Error(txt || `HTTP ${r.status}`)
  }
  return r.json() as Promise<T>
}

export const api = {
  createJob: (body: JobCreate) =>
    req<Job>('/api/jobs', { method: 'POST', body: JSON.stringify(body) }),
  listJobs: () => req<Job[]>('/api/jobs'),
  getJob: (id: string) => req<Job>(`/api/jobs/${id}`),
  startJob: (id: string) => req<{ ok: boolean }>(`/api/jobs/${id}/start`, { method: 'POST' }),
  pauseJob: (id: string) => req<Job>(`/api/jobs/${id}/pause`, { method: 'POST' }),
  cancelJob: (id: string) => req<{ ok: boolean }>(`/api/jobs/${id}/cancel`, { method: 'POST' }),
  deleteJob: (id: string) => req<{ ok: boolean }>(`/api/jobs/${id}`, { method: 'DELETE' }),

  approveScript: (id: string) => req<Job>(`/api/jobs/${id}/approve-script`, { method: 'POST' }),
  updateScript: (
    id: string,
    body: { script_text?: string; scenes?: Scene[]; chapters?: Chapter[] },
  ) => req<Job>(`/api/jobs/${id}/script`, { method: 'PUT', body: JSON.stringify(body) }),

  rerollScene: (id: string, sceneId: number, promptOverride?: string) =>
    req<Scene>(`/api/jobs/${id}/scenes/${sceneId}/reroll`, {
      method: 'POST',
      body: JSON.stringify({ prompt_override: promptOverride || null }),
    }),
  approveScene: (id: string, sceneId: number) =>
    req<Scene>(`/api/jobs/${id}/scenes/${sceneId}/approve`, { method: 'POST' }),
  unapproveScene: (id: string, sceneId: number) =>
    req<Scene>(`/api/jobs/${id}/scenes/${sceneId}/unapprove`, { method: 'POST' }),
  approveAllScenes: (id: string) => req<Job>(`/api/jobs/${id}/scenes/approve-all`, { method: 'POST' }),
  batchScenes: (id: string, body: { action: 'approve' | 'unapprove' | 'reroll'; scene_ids: number[] }) =>
    req<Job>(`/api/jobs/${id}/scenes/batch`, { method: 'POST', body: JSON.stringify(body) }),
  approveScenesAndContinue: (id: string, sceneIds?: number[]) =>
    req<Job>(`/api/jobs/${id}/approve-scenes`, {
      method: 'POST',
      body: JSON.stringify({ scene_ids: sceneIds ?? null }),
    }),
  patchJob: (id: string, body: { auto_approve_scenes?: boolean }) =>
    req<Job>(`/api/jobs/${id}`, { method: 'PATCH', body: JSON.stringify(body) }),

  setSceneTarget: (id: string, sceneId: number, target: SceneTarget) =>
    req<Scene>(`/api/jobs/${id}/scenes/${sceneId}/target`, {
      method: 'POST',
      body: JSON.stringify({ target }),
    }),
  setSceneResolution: (id: string, sceneId: number, resolution?: RenderResolution | null) =>
    req<Scene>(`/api/jobs/${id}/scenes/${sceneId}/resolution`, {
      method: 'POST',
      body: JSON.stringify({ resolution: resolution ?? null }),
    }),
  setSendAllToRunpod: (id: string, value: boolean) =>
    req<Job>(`/api/jobs/${id}/send-all-to-runpod`, { method: 'POST', body: JSON.stringify({ value }) }),
  setRenderResolution: (id: string, resolution: RenderResolution) =>
    req<Job>(`/api/jobs/${id}/render-resolution`, { method: 'POST', body: JSON.stringify({ resolution }) }),

  regenerateTitle: (id: string) => req<Job>(`/api/jobs/${id}/regenerate-title`, { method: 'POST' }),
  rebuildFinal: (id: string) => req<Job>(`/api/jobs/${id}/rebuild`, { method: 'POST' }),

  uploadAnchor: async (id: string, file: File) => {
    const fd = new FormData()
    fd.append('file', file)
    const headers: Record<string, string> = {}
    const tok = getAuthToken()
    if (tok) headers['Authorization'] = `Bearer ${tok}`
    const r = await fetch(`/api/jobs/${id}/upload-anchor`, {
      method: 'POST',
      body: fd,
      credentials: 'same-origin',
      headers,
    })
    if (!r.ok) {
      if (r.status === 401) window.dispatchEvent(new CustomEvent('auth:required'))
      throw new Error(await r.text())
    }
    return r.json() as Promise<{ path: string; filename: string }>
  },

  getLogs: (id: string) => req<LogEntry[]>(`/api/jobs/${id}/logs`),
  listPresets: () => req<StylePreset[]>('/api/presets'),
  savePreset: (p: StylePreset) => req<StylePreset>('/api/presets', { method: 'POST', body: JSON.stringify(p) }),
  deletePreset: (id: string) => req<{ ok: boolean }>(`/api/presets/${id}`, { method: 'DELETE' }),

  // Characters & LoRAs
  listCharacters: () => req<CharacterProfile[]>('/api/characters'),
  saveCharacter: (c: CharacterProfileCreate) =>
    req<CharacterProfile>('/api/characters', { method: 'POST', body: JSON.stringify(c) }),
  deleteCharacter: (cid: string) => req<{ ok: boolean }>(`/api/characters/${cid}`, { method: 'DELETE' }),
  characterAvatar: async (cid: string, file: File) => {
    const fd = new FormData()
    fd.append('file', file)
    const headers: Record<string, string> = {}
    const tok = getAuthToken()
    if (tok) headers['Authorization'] = `Bearer ${tok}`
    const r = await fetch(`/api/characters/${cid}/avatar`, {
      method: 'POST',
      body: fd,
      credentials: 'same-origin',
      headers,
    })
    if (!r.ok) {
      if (r.status === 401) window.dispatchEvent(new CustomEvent('auth:required'))
      throw new Error(await r.text())
    }
    return r.json() as Promise<{ url: string }>
  },
  localLoras: () => req<LoRAItem[]>('/api/loras'),

  // Concert / music video
  imageModels: () => req<{ models: Record<string, { label: string; installed: boolean; path?: string }> }>('/api/image-models'),
  genres: () => req<GenreStyle[]>('/api/genres'),
  createConcert: async (params: {
    song: File
    genre: string
    performer_character_id?: string
    venue?: string
    drone_intro?: boolean
    sample?: boolean
  }) => {
    const fd = new FormData()
    fd.append('song', params.song)
    fd.append('genre', params.genre)
    fd.append('performer_character_id', params.performer_character_id || '')
    fd.append('venue', params.venue || '')
    fd.append('drone_intro', String(params.drone_intro ?? true))
    fd.append('sample', String(params.sample ?? false))
    const headers: Record<string, string> = {}
    const tok = getAuthToken()
    if (tok) headers['Authorization'] = `Bearer ${tok}`
    const r = await fetch('/api/jobs/concert', {
      method: 'POST',
      body: fd,
      credentials: 'same-origin',
      headers,
    })
    if (!r.ok) {
      if (r.status === 401) window.dispatchEvent(new CustomEvent('auth:required'))
      throw new Error(await r.text())
    }
    return r.json() as Promise<Job>
  },

  proceedToFullConcert: (jobId: string) => req<{ id: string; job: Job }>(`/api/jobs/${jobId}/proceed-full`, { method: 'POST' }),
  durationPresets: () => req<DurationPreset[]>('/api/duration-presets'),
  getGPU: () => req<GPUStatus>('/api/gpu'),
  clearGPU: () => req<{ ok: boolean; gpu: GPUStatus }>('/api/gpu/clear', { method: 'POST' }),
  getConfig: () => req<ConfigData>('/api/config'),
  saveConfig: (cfg: Partial<ConfigData>) =>
    req<ConfigData>('/api/config', { method: 'PUT', body: JSON.stringify(cfg) }).then((c) => {
      window.dispatchEvent(new CustomEvent('config:changed', { detail: c }))
      return c
    }),
  setMockMode: (mock_mode: boolean) =>
    req<ConfigData>('/api/config', { method: 'PUT', body: JSON.stringify({ mock_mode }) }).then((c) => {
      window.dispatchEvent(new CustomEvent('config:changed', { detail: c }))
      return c
    }),
  preflight: () => req<{ ok: boolean; checks: PreflightCheck[] }>('/api/preflight'),
  voices: () => req<VoiceItem[]>('/api/elevenlabs/voices'),
  llmModels: () => req<string[]>('/api/llm/models'),
  music: () => req<Array<{ name: string; path: string; size_mb: number }>>('/api/music'),

  // Auth
  authStatus: () => req<AuthStatus>('/api/auth/status'),
  authLogin: async (username: string, password: string) => {
    const data = await req<{ token: string; user: AuthUser; authenticated: boolean }>(
      '/api/auth/login',
      { method: 'POST', body: JSON.stringify({ username, password }) },
    )
    setAuthToken(data.token)
    return data
  },
  authMe: () => req<{ user: AuthUser; authenticated: boolean }>('/api/auth/me'),
  authLogout: async () => {
    try {
      await req<{ ok: boolean }>('/api/auth/logout', { method: 'POST' })
    } finally {
      setAuthToken(null)
    }
  },
  authChangePassword: (oldPassword: string, newPassword: string) =>
    req<{ ok: boolean; token: string }>('/api/auth/change-password', {
      method: 'POST',
      body: JSON.stringify({ old_password: oldPassword, new_password: newPassword }),
    }).then((d) => {
      if (d.token) setAuthToken(d.token)
      return d
    }),
  polishPrompt: (prompt: string) =>
    req<{ polished: string }>('/api/prompts/polish', {
      method: 'POST',
      body: JSON.stringify({ prompt }),
    }).then((d) => d.polished),
  getNegativePromptSets: () => req<Record<string, string>>('/api/prompts/negatives'),
  getIntroStyles: () => req<Record<string, { label: string; description: string }>>('/api/prompts/intro-styles'),
  uploadTitleCard: (jobId: string, file: File) => {
    const fd = new FormData(); fd.append('file', file)
    return reqForm<Job>(`/api/jobs/${jobId}/title-card`, fd)
  },
  uploadStartImage: (jobId: string, file: File) => {
    const fd = new FormData(); fd.append('file', file)
    return reqForm<Job>(`/api/jobs/${jobId}/start-image`, fd)
  },
  uploadSceneStartImage: (jobId: string, sceneId: number, file: File) => {
    const fd = new FormData(); fd.append('file', file)
    return reqForm<Scene>(`/api/jobs/${jobId}/scenes/${sceneId}/start-image`, fd)
  },
  uploadSceneVideo: (jobId: string, sceneId: number, file: File) => {
    const fd = new FormData(); fd.append('file', file)
    return reqForm<Scene>(`/api/jobs/${jobId}/scenes/${sceneId}/video`, fd)
  },
  uploadSceneAudio: (jobId: string, sceneId: number, file: File) => {
    const fd = new FormData(); fd.append('file', file)
    return reqForm<Scene>(`/api/jobs/${jobId}/scenes/${sceneId}/audio`, fd)
  },
  uploadVoiceover: (jobId: string, file: File) => {
    const fd = new FormData(); fd.append('file', file)
    return reqForm<Job>(`/api/jobs/${jobId}/voiceover`, fd)
  },
  reorderScenes: (jobId: string, sceneIds: number[]) =>
    req<Scene[]>(`/api/jobs/${jobId}/scenes/reorder`, { method: 'POST', body: JSON.stringify({ scene_ids: sceneIds }) }),
  rewriteScript: (jobId: string, style: 'punchier' | 'dramatic' | 'simplify' | 'hook') =>
    req<Job>(`/api/jobs/${jobId}/script/rewrite`, { method: 'POST', body: JSON.stringify({ style }) }),
  thumbnailVariations: (jobId: string) =>
    req<string[]>(`/api/jobs/${jobId}/thumbnails/variations`, { method: 'POST' }),
  trendingIdeas: (niche?: string, count?: number) =>
    req<string[]>(`/api/scout/trending?niche=${encodeURIComponent(niche || '')}&count=${count || 10}`),
  uploadWatermarkPhoto: (file: File) => {
    const fd = new FormData(); fd.append('file', file)
    return reqForm<{ photo_path: string; url: string }>('/api/settings/watermark-photo', fd)
  },
  publishYouTube: (data: { job_id: string; title?: string; description?: string; tags?: string[]; privacy?: string }) =>
    req<Record<string, any>>('/api/youtube/publish', { method: 'POST', body: JSON.stringify(data) }),
  cloneJob: (jobId: string, overrides?: Record<string, any>) =>
    req<{ id: string; job: Job }>(`/api/jobs/${jobId}/clone`, {
      method: 'POST',
      body: JSON.stringify(overrides || {}),
    }),
  deleteRender: (jobId: string) =>
    req<{ ok: boolean; removed: string[] }>(`/api/jobs/${jobId}/render`, { method: 'DELETE' }),
  generateThumbnailFromFrame: (jobId: string, timestamp?: number) =>
    req<{ ok: boolean; thumbnail_path: string }>(`/api/jobs/${jobId}/generate-thumbnail-from-frame`, {
      method: 'POST',
      body: JSON.stringify(timestamp !== undefined ? { timestamp } : {}),
    }),
}

export function mediaUrl(absPath?: string | null): string {
  if (!absPath) return ''
  const norm = absPath.replace(/\\/g, '/')
  const m1 = norm.match(/jobs\/(.*)$/)
  if (m1) return `/media/jobs/${m1[1]}`
  const m2 = norm.match(/assets\/(.*)$/)
  if (m2) return `/media/assets/${m2[1]}`
  return absPath
}
