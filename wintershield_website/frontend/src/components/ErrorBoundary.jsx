import { Component } from 'react'
import { AlertTriangle, RotateCcw } from 'lucide-react'

export default class ErrorBoundary extends Component {
  constructor(props) {
    super(props)
    this.state = { hasError: false, error: null }
  }

  static getDerivedStateFromError(error) {
    return { hasError: true, error }
  }

  componentDidCatch(error, info) {
    console.error('WinterShield UI ErrorBoundary caught:', error, info)
  }

  handleReset = () => {
    this.setState({ hasError: false, error: null })
  }

  render() {
    if (this.state.hasError) {
      return (
        <div className="min-h-screen bg-[#0b1120] text-slate-200 flex items-center justify-center p-6">
          <div className="card max-w-lg w-full p-6 space-y-4 border-rose-500/40">
            <div className="flex items-center gap-3 text-rose-300">
              <AlertTriangle className="w-6 h-6 shrink-0" />
              <div>
                <h1 className="text-lg font-semibold text-white">Interface Recovery</h1>
                <p className="text-xs text-slate-400">WinterShield AI encountered an unexpected rendering error.</p>
              </div>
            </div>
            <pre className="text-xs font-mono bg-[#0b1120] border border-slate-800 rounded-lg p-3 overflow-x-auto text-rose-200/90">
              {this.state.error?.message || 'Unknown UI error'}
            </pre>
            <div className="flex items-center gap-3">
              <button type="button" onClick={this.handleReset} className="btn btn-primary">
                <RotateCcw className="w-4 h-4" />
                Reset View
              </button>
              <button
                type="button"
                onClick={() => window.location.reload()}
                className="btn btn-ghost"
              >
                Reload Page
              </button>
            </div>
          </div>
        </div>
      )
    }

    return this.props.children
  }
}
