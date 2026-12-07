import React from 'react'
import ReactDOM from 'react-dom/client'
import App from './App.jsx'
import { ThemeProvider } from './lib/theme.jsx'
import './index.css'

class ErrorBoundary extends React.Component {
  constructor(props) {
    super(props)
    this.state = { hasError: false, error: null }
  }
  static getDerivedStateFromError(error) {
    return { hasError: true, error }
  }
  componentDidCatch(error, info) {
    console.error('[ErrorBoundary]', error, info)
  }
  render() {
    if (this.state.hasError) {
      return (
        <div className="p-6 m-6 rounded-2xl border bg-[#fdecec] border-[#ec2227] text-[#b91c1c] font-mono text-xs whitespace-pre-wrap">
          <div className="font-bold text-sm mb-2">Đã xảy ra lỗi khi hiển thị giao diện</div>
          <div>{this.state.error?.message}</div>
          <div className="mt-2 opacity-70">{this.state.error?.stack}</div>
        </div>
      )
    }
    return this.props.children
  }
}

ReactDOM.createRoot(document.getElementById('root')).render(
  <React.StrictMode>
    <ErrorBoundary>
      <ThemeProvider>
        <App />
      </ThemeProvider>
    </ErrorBoundary>
  </React.StrictMode>,
)
