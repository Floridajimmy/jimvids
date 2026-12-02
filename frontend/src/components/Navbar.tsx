import { useState } from 'react'
import { Music, Plus, Settings, ShieldCheck, User, Users } from 'lucide-react'
import GPUStatusBadge from './GPUStatusBadge'
import type { AuthUser } from '../types'

interface Props {
  tab: 'create' | 'job' | 'history' | 'presets'
  setTab: (t: 'create' | 'job' | 'history' | 'presets') => void
  onOpenSettings: () => void
  onOpenPreflight: () => void
  onOpenCharacters?: () => void
  onOpenConcert?: () => void
  preflightOk?: boolean
  currentUser?: AuthUser | null
  authRequired?: boolean
  onOpenLogin: (mode?: 'login' | 'change') => void
  onLogout: () => void
}

export default function Navbar({
  tab,
  setTab,
  onOpenSettings,
  onOpenPreflight,
  onOpenCharacters,
  onOpenConcert,
  preflightOk,
  currentUser,
  authRequired,
  onOpenLogin,
  onLogout,
}: Props) {
  const [userMenuOpen, setUserMenuOpen] = useState(false)

  return (
    <header className="sticky top-0 z-40 bg-panel/90 backdrop-blur border-b border-white/5">
      <div className="max-w-7xl mx-auto px-4 sm:px-6 h-16 flex items-center justify-between gap-3">
        <div className="flex items-center gap-6">
          <button onClick={() => setTab('create')} className="flex items-center gap-2 group text-left">
            <img
              src="/media/assets/branding/logo_jimmy.png"
              alt="Jimmy"
              className="w-9 h-9 rounded-xl object-cover ring-2 ring-accent/50 shadow-lg group-hover:scale-105 transition"
              onError={(e) => {
                const el = e.currentTarget
                el.style.display = 'none'
              }}
            />
            <div>
              <div className="font-bold text-base tracking-tight flex items-center gap-1.5">
                Jim<span className="text-accent">Vids</span>
                <span className="text-[10px] uppercase tracking-widest px-1.5 py-0.5 rounded bg-white/5 text-inkmuted font-mono">
                  local studio
                </span>
              </div>
              <p className="text-[11px] text-inkmuted hidden sm:block">faceless video factory</p>
            </div>
          </button>
          <nav className="hidden md:flex items-center gap-1 text-sm font-medium">
            <button
              onClick={() => setTab('create')}
              className={`px-3 py-1.5 rounded-lg transition ${
                tab === 'create' ? 'bg-white/10 text-white' : 'text-inkmuted hover:text-white'
              }`}
            >
              New Video
            </button>
            <button
              onClick={() => setTab('history')}
              className={`px-3 py-1.5 rounded-lg transition ${
                tab === 'history' ? 'bg-white/10 text-white' : 'text-inkmuted hover:text-white'
              }`}
            >
              History
            </button>
            <button
              onClick={() => setTab('presets')}
              className={`px-3 py-1.5 rounded-lg transition ${
                tab === 'presets' ? 'bg-white/10 text-white' : 'text-inkmuted hover:text-white'
              }`}
            >
              Style Presets
            </button>
            <button
              onClick={onOpenCharacters}
              className="px-3 py-1.5 rounded-lg text-inkmuted hover:text-white transition flex items-center gap-1.5"
            >
              <Users className="w-3.5 h-3.5" /> Characters
            </button>
            <button
              onClick={onOpenConcert}
              className="px-3 py-1.5 rounded-lg text-inkmuted hover:text-neon transition flex items-center gap-1.5 font-mono text-xs"
            >
              <Music className="w-3.5 h-3.5" /> Concert mode
            </button>
          </nav>
        </div>

        <div className="flex items-center gap-2">
          <GPUStatusBadge />

          <button
            onClick={onOpenPreflight}
            title="Preflight checks"
            className="px-2.5 py-1.5 rounded-lg bg-panel2 border border-white/5 text-xs text-inkmuted hover:text-white flex items-center gap-1.5"
          >
            <ShieldCheck className="w-3.5 h-3.5 text-neon" />
            <span className="hidden sm:inline">Preflight</span>
            <span
              className={`w-2 h-2 rounded-full ${
                preflightOk === undefined ? 'bg-inkmuted' : preflightOk ? 'bg-emerald-400' : 'bg-amber-400'
              }`}
            />
          </button>

          <button
            onClick={onOpenSettings}
            title="Settings"
            className="p-2 rounded-lg bg-panel2 border border-white/5 text-inkmuted hover:text-white"
          >
            <Settings className="w-4 h-4" />
          </button>

          {currentUser ? (
            <div className="relative">
              <button
                onClick={() => setUserMenuOpen((v) => !v)}
                title="Account"
                className="px-2.5 py-1.5 rounded-lg bg-panel2 border border-white/5 text-xs text-inkmuted hover:text-white flex items-center gap-1.5"
              >
                <User className="w-3.5 h-3.5 text-accent" />
                <span className="hidden sm:inline font-mono">{currentUser.username}</span>
              </button>
              {userMenuOpen && (
                <div
                  className="absolute right-0 mt-1 w-44 card p-1.5 text-xs z-50 border-white/10 shadow-xl"
                  onClick={() => setUserMenuOpen(false)}
                >
                  <button
                    onClick={() => onOpenLogin('change')}
                    className="w-full text-left px-2.5 py-1.5 rounded hover:bg-white/10 text-inkmuted hover:text-white"
                  >
                    Change password
                  </button>
                  <button
                    onClick={onLogout}
                    className="w-full text-left px-2.5 py-1.5 rounded hover:bg-white/10 text-rose-400 hover:text-rose-300"
                  >
                    Sign out
                  </button>
                </div>
              )}
            </div>
          ) : authRequired ? (
            <button
              onClick={() => onOpenLogin('login')}
              className="px-2.5 py-1.5 rounded-lg bg-panel2 border border-accent/40 text-xs text-accent hover:text-white hover:border-accent flex items-center gap-1.5"
            >
              <User className="w-3.5 h-3.5" />
              <span>Sign in</span>
            </button>
          ) : null}

          <button
            onClick={() => setTab('create')}
            className="px-3.5 py-1.5 rounded-lg bg-accent hover:bg-accent-hot text-white text-xs font-semibold shadow glow-red flex items-center gap-1.5 transition active:scale-95"
          >
            <Plus className="w-3.5 h-3.5" />
            <span className="hidden sm:inline">Make Video</span>
          </button>
        </div>
      </div>
    </header>
  )
}
