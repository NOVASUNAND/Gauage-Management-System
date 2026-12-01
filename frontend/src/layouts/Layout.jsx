import React, { useEffect, useState } from 'react'
import { Outlet, Link, useLocation, useNavigate } from 'react-router-dom'
import { HomeOutlined } from '@ant-design/icons'
import LicenseModal from '../components/LicenseModal.jsx'

class LicenseErrorBoundary extends React.Component {
  constructor(props) {
    super(props)
    this.state = { hasError: false }
  }
  static getDerivedStateFromError() {
    return { hasError: true }
  }
  componentDidCatch(error, info) {
    console.error('License UI ErrorBoundary caught:', error, info)
  }
  render() {
    if (this.state.hasError) {
      return (
        <div style={{ minHeight: '100vh', width: '100vw', backgroundColor: '#f3f5f4' }}>
          <LicenseModal
            key="recovered-license-modal"
            isOpen={true}
            onSuccess={this.props.onSuccess}
            isStandalone={true}
          />
        </div>
      )
    }
    return this.props.children
  }
}

export default function Layout() {
  const location = useLocation()
  const navigate = useNavigate()
  const normalizedPath = location.pathname.replace(/\/+$/, '').toLowerCase()
  const isLogin = location.pathname === '/'
  const isLicenseRoute = normalizedPath === '/license'
  const [isLicensed, setIsLicensed] = useState(false)
  const [checkingLicense, setCheckingLicense] = useState(true)
  const [allowSkipCheck, setAllowSkipCheck] = useState(false)
  const [hardware, setHardware] = useState(null)

  useEffect(() => {
    document.documentElement.setAttribute('data-theme', 'light')
    try {
      localStorage.setItem('theme', 'light')
    } catch (e) {
      // ignore storage errors
    }
    checkLicense(true)

    const skipTimer = setTimeout(() => {
      setAllowSkipCheck(true)
    }, 2000)

    const handleLocked = () => {
      setIsLicensed(false)
    }

    window.addEventListener('license-locked', handleLocked)

    const heartbeatInterval = setInterval(() => {
      checkLicense(false)
    }, 30000)

    return () => {
      clearTimeout(skipTimer)
      window.removeEventListener('license-locked', handleLocked)
      clearInterval(heartbeatInterval)
    }
  }, [])

  async function checkLicense(isInitial = false) {
    const isTauriApp =
      typeof window !== 'undefined' &&
      Boolean(window.__TAURI_INTERNALS__ || window.__TAURI_IPC__)
    let attempts = 0
    const maxAttempts = isInitial ? (isTauriApp ? 50 : 6) : 1
    while (attempts < maxAttempts) {
      try {
        const res = await fetch('/api/license/status')
        if (res.ok) {
          let data = {}
          try {
            data = await res.json()
          } catch (e) {
            data = {}
          }
          if (data.hardware) {
            setHardware(data.hardware)
          }
          setIsLicensed(Boolean(data.is_licensed))
          setCheckingLicense(false)
          return
        }
      } catch (err) {
        // Backend starting up, retry
      }
      attempts++
      if (attempts < maxAttempts) {
        await new Promise((r) => setTimeout(r, 500))
      }
    }
    if (!isInitial) {
      return
    }
    setIsLicensed(false)
    setCheckingLicense(false)
  }

  function handleLicenseSuccess() {
    setIsLicensed(true)
    if (isLicenseRoute) {
      navigate('/')
    }
  }

  // 1. Direct /license route always renders the License page immediately
  if (isLicenseRoute) {
    return (
      <LicenseErrorBoundary onSuccess={handleLicenseSuccess}>
        <div style={{ minHeight: '100vh', width: '100vw', backgroundColor: '#353f4e' }}>
          <LicenseModal
            isOpen={true}
            onSuccess={handleLicenseSuccess}
            onClose={isLicensed ? () => navigate('/') : undefined}
            isStandalone={false}
            initialHardware={hardware}
          />
        </div>
      </LicenseErrorBoundary>
    )
  }

  // 2. Initial hardware & license check loader
  if (checkingLicense) {
    return (
      <div
        style={{
          minHeight: '100vh',
          width: '100vw',
          backgroundColor: '#353f4e',
          display: 'flex',
          flexDirection: 'column',
          alignItems: 'center',
          justifyContent: 'center',
          gap: 14,
          color: '#f8fafc',
          fontFamily: '-apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif'
        }}
      >
        <div style={{ fontSize: 17, fontWeight: 600, color: '#ffffff' }}>
          Verifying System License & Hardware Binding...
        </div>
        <div style={{ fontSize: 13, color: '#cbd5e1' }}>Gauge Management System</div>
        {allowSkipCheck && (
          <button
            type="button"
            onClick={() => setCheckingLicense(false)}
            style={{
              marginTop: 8,
              padding: '8px 16px',
              backgroundColor: '#1e293b',
              color: '#e2e8f0',
              border: '1px solid #475569',
              borderRadius: 6,
              fontSize: 12.5,
              fontWeight: 600,
              cursor: 'pointer'
            }}
          >
            Open License Page
          </button>
        )}
      </div>
    )
  }

  // 3. Strict License Barrier: If software is not verified & activated, show standalone License Activation window
  if (!isLicensed) {
    return (
      <LicenseErrorBoundary onSuccess={handleLicenseSuccess}>
        <div style={{ minHeight: '100vh', width: '100vw', backgroundColor: '#353f4e' }}>
          <LicenseModal
            isOpen={true}
            onSuccess={handleLicenseSuccess}
            isStandalone={true}
            initialHardware={hardware}
          />
        </div>
      </LicenseErrorBoundary>
    )
  }

  // 3. Software unlocked: Open the software normally
  return (
    <div style={{ minHeight: '100vh', width: '100%' }}>
      {!isLogin && (
        <div style={{ position: 'fixed', top: 16, left: 16, zIndex: 100, display: 'flex', gap: 12 }}>
          <Link to="/" className="link" aria-label="Home" title="Home" style={{ display: 'inline-flex', alignItems: 'center', gap: 6 }}>
            <HomeOutlined />
            <span>Home</span>
          </Link>
        </div>
      )}

      <Outlet />
    </div>
  )
}
