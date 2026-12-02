import { createContext, useCallback, useContext, useState } from 'react'

export interface ToastMessage {
  id: number
  text: string
  kind?: 'ok' | 'err' | 'info'
}

interface ToastCtx {
  toast: (text: string, kind?: ToastMessage['kind']) => void
}

const ToastContext = createContext<ToastCtx>({ toast: () => {} })

export function ToastProvider({ children }: { children: React.ReactNode }) {
  const [toasts, setToasts] = useState<ToastMessage[]>([])

  const toast = useCallback((text: string, kind: ToastMessage['kind'] = 'ok') => {
    const id = Date.now() + Math.random()
    setToasts((t) => [...t, { id, text, kind }])
    setTimeout(() => setToasts((t) => t.filter((x) => x.id !== id)), 3400)
  }, [])

  return (
    <ToastContext.Provider value={{ toast }}>
      {children}
      <div className="fixed bottom-5 right-5 z-50 flex flex-col gap-2 pointer-events-none">
        {toasts.map((t) => {
          const color =
            t.kind === 'err'
              ? 'border-red-500/50 bg-red-950/90 text-red-200'
              : t.kind === 'info'
              ? 'border-neon/50 bg-cyan-950/90 text-cyan-200'
              : 'border-emerald-500/50 bg-emerald-950/90 text-emerald-200'
          return (
            <div
              key={t.id}
              className={`rounded-xl border px-4 py-2.5 text-xs font-semibold shadow-xl backdrop-blur animate-fade-in flex items-center gap-2 ${color}`}
            >
              <span>{t.kind === 'err' ? '✗' : t.kind === 'info' ? 'ℹ' : '✓'}</span>
              <span>{t.text}</span>
            </div>
          )
        })}
      </div>
    </ToastContext.Provider>
  )
}

export function useToast() {
  return useContext(ToastContext)
}
