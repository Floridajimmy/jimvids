import React from 'react'

interface State {
  error: Error | null
}

export default class ErrorBoundary extends React.Component<{ children: React.ReactNode }, State> {
  state: State = { error: null }

  static getDerivedStateFromError(error: Error): State {
    return { error }
  }

  componentDidCatch(error: Error, info: React.ErrorInfo) {
    // Surface the crash in the console so it can be diagnosed
    console.error('[JimVids] UI crash:', error, info.componentStack)
  }

  render() {
    if (this.state.error) {
      return (
        <div className="min-h-screen bg-bg text-ink flex items-center justify-center p-6">
          <div className="max-w-md w-full bg-panel rounded-2xl border border-red-500/30 p-6 space-y-4 text-center">
            <h1 className="text-lg font-bold text-white">Something went wrong in the dashboard</h1>
            <p className="text-xs font-mono text-inkmuted break-words bg-black/40 p-3 rounded text-left">
              {this.state.error.message}
            </p>
            <div className="flex gap-2 justify-center font-mono text-xs">
              <button
                onClick={() => { this.setState({ error: null }); location.reload() }}
                className="px-4 py-2 rounded-xl bg-neon text-bg font-bold hover:brightness-110"
              >
                Reload
              </button>
              <button
                onClick={() => { location.hash = ''; location.reload() }}
                className="px-4 py-2 rounded-xl bg-panel2 border border-white/10 text-ink hover:text-white"
              >
                Go to create
              </button>
            </div>
          </div>
        </div>
      )
    }
    return this.props.children
  }
}
