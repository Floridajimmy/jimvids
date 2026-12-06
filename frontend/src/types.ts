export type StageName =
  | 'idle'
  | 'scout'
  | 'script'
  | 'voice'
  | 'character'
  | 'visuals'
  | 'review'
  | 'title'
  | 'captions'
  | 'stitch'
  | 'shorts'
  | 'export'
  | 'completed'
  | 'failed'

export type JobStatus = 'pending' | 'running' | 'paused' | 'completed' | 'failed'
export type SceneTarget = 'local' | 'runpod'
export type StyleFormat = 'cinematic' | 'slideshow' | 'cartoon' | 'concert' | 'shorts_only'
export type RenderResolution = 'full' | 'preview' | 'draft'

export interface ETAInfo {
  scene_current: number
  scene_total: number
  scene_step: number
  scene_steps_total: number
  scene_eta_seconds: number
  total_eta_seconds: number
  finishes_at: string
  speed_label: string
}

export interface Chapter {
  id: number
  title: string
  thesis: string
  visual_motif: string
  target_scenes: number
  scene_start_id: number
  scene_count: number
}

export interface Scene {
  id: number
  narration: string
  visual_prompt: string
  audio_path?: string | null
  audio_duration: number
  video_path?: string | null
  video_duration: number
  status: 'pending' | 'ready' | 'rendering' | 'done' | 'failed'
  error?: string | null
  reroll_count: number
  approved: boolean
  source_notes?: string | null
  chapter_id?: number | null
  target: SceneTarget
  render_resolution?: RenderResolution | null
  start_image_path?: string | null
  custom_video_path?: string | null
  custom_audio_path?: string | null
  duration_override?: number | null
}

export interface ShortItem {
  id: number
  title: string
  hook: string
  caption_text: string
  source_scene_ids: number[]
  video_path?: string | null
  srt_path?: string | null
  status: 'pending' | 'done' | 'failed'
  duration: number
}

export interface ResearchItem {
  title: string
  url: string
  views?: number | null
  duration?: number | null
  channel?: string | null
  description?: string | null
}

export interface StylePreset {
  id: string
  name: string
  description?: string
  character_prompt?: string
  visual_style_suffix?: string
  motion_prompt?: string
  character_anchor_path?: string | null
  ltx_steps: number
  ltx_cfg: number
  music_track?: string | null
  created_at?: string
}

export interface CharacterProfile {
  id: string
  name: string
  lora_filename?: string | null
  trigger_word: string
  anchor_image_url?: string | null
  style?: string | null
  negative_prompt?: string | null
  notes?: string | null
  created_at?: string
}

export interface CharacterProfileCreate {
  name: string
  lora_filename?: string | null
  trigger_word?: string | null
  anchor_image_url?: string | null
  style?: string | null
  negative_prompt?: string | null
  notes?: string | null
}

export interface GenreStyle {
  key: string
  label: string
  style_suffix: string
  motion_prompt: string
  crowd_suffix: string
}

export interface LoRAItem {
  name: string
  path: string
  size_mb: number
}

export interface VoiceItem {
  voice_id: string
  name: string
  category?: string
  recommended_female?: boolean
}

export interface Job {
  id: string
  topic: string
  niche: string
  style_preset: string
  character_anchor_path?: string | null
  character_id?: string | null
  style_format: StyleFormat
  send_all_to_runpod: boolean
  render_resolution: RenderResolution
  voice_id?: string | null
  visual_style_prompt?: string
  negative_prompt_set?: string
  negative_prompt_custom?: string
  intro_prompt?: string
  intro_style?: string
  skip_intro_card?: boolean
  target_duration_seconds: number
  eta: ETAInfo
  current_stage: StageName
  status: JobStatus
  progress: number
  progress_message: string
  stage_progress: number
  research_items: ResearchItem[]
  script_text: string
  script_sources: string[]
  script_approved: boolean
  auto_approve_scenes: boolean
  scenes_approved: boolean
  chapters?: Chapter[]
  scenes: Scene[]
  title_text: string
  description_text: string
  intro_card_path?: string | null
  thumbnail_path?: string | null
  long_video_path?: string | null
  long_srt_path?: string | null
  shorts: ShortItem[]
  export_dir?: string | null
  created_at: string
  updated_at: string
  error?: string | null
  thumbnail_variations?: string[]
  chapters_text_path?: string | null
  voiceover_upload_path?: string | null
  is_sample?: boolean
  sample_seconds?: number
}

