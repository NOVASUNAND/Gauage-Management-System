import React, { useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import {
  UserOutlined,
  MailOutlined,
  LockOutlined,
  IdcardOutlined,
  EyeOutlined,
  EyeInvisibleOutlined,
  UserAddOutlined,
  ArrowLeftOutlined
} from '@ant-design/icons'

export default function AdminRegister() {
  const [username, setUsername] = useState('')
  const [email, setEmail] = useState('')
  const [employeeId, setEmployeeId] = useState('')
  const [password, setPassword] = useState('')
  const [confirmPassword, setConfirmPassword] = useState('')
  const [showPassword, setShowPassword] = useState(false)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')
  const [successMsg, setSuccessMsg] = useState('')
  const navigate = useNavigate()

  async function handleRegister(e) {
    if (e) e.preventDefault()
    setError('')
    setSuccessMsg('')

    const cleanUser = username.trim()
    const cleanEmail = email.trim()
    const cleanEmp = employeeId.trim()

    if (cleanUser.length < 3) {
      setError('Username must be at least 3 characters.')
      return
    }
    if (!cleanEmail || !cleanEmail.includes('@')) {
      setError('Please enter a valid email address.')
      return
    }
    if (password.length < 6) {
      setError('Password must be at least 6 characters.')
      return
    }
    if (password !== confirmPassword) {
      setError('Passwords do not match.')
      return
    }

    try {
      setLoading(true)
      const res = await fetch('/users', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          username: cleanUser,
          email: cleanEmail,
          password,
          role: 'admin',
          employee_id: cleanEmp || null
        })
      })
      const data = await res.json().catch(() => ({}))
      if (!res.ok) {
        const detail = typeof data?.detail === 'string'
          ? data.detail
          : Array.isArray(data?.detail)
            ? data.detail.map((d) => d?.msg).filter(Boolean).join(', ')
            : 'Registration failed.'
        throw new Error(detail || 'Registration failed.')
      }

      setSuccessMsg(`Admin account "${data?.username || cleanUser}" registered! Redirecting to Sign In...`)
      setTimeout(() => navigate('/'), 1500)
    } catch (err) {
      setError(err?.message || 'Unable to register admin account.')
    } finally {
      setLoading(false)
    }
  }

  return (
    <div style={{
      minHeight: '100vh',
      width: '100vw',
      display: 'flex',
      alignItems: 'center',
      justifyContent: 'center',
      background: 'linear-gradient(135deg, #1e293b 0%, #334155 100%)',
      padding: 20,
      fontFamily: '-apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif'
    }}>
      <div style={{
        width: '100%',
        maxWidth: 440,
        background: '#ffffff',
        borderRadius: 12,
        boxShadow: '0 20px 45px rgba(0,0,0,0.28)',
        padding: '32px 28px',
        boxSizing: 'border-box'
      }}>
        <div style={{ marginBottom: 22, textAlign: 'center' }}>
          <h1 style={{ margin: 0, fontSize: 22, fontWeight: 700, color: '#0f172a' }}>
            Admin Registration
          </h1>
          <p style={{ margin: '6px 0 0', fontSize: 13, color: '#64748b' }}>
            Create an administrator account for Gauge Inventory Management
          </p>
        </div>

        <form onSubmit={handleRegister}>
          <div style={{ marginBottom: 14 }}>
            <label htmlFor="reg-username" style={{ display: 'block', fontSize: 12, fontWeight: 600, color: '#334155', marginBottom: 6 }}>
              USERNAME *
            </label>
            <div style={{ position: 'relative', display: 'flex', alignItems: 'center' }}>
              <UserOutlined style={{ position: 'absolute', left: 12, color: '#94a3b8' }} />
              <input
                id="reg-username"
                type="text"
                placeholder="Enter admin username (min 3 chars)"
                value={username}
                onChange={(e) => setUsername(e.target.value)}
                style={{ width: '100%', padding: '10px 12px 10px 36px', borderRadius: 8, border: '1px solid #cbd5e1', fontSize: 14, boxSizing: 'border-box' }}
              />
            </div>
          </div>

          <div style={{ marginBottom: 14 }}>
            <label htmlFor="reg-email" style={{ display: 'block', fontSize: 12, fontWeight: 600, color: '#334155', marginBottom: 6 }}>
              EMAIL *
            </label>
            <div style={{ position: 'relative', display: 'flex', alignItems: 'center' }}>
              <MailOutlined style={{ position: 'absolute', left: 12, color: '#94a3b8' }} />
              <input
                id="reg-email"
                type="email"
                placeholder="admin@company.com"
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                style={{ width: '100%', padding: '10px 12px 10px 36px', borderRadius: 8, border: '1px solid #cbd5e1', fontSize: 14, boxSizing: 'border-box' }}
              />
            </div>
          </div>

          <div style={{ marginBottom: 14 }}>
            <label htmlFor="reg-employee-id" style={{ display: 'block', fontSize: 12, fontWeight: 600, color: '#334155', marginBottom: 6 }}>
              EMPLOYEE ID (OPTIONAL)
            </label>
            <div style={{ position: 'relative', display: 'flex', alignItems: 'center' }}>
              <IdcardOutlined style={{ position: 'absolute', left: 12, color: '#94a3b8' }} />
              <input
                id="reg-employee-id"
                type="text"
                placeholder="e.g. EMP-001"
                value={employeeId}
                onChange={(e) => setEmployeeId(e.target.value)}
                style={{ width: '100%', padding: '10px 12px 10px 36px', borderRadius: 8, border: '1px solid #cbd5e1', fontSize: 14, boxSizing: 'border-box' }}
              />
            </div>
          </div>

          <div style={{ marginBottom: 14 }}>
            <label htmlFor="reg-password" style={{ display: 'block', fontSize: 12, fontWeight: 600, color: '#334155', marginBottom: 6 }}>
              PASSWORD *
            </label>
            <div style={{ position: 'relative', display: 'flex', alignItems: 'center' }}>
              <LockOutlined style={{ position: 'absolute', left: 12, color: '#94a3b8' }} />
              <input
                id="reg-password"
                type={showPassword ? 'text' : 'password'}
                placeholder="Minimum 6 characters"
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                style={{ width: '100%', padding: '10px 36px', borderRadius: 8, border: '1px solid #cbd5e1', fontSize: 14, boxSizing: 'border-box' }}
              />
              <span
                onClick={() => setShowPassword(!showPassword)}
                style={{ position: 'absolute', right: 12, color: '#64748b', cursor: 'pointer' }}
              >
                {showPassword ? <EyeInvisibleOutlined /> : <EyeOutlined />}
              </span>
            </div>
          </div>

          <div style={{ marginBottom: 16 }}>
            <label htmlFor="reg-confirm-password" style={{ display: 'block', fontSize: 12, fontWeight: 600, color: '#334155', marginBottom: 6 }}>
              CONFIRM PASSWORD *
            </label>
            <div style={{ position: 'relative', display: 'flex', alignItems: 'center' }}>
              <LockOutlined style={{ position: 'absolute', left: 12, color: '#94a3b8' }} />
              <input
                id="reg-confirm-password"
                type={showPassword ? 'text' : 'password'}
                placeholder="Re-enter password"
                value={confirmPassword}
                onChange={(e) => setConfirmPassword(e.target.value)}
                style={{ width: '100%', padding: '10px 12px 10px 36px', borderRadius: 8, border: '1px solid #cbd5e1', fontSize: 14, boxSizing: 'border-box' }}
              />
            </div>
          </div>

          {error && (
            <div style={{ marginBottom: 14, padding: '10px 12px', borderRadius: 8, background: '#fef2f2', border: '1px solid #fecaca', color: '#b91c1c', fontSize: 13 }}>
              {error}
            </div>
          )}

          {successMsg && (
            <div style={{ marginBottom: 14, padding: '10px 12px', borderRadius: 8, background: '#f0fdf4', border: '1px solid #bbf7d0', color: '#15803d', fontSize: 13 }}>
              {successMsg}
            </div>
          )}

          <button
            type="submit"
            disabled={loading}
            style={{
              width: '100%',
              padding: '11px 16px',
              borderRadius: 8,
              border: 'none',
              background: '#2563eb',
              color: '#ffffff',
              fontSize: 14,
              fontWeight: 600,
              cursor: loading ? 'not-allowed' : 'pointer',
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'center',
              gap: 8
            }}
          >
            <UserAddOutlined />
            <span>{loading ? 'Registering Admin...' : 'Register Admin'}</span>
          </button>
        </form>

        <div style={{ marginTop: 16, textAlign: 'center' }}>
          <Link to="/" style={{ fontSize: 13, color: '#2563eb', textDecoration: 'none', display: 'inline-flex', alignItems: 'center', gap: 6 }}>
            <ArrowLeftOutlined />
            <span>Back to Sign In</span>
          </Link>
        </div>
      </div>
    </div>
  )
}
