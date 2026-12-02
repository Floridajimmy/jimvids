import { useState } from 'react'
import { api } from '../api'
import type { AuthUser } from '../types'
import { useToast } from './Toast'

interface Props {
  open: boolean
  onClose: () => void
  onSuccess: (user: AuthUser) => void
  initialMode?: 'login' | 'change'
}

export default function LoginModal({ open, onClose, onSuccess, initialMode = 'login' }: Props) {
  const [mode, setMode] = useState<'login' | 'change'>(initialMode)
  const [username, setUsername] = useState('admin')
  const [password, setPassword] = useState('')
  const [oldPassword, setOldPassword] = useState('')
  const [newPassword, setNewPassword] = useState('')
  const [error, setError] = useState<string | null>(null)
  const [loading, setLoading] = useState(false)
  const [show, setShow] = useState(false)
  const { toast } = useToast()

  if (!open) return null

  const handleLogin = async (e: React.FormEvent) => {
    e.preventDefault()
    setError(null)
    setLoading(true)
    try {
      const { user } = await api.authLogin(username.trim(), password)
      toast(`Welcome back, ${user.username}!`)
      setPassword('')
      onSuccess(user)
      onClose()
    } catch (err: any) {
      setError(err?.message || 'Login failed')
    } finally {
      setLoading(false)
    }
  }

  const handleChangePassword = async (e: React.FormEvent) => {
    e.preventDefault()
    setError(null)
    setLoading(true)
    try {
      await api.authChangePassword(oldPassword, newPassword)
      toast('Password changed')
      setOldPassword('')
      setNewPassword('')
      setMode('login')
    } catch (err: any) {
      setError(err?.message || 'Password change failed')
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/80 backdrop-blur-sm animate-fade-in">
      <div className="relative w-full max-w-md card p-6 border-studio-700 shadow-2xl">
        <button
          onClick={onClose}
          className="absolute top-4 right-4 text-studio-400 hover:text-studio-100 text-lg"
          aria-label="Close"
        >
          ✕
        </button>

        {/* Mascot header */}
        <div className="flex items-center gap-3 mb-5">
          <img
            src="/media/assets/branding/logo_jimmy.png"
            alt="Jimmy mascot"
            className="w-14 h-14 rounded-2xl ring-2 ring-accent-500/50 shadow-lg object-cover"
          />
          <div>
            <div className="text-xs uppercase tracking-wider text-accent-400 font-semibold">
              Private Studio
            </div>
            <h2 className="text-xl font-bold">
              {mode === 'login' ? 'Sign in to JimVids' : 'Change password'}
            </h2>
          </div>
        </div>

        {mode === 'login' ? (
          <form onSubmit={handleLogin} className="space-y-4">
            <div>
              <label className="text-xs text-studio-400 block mb-1">Username</label>
              <input
                className="input"
                type="text"
                autoComplete="username"
                value={username}
                onChange={(e) => setUsername(e.target.value)}
                required
                autoFocus
              />
            </div>
            <div>
              <div className="flex justify-between items-center mb-1">
                <label className="text-xs text-studio-400">Password</label>
                <button
                  type="button"
                  onClick={() => setShow((v) => !v)}
                  className="text-xs text-studio-400 hover:text-studio-200"
                >
                  {show ? 'hide' : 'show'}
                </button>
              </div>
              <input
                className="input"
                type={show ? 'text' : 'password'}
                autoComplete="current-password"
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                required
              />
            </div>

            {error && <div className="text-xs text-rose-400">{error}</div>}

            <button type="submit" disabled={loading} className="btn-primary w-full justify-center">
              {loading ? 'Signing in…' : 'Sign in'}
            </button>

            <div className="text-center pt-1">
              <button
                type="button"
                onClick={() => {
                  setError(null)
                  setMode('change')
                }}
                className="text-xs text-studio-400 hover:text-studio-200"
              >
                Change password
              </button>
            </div>

            <div className="text-[11px] text-studio-500 bg-studio-950/80 rounded-lg p-2.5 space-y-1">
              <div>
                First run? The default password is auto-generated and saved to{' '}
                <code className="text-studio-300">auth_credentials.json</code> in the app folder.
              </div>
              <div className="text-studio-400">
                You can change it anytime with the button above or in Settings.
              </div>
            </div>
          </form>
        ) : (
          <form onSubmit={handleChangePassword} className="space-y-4">
            <div>
              <label className="text-xs text-studio-400 block mb-1">Current password</label>
              <input
                className="input"
                type="password"
                autoComplete="current-password"
                value={oldPassword}
                onChange={(e) => setOldPassword(e.target.value)}
                required
                autoFocus
              />
            </div>
            <div>
              <label className="text-xs text-studio-400 block mb-1">
                New password (6+ characters)
              </label>
              <input
                className="input"
                type="password"
                autoComplete="new-password"
                value={newPassword}
                onChange={(e) => setNewPassword(e.target.value)}
                required
                minLength={6}
              />
            </div>

            {error && <div className="text-xs text-rose-400">{error}</div>}

            <button type="submit" disabled={loading} className="btn-primary w-full justify-center">
              {loading ? 'Saving…' : 'Update password'}
            </button>

            <div className="text-center pt-1">
              <button
                type="button"
                onClick={() => {
                  setError(null)
                  setMode('login')
                }}
                className="text-xs text-studio-400 hover:text-studio-200"
              >
                Back to sign in
              </button>
            </div>
          </form>
        )}
      </div>
    </div>
  )
}