export interface JobCreate {
  topic: string
  niche?: string
  style_preset?: string
  character_image_path?: string | null
  character_prompt?: string | null
  character_id?: string | null
  style_format?: StyleFormat
  start_image_path?: string | null
  channel_profile_id?: string | null
  send_all_to_runpod?: boolean
  render_resolution?: RenderResolution
  voice_id?: string | null
  target_duration_seconds?: number
  auto_approve_script?: boolean
  auto_approve_scenes?: boolean
  music_track?: string | null
  generate_shorts?: boolean
  visual_style_prompt?: string
  negative_prompt_set?: string
  negative_prompt_custom?: string
  intro_prompt?: string
  intro_style?: string
  skip_intro_card?: boolean
  is_sample?: boolean
  sample_seconds?: number
  original_song_url?: string
  concert_params?: Record<string, any>
}

export interface DurationPreset {
  seconds: number
  label: string
  category: 'shorts' | 'long'
  estimated_scenes: number
  chapter_mode: boolean
  render_est: string
  badge?: string | null
}

export interface GPUStatus {
  available: boolean
  name: string
  vram_total_gb: number
  vram_used_gb: number
  vram_free_gb: number
  busy: boolean
  busy_reason: string
}

export interface PreflightCheck {
  id: string
  name: string
  ok: boolean
  status: 'ok' | 'warn' | 'error'
  message: string
  hint?: string
}

export interface PreflightResult {
  ok: boolean
  checks: PreflightCheck[]
}

export interface LogEntry {
  id: number
  level: string
  stage: string
  message: string
  created_at: string
}

export interface ConfigData {
  comfyui_url: string
  render_engine?: 'native_ltx' | 'comfy' | 'minimax_h3'
  h3_unet?: string
  h3_clip?: string
  h3_video_vae?: string
  h3_audio_vae?: string
  h3_turbo?: boolean
  h3_lora?: string
  h3_steps?: number
  h3_audio?: string
  minimax_seconds_per_clip?: number
  llm_api_base: string
  llm_api_key?: string
  llm_api_key_masked?: string
  llm_model: string
  elevenlabs_api_key?: string
  elevenlabs_api_key_masked?: string
  elevenlabs_voice_id: string
  max_clip_seconds: number
  target_scene_speech_seconds: number
  video_width: number
  video_height: number
  video_fps: number
  ltx_frame_rate: number
  ltx_inference_steps: number
  ltx_cfg: number
  ltx_motion_bucket: number
  vram_headroom_gb: number
  music_duck_db: number
  generate_shorts?: boolean
  skip_intro_card?: boolean
  intro_card_duration?: number
  image_engine?: string
  image_model?: string
  image_engine_python?: string
  video_model_tier?: string
  ytdlp_enabled: boolean
  auto_approve_scenes?: boolean
  auth_required?: boolean
  mock_mode: boolean
  runpod_api_key?: string
  runpod_api_key_masked?: string
  runpod_endpoint_id?: string
  runpod_worker_type?: string
  kohya_root?: string
  watermark?: { enabled?: boolean; photo_path?: string; name?: string; title_line?: string; contact?: string; opacity?: number }
  affiliate_block?: string
  sfx_enabled?: boolean
  channel_profiles?: Array<{ id: string; name: string; niche?: string; default_style?: string; voice_id?: string; intro_style?: string; watermark?: ConfigData['watermark']; affiliate_block?: string; youtube_upload_privacy?: string }>
  facefusion_runtime?: string
  facefusion_python?: string
  measured_seconds_per_step?: number
  ltx_model_tier?: '22b' | '22b_w4a8' | string
  measured_s_per_step_w4a8?: number
  sdxl_models_dir?: string
  zimage_model_dir?: string
  wangp_url?: string
}

export interface BatchScenesRequest {
  action: 'approve' | 'unapprove' | 'reroll'
  scene_ids: number[]
}

export interface JobPatchBody {
  auto_approve_scenes?: boolean
}

export interface AuthUser {
  id: number
  username: string
  role: string
  created_at: string
  last_login_at?: string | null
}

export interface AuthStatus {
  auth_required: boolean
  user_count: number
  authenticated: boolean
  default_credentials_file: string
}
