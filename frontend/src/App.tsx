import { useEffect, useState } from 'react'
import { ToastProvider } from './components/Toast'
import ErrorBoundary from './components/ErrorBoundary'
import { api } from './api'
import Navbar from './components/Navbar'
import PreflightModal from './components/PreflightModal'
import SettingsModal from './components/SettingsModal'
import PresetsManager from './components/PresetsManager'
import LoginModal from './components/LoginModal'
import CharactersManager from './components/CharactersManager'
import ConcertModal from './components/ConcertModal'
import type { AuthUser } from './types'
import CreatePage from './pages/CreatePage'
import HistoryPage from './pages/HistoryPage'
import JobPage from './pages/JobPage'

export default function App() {
  const [tab, setTab] = useState<'create' | 'job' | 'history' | 'presets'>('create')
  const [jobId, setJobId] = useState<string | null>(null)
  const [settingsOpen, setSettingsOpen] = useState(false)
  const [preflightOpen, setPreflightOpen] = useState(false)
  const [charactersOpen, setCharactersOpen] = useState(false)
  const [concertOpen, setConcertOpen] = useState(false)
  const [preflightOk, setPreflightOk] = useState<boolean | undefined>()
  const [currentUser, setCurrentUser] = useState<AuthUser | null>(null)
  const [authRequired, setAuthRequired] = useState(true)
  const [loginOpen, setLoginOpen] = useState(false)
  const [loginMode, setLoginMode] = useState<'login' | 'change'>('login')

  useEffect(() => {
    api.preflight().then((r) => setPreflightOk(r.ok)).catch(() => {})
    api.authStatus().then((s) => {
      setAuthRequired(s.auth_required)
      if (s.authenticated) api.authMe().then((m) => setCurrentUser(m.user)).catch(() => {})
    }).catch(() => {})
    const onAuthRequired = () => { setCurrentUser(null); setLoginMode('login'); setLoginOpen(true) }
    window.addEventListener('auth:required', onAuthRequired)
    const parse = () => {
      const m = location.hash.match(/^#\/job\/(.+)$/)
      if (m) {
        setJobId(m[1])
        setTab('job')
      } else if (location.hash === '#/history') setTab('history')
      else if (location.hash === '#/presets') setTab('presets')
      else if (location.hash === '#/characters') { setCharactersOpen(true) }
      else { setTab('create'); setJobId(null) }
    }
    parse()
    window.addEventListener('hashchange', parse)
    return () => {
      window.removeEventListener('hashchange', parse)
      window.removeEventListener('auth:required', onAuthRequired)
    }
  }, [])

  function openJob(id: string) {
    setJobId(id)
    setTab('job')
    location.hash = `#/job/${id}`
  }

  function goHome() {
    location.hash = ''
    setTab('create')
  }

  return (
    <ErrorBoundary>
      <ToastProvider>
        <div className="min-h-screen bg-bg text-ink flex flex-col">
        <Navbar
          tab={tab}
          setTab={(t) => {
            setTab(t)
            if (t === 'create') location.hash = ''
            if (t === 'history') location.hash = '#/history'
            if (t === 'presets') location.hash = '#/presets'
          }}
          onOpenSettings={() => setSettingsOpen(true)}
          onOpenPreflight={() => setPreflightOpen(true)}
          onOpenCharacters={() => setCharactersOpen(true)}
          onOpenConcert={() => setConcertOpen(true)}
          preflightOk={preflightOk}
          currentUser={currentUser}
          authRequired={authRequired}
          onOpenLogin={(m) => { setLoginMode(m || 'login'); setLoginOpen(true) }}
          onLogout={() => { api.authLogout(); setCurrentUser(null); setLoginMode('login'); setLoginOpen(true) }}
        />
        <main className="flex-1 pb-16">
          {tab === 'create' && (
            <CreatePage
              onCreated={openJob}
              onOpenConcert={() => setConcertOpen(true)}
              onOpenCharacters={() => setCharactersOpen(true)}
            />
          )}
          {tab === 'job' && jobId && <JobPage jobId={jobId} onBack={() => { setTab('history'); location.hash = '#/history' }} />}
          {tab === 'job' && !jobId && (
            <CreatePage
              onCreated={openJob}
              onOpenConcert={() => setConcertOpen(true)}
              onOpenCharacters={() => setCharactersOpen(true)}
            />
          )}
          {tab === 'history' && <HistoryPage onOpen={openJob} onNew={goHome} />}
          {tab === 'presets' && (
            <div className="max-w-7xl mx-auto px-4 py-8">
              <PresetsManager onSelect={goHome} />
            </div>
          )}
        </main>
        <footer className="border-t border-white/5 py-4 text-center text-xs font-mono text-inkmuted">
          JimVids • local faceless-video factory • ComfyUI + LTX 2.5 • Qwen • ElevenLabs • RTX 3090
        </footer>
        <SettingsModal open={settingsOpen} onClose={() => setSettingsOpen(false)} />
        <PreflightModal
          open={preflightOpen}
          onClose={() => {
            setPreflightOpen(false)
            api.preflight().then((r) => setPreflightOk(r.ok)).catch(() => {})
          }}
        />
        <CharactersManager open={charactersOpen} onClose={() => setCharactersOpen(false)} />
        <ConcertModal open={concertOpen} onClose={() => setConcertOpen(false)} onCreated={openJob} />
        <LoginModal
          open={loginOpen}
          onClose={() => setLoginOpen(false)}
          onSuccess={(u) => setCurrentUser(u)}
          initialMode={loginMode}
        />
        </div>
      </ToastProvider>
    </ErrorBoundary>
  )
}
