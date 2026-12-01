import React, { useState, useEffect, useRef } from 'react'
import './LicenseModal.css'

export default function LicenseModal({
  isOpen = true,
  onSuccess,
  onClose,
  isStandalone = true,
  initialHardware = null
}) {
  const initialMac = initialHardware?.FormattedMac || initialHardware?.MacAddress || ''
  const [hardware, setHardware] = useState(initialHardware)
  const [macAddress, setMacAddress] = useState(initialMac)

  const [licenseStatus, setLicenseStatus] = useState('License Inactive / Expired')
  const [daysRemaining, setDaysRemaining] = useState(0)
  const [isLicensed, setIsLicensed] = useState(false)
  const [warningMsg, setWarningMsg] = useState('')
  const [licenseKeyInput, setLicenseKeyInput] = useState('')
  const [isValidating, setIsValidating] = useState(false)
  const [isActivating, setIsActivating] = useState(false)
  const [isFetchingHardware, setIsFetchingHardware] = useState(false)
  const [isSendingToAdmin, setIsSendingToAdmin] = useState(false)
  const [fetchedRequestText, setFetchedRequestText] = useState('')
  const [sentAdminMsg, setSentAdminMsg] = useState('')
  const [sentAdminEmail, setSentAdminEmail] = useState('')
  const [verificationResult, setVerificationResult] = useState(null)
  const [toast, setToast] = useState(null)

  const fileInputRef = useRef(null)
  const toastTimerRef = useRef(null)

  function showToast(type, text) {
    setToast({ type, text })
    if (toastTimerRef.current) {
      clearTimeout(toastTimerRef.current)
    }
    toastTimerRef.current = setTimeout(() => {
      setToast(null)
    }, 3500)
  }

  useEffect(() => {
    return () => {
      if (toastTimerRef.current) {
        clearTimeout(toastTimerRef.current)
      }
    }
  }, [])

  useEffect(() => {
    if (!isOpen) return
    let cancelled = false
    let retryTimer = null

    async function initStatus() {
      const ok = await fetchStatus()
      if (!ok && !cancelled) {
        retryTimer = setTimeout(initStatus, 1500)
      }
    }

    initStatus()
    return () => {
      cancelled = true
      if (retryTimer) clearTimeout(retryTimer)
    }
  }, [isOpen])

  function applyStatusToState(data, explicitValid = null) {
    const validFlag = explicitValid !== null ? Boolean(explicitValid) : Boolean(data.is_licensed)
    const details = data.details && typeof data.details === 'object' ? data.details : {}

    if (data.hardware) {
      setHardware(data.hardware)
      const detectedMac = data.hardware.FormattedMac || data.hardware.MacAddress || ''
      if (detectedMac) {
        setMacAddress(detectedMac)
      }
    }

    setVerificationResult({
      state: validFlag ? 'valid' : 'invalid',
      licenseId: details.license_id || null,
      product: details.product || null,
      expiry: details.expiry || null,
      fingerprint: details.fingerprint || null,
      signatureValid: Boolean(details.signature_valid),
      fingerprintMatch: Boolean(details.fingerprint_match),
      expirationValid: Boolean(details.expiration_valid),
      algorithm: details.algorithm || 'RSA-3072',
      signaturePreview: details.signed_license?.Signature || ''
    })
  }

  async function fetchStatus() {
    try {
      const res = await fetch('/api/license/status')
      if (res.ok) {
        let data = {}
        try {
          data = await res.json()
        } catch (e) {
          data = {}
        }

        const licensedNow = Boolean(data.is_licensed)
        setIsLicensed(licensedNow)
        setDaysRemaining(typeof data.days_remaining === 'number' ? data.days_remaining : 0)

        if (data.status) {
          setLicenseStatus(String(data.status))
        } else if (licensedNow) {
          setLicenseStatus('License Active & Verified')
        } else {
          setLicenseStatus('License Inactive / Expired')
        }

        if (!licensedNow && data.message && !/restricted/i.test(data.message)) {
          setWarningMsg(String(data.message))
        } else if (licensedNow) {
          setWarningMsg('')
        }

        applyStatusToState(data, licensedNow)

        if (isStandalone && licensedNow && onSuccess) {
          onSuccess(data)
        }
        return true
      }
    } catch (err) {
      console.warn('Could not fetch license status:', err)
    }
    return false
  }

  function formatHardwareRequestBlock(hw) {
    if (!hw || typeof hw !== 'object') return ''
    const macRaw = String(hw.MacAddress || hw.FormattedMac || '').replace(/[:-]/g, '').trim().toUpperCase() || 'UNKNOWN'
    const sysUuid = String(hw.SystemUuid || 'UNKNOWN_UUID').trim()
    const mb = String(hw.MotherboardSerial || 'UNKNOWN_MB').trim()
    const bios = String(hw.BiosSerial || 'UNKNOWN_BIOS').trim()
    const disk = String(hw.DiskSerial || 'UNKNOWN_DISK').trim()
    const fp = String(hw.Fingerprint || '').trim().toUpperCase()
    return [
      '==========================================',
      '      HARDWARE MACHINE REQUEST GENERATED   ',
      '==========================================',
      `MAC Address:         ${macRaw}`,
      `System UUID:         ${sysUuid}`,
      `Motherboard Serial:  ${mb}`,
      `BIOS Serial:         ${bios}`,
      `Disk Serials:        ${disk}`,
      `SHA-256 Fingerprint: ${fp}`,
      '------------------------------------------'
    ].join('\n')
  }

  async function copyTextToClipboard(textVal) {
    if (navigator.clipboard && navigator.clipboard.writeText) {
      try {
        await navigator.clipboard.writeText(textVal)
        return true
      } catch {
        // fallback below
      }
    }
    try {
      const ta = document.createElement('textarea')
      ta.value = textVal
      ta.style.position = 'fixed'
      ta.style.opacity = '0'
      document.body.appendChild(ta)
      ta.select()
      const ok = document.execCommand('copy')
      document.body.removeChild(ta)
      return Boolean(ok)
    } catch {
      return false
    }
  }

  async function sendHardwareRequestToAdmin(hwPayload, reqTextPayload, { quietSuccess = false } = {}) {
    const reqText = reqTextPayload || formatHardwareRequestBlock(hwPayload)
    if (!reqText) {
      showToast('warning', 'Please click Fetch first to gather machine hardware details.')
      return false
    }
    try {
      setIsSendingToAdmin(true)
      const res = await fetch('/api/license/send-to-admin', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          hardware: hwPayload || undefined,
          request_text: reqText
        })
      })
      const data = await res.json().catch(() => ({}))
      if (!res.ok || !data?.success) {
        showToast('error', data?.detail || data?.message || 'Failed to send hardware request to admin.')
        return false
      }
      if (data?.hardware) {
        setHardware(data.hardware)
      }
      if (data?.request_text) {
        setFetchedRequestText(data.request_text)
      }
      setSentAdminEmail(data?.admin_email || '')
      setSentAdminMsg(data?.message || 'Hardware request sent to admin for license generation.')
      if (!quietSuccess) {
        showToast('success', data?.message || 'Hardware request sent to admin.')
      }
      return true
    } catch (err) {
      showToast('error', getFriendlyNetworkError(err))
      return false
    } finally {
      setIsSendingToAdmin(false)
    }
  }

  async function handleFetchHardware() {
    try {
      setIsFetchingHardware(true)
      setSentAdminMsg('')
      const res = await fetch('/api/license/fetch-hardware', { method: 'POST' })
      if (!res.ok) {
        const errData = await res.json().catch(() => ({}))
        showToast('error', errData?.detail || 'Failed to fetch host hardware details.')
        return
      }
      const data = await res.json()
      const hw = data?.hardware || null
      if (hw) {
        setHardware(hw)
        const detectedMac = hw.FormattedMac || hw.MacAddress || ''
        if (detectedMac) setMacAddress(detectedMac)
      }
      const reqBlock = (data?.request_text && String(data.request_text).trim())
        ? String(data.request_text).trim()
        : formatHardwareRequestBlock(hw)
      if (reqBlock) {
        setFetchedRequestText(reqBlock)
        const sent = await sendHardwareRequestToAdmin(hw, reqBlock, { quietSuccess: true })
        if (sent) {
          showToast('success', 'System hardware parameters fetched and sent to admin for license generation.')
        } else {
          showToast('warning', 'System hardware parameters fetched, but sending to admin failed.')
        }
      } else {
        showToast('warning', 'Hardware details fetched, but machine info was incomplete.')
      }
    } catch (err) {
      showToast('error', getFriendlyNetworkError(err))
    } finally {
      setIsFetchingHardware(false)
    }
  }

  async function handleCopyRequest() {
    if (!fetchedRequestText) return
    const ok = await copyTextToClipboard(fetchedRequestText)
    if (ok) {
      showToast('success', 'Hardware machine request copied to clipboard.')
    } else {
      showToast('error', 'Could not copy hardware machine request automatically.')
    }
  }

  function handleDownloadRequest() {
    const content = fetchedRequestText || formatHardwareRequestBlock(hardware)
    if (!content) return
    const blob = new Blob([content + '\n'], { type: 'text/plain;charset=utf-8' })
    const url = URL.createObjectURL(blob)
    const a = document.createElement('a')
    a.href = url
    a.download = 'machine_request.txt'
    document.body.appendChild(a)
    a.click()
    document.body.removeChild(a)
    URL.revokeObjectURL(url)
    showToast('success', 'Downloaded machine_request.txt')
  }

  async function handleSendToAdmin() {
    await sendHardwareRequestToAdmin(hardware, fetchedRequestText)
  }

  async function handleCopyMac() {
    let macToCopy = macAddress || hardware?.FormattedMac || hardware?.MacAddress
    if (!macToCopy || macToCopy === '—') {
      try {
        const res = await fetch('/api/license/fetch-hardware', { method: 'POST' })
        if (res.ok) {
          const data = await res.json()
          if (data?.hardware) {
            setHardware(data.hardware)
            macToCopy = data.hardware.FormattedMac || data.hardware.MacAddress
            if (macToCopy) setMacAddress(macToCopy)
          }
        }
      } catch {
        // ignore backend startup error
      }
    }

    if (!macToCopy || macToCopy === '—') {
      showToast('warning', 'Host MAC address is not available yet.')
      return
    }

    const ok = await copyTextToClipboard(macToCopy)
    if (ok) {
      showToast('success', 'MAC address copied: ' + macToCopy)
    } else {
      showToast('error', 'Could not copy MAC address automatically.')
    }
  }

  function handleFileSelected(file) {
    if (!file) return
    const reader = new FileReader()
    reader.onload = (e) => {
      const content = e?.target?.result
      if (typeof content === 'string' && content.trim()) {
        setLicenseKeyInput(content.trim())
        showToast('success', `Loaded "${file.name}"`)
      } else {
        showToast('error', 'The selected file is empty.')
      }
    }
    reader.onerror = () => {
      showToast('error', 'Error reading the uploaded file.')
    }
    reader.readAsText(file)
  }

  function onFileInputChange(e) {
    const file = e.target.files?.[0]
    if (file) {
      handleFileSelected(file)
    }
    e.target.value = ''
  }

  function getFriendlyNetworkError(err) {
    const msg = err?.message || 'Unable to connect to server'
    return /failed to fetch|networkerror/i.test(msg)
      ? 'Backend service is still starting up. Please wait a few seconds and try again.'
      : msg
  }

  async function handleValidate() {
    if (!licenseKeyInput.trim()) {
      showToast('warning', 'Please paste the signed license key string first.')
      return
    }

    try {
      setIsValidating(true)
      const res = await fetch('/api/license/validate', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          license_key: licenseKeyInput.trim()
        })
      })
      let data = {}
      try {
        data = await res.json()
      } catch (e) {
        data = {}
      }

      const validNow = Boolean(res.ok && data.valid)
      const msgText = data.message || (data.detail ? String(data.detail) : 'Validation failed')
      applyStatusToState(data, validNow)

      if (validNow) {
        setWarningMsg('')
        showToast('success', 'License key validated successfully. Click Activate License to unlock.')
      } else {
        setWarningMsg(msgText)
        showToast('error', msgText)
      }
    } catch (err) {
      const friendly = getFriendlyNetworkError(err)
      setWarningMsg(friendly)
      showToast('error', 'Validation error: ' + friendly)
    } finally {
      setIsValidating(false)
    }
  }

  async function handleActivate() {
    if (!licenseKeyInput.trim()) {
      showToast('warning', 'Please paste the signed license key string or upload a file first.')
      return
    }

    try {
      setIsActivating(true)
      const res = await fetch('/api/license/activate', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          license_key: licenseKeyInput.trim()
        })
      })
      let data = {}
      try {
        data = await res.json()
      } catch (e) {
        data = {}
      }

      if (res.ok && data.success) {
        setIsLicensed(true)
        setWarningMsg('')
        applyStatusToState(data, true)

        const expRaw = data.details?.expiry
        let expShort = ''
        let remDays = 365
        if (expRaw) {
          try {
            const expDt = new Date(expRaw)
            if (!isNaN(expDt.getTime())) {
              expShort = expDt.toISOString().slice(0, 10)
              const diff = expDt.getTime() - Date.now()
              remDays = diff > 0 ? Math.ceil(diff / (1000 * 60 * 60 * 24)) : 0
            }
          } catch (e) {}
        }
        setLicenseStatus(expShort ? `License Active until ${expShort}` : 'License Active & Verified')
        setDaysRemaining(remDays)
        showToast('success', 'License activated! Unlocking application...')
        if (onSuccess) {
          setTimeout(() => {
            onSuccess(data)
          }, 500)
        }
      } else {
        const errMsg = data.message || (data.detail ? String(data.detail) : 'Invalid license')
        const cleanStatus = String(errMsg).replace(/^License verification failed:\s*/i, '')
        setLicenseStatus(cleanStatus)
        setWarningMsg(cleanStatus)
        setDaysRemaining(0)
        applyStatusToState(data, false)
        showToast('error', cleanStatus)
      }
    } catch (err) {
      const friendly = getFriendlyNetworkError(err)
      setWarningMsg(friendly)
      showToast('error', 'Error activating license: ' + friendly)
    } finally {
      setIsActivating(false)
    }
  }

  function formatExpiry(raw) {
    if (!raw) return 'N/A'
    try {
      const dt = new Date(raw)
      if (!isNaN(dt.getTime())) {
        return dt.toISOString().slice(0, 10)
      }
    } catch {}
    return String(raw)
  }

  if (!isOpen) return null

  const resState = verificationResult?.state || (isLicensed ? 'valid' : 'invalid')
  const resDetails = verificationResult || {}
  const targetMacDisplay = resDetails.fingerprint
    ? `${macAddress || 'Host'} (${resDetails.fingerprint.slice(0, 12)}...)`
    : 'N/A'
  const sigAlg = resDetails.algorithm || 'RSA-3072'

  return (
    <div className={`license-modal-overlay ${isStandalone ? 'standalone' : ''}`}>
      {toast && (
        <div
          style={{
            position: 'fixed',
            top: 18,
            left: '50%',
            transform: 'translateX(-50%)',
            zIndex: 1000001,
            padding: '10px 18px',
            borderRadius: 999,
            fontSize: 13,
            fontWeight: 600,
            boxShadow: '0 8px 24px rgba(15, 23, 42, 0.22)',
            backgroundColor:
              toast.type === 'error'
                ? '#fef2f2'
                : toast.type === 'warning'
                  ? '#fffbeb'
                  : '#ecfdf5',
            color:
              toast.type === 'error'
                ? '#b91c1c'
                : toast.type === 'warning'
                  ? '#b45309'
                  : '#15803d',
            border:
              toast.type === 'error'
                ? '1px solid #fecaca'
                : toast.type === 'warning'
                  ? '1px solid #fde68a'
                  : '1px solid #bbf7d0',
            fontFamily: '-apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif'
          }}
        >
          {toast.text}
        </div>
      )}

      <div className="license-modal-card">
        {/* Top Crimson / Emerald Header Banner */}
        <div className={`license-header-banner ${isLicensed ? 'is-valid' : ''}`}>
          <div className="license-header-top-row">
            <div className="license-header-title">
              <svg
                className="license-header-icon"
                width="20"
                height="20"
                viewBox="0 0 24 24"
                fill="currentColor"
              >
                {isLicensed ? (
                  <path d="M12 2a10 10 0 1 0 10 10A10 10 0 0 0 12 2zm-1.2 14.2-3.5-3.5 1.4-1.4 2.1 2.1 4.8-4.8 1.4 1.4z" />
                ) : (
                  <path d="M12 2 1 21h22L12 2zm1 15h-2v-2h2v2zm0-4h-2v-4h2v4z" />
                )}
              </svg>
              <span>{isLicensed ? 'Software License Activated' : 'Software License Required'}</span>
            </div>
            {!isStandalone && onClose && (
              <button
                type="button"
                className="license-header-close"
                onClick={onClose}
                title="Close"
              >
                ×
              </button>
            )}
          </div>
          <div className="license-header-subtitle">
            {isLicensed
              ? 'Hardware-locked license is verified and active on this workstation.'
              : 'System access restricted until a valid license key is activated.'}
          </div>
        </div>

        {/* Card Body */}
        <div className="license-body">
          {/* 1. Host Machine System MAC Address */}
          <div className="license-mac-section">
            <div className="license-section-label">
              HOST MACHINE SYSTEM MAC ADDRESS
            </div>
            <div className="license-mac-controls-row">
              <div className="license-mac-display-box">
                {macAddress || 'Detecting...'}
              </div>
              <div className="license-mac-btn-group">
                <button
                  type="button"
                  className="license-btn-fetch-hw"
                  onClick={handleFetchHardware}
                  disabled={isFetchingHardware}
                >
                  <svg
                    width="13"
                    height="13"
                    viewBox="0 0 24 24"
                    fill="none"
                    stroke="currentColor"
                    strokeWidth="2.1"
                    strokeLinecap="round"
                    strokeLinejoin="round"
                  >
                    <polyline points="23 4 23 10 17 10" />
                    <polyline points="1 20 1 14 7 14" />
                    <path d="M3.51 9a9 9 0 0 1 14.85-3.36L23 10M1 14l4.64 4.36A9 9 0 0 0 20.49 15" />
                  </svg>
                  <span>{isFetchingHardware ? 'Fetching...' : 'Fetch'}</span>
                </button>
                <button
                  type="button"
                  className="license-btn-copy-mac"
                  onClick={handleCopyMac}
                >
                  <svg
                    width="13"
                    height="13"
                    viewBox="0 0 24 24"
                    fill="none"
                    stroke="currentColor"
                    strokeWidth="2.1"
                    strokeLinecap="round"
                    strokeLinejoin="round"
                  >
                    <rect x="9" y="9" width="13" height="13" rx="2" ry="2" />
                    <path d="M5 15H4a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2h9a2 2 0 0 1 2 2v1" />
                  </svg>
                  <span>Copy MAC</span>
                </button>
              </div>
            </div>

            {fetchedRequestText && (
              <div className="license-fetched-request-box">
                <pre className="license-fetched-pre">{fetchedRequestText}</pre>
                <div className="license-fetched-actions">
                  <button
                    type="button"
                    className="license-btn-send-admin"
                    onClick={handleSendToAdmin}
                    disabled={isSendingToAdmin}
                  >
                    {isSendingToAdmin ? 'Sending...' : 'Send to Admin'}
                  </button>
                  <button
                    type="button"
                    className="license-btn-secondary-sm"
                    onClick={handleCopyRequest}
                  >
                    Copy Request
                  </button>
                  <button
                    type="button"
                    className="license-btn-secondary-sm"
                    onClick={handleDownloadRequest}
                  >
                    Download .txt
                  </button>
                  {sentAdminEmail && (
                    <a
                      className="license-btn-secondary-sm"
                      href={`mailto:${encodeURIComponent(sentAdminEmail)}?subject=${encodeURIComponent('GMS Hardware Machine Request')}&body=${encodeURIComponent(fetchedRequestText)}`}
                    >
                      Open Email
                    </a>
                  )}
                </div>
                {sentAdminMsg && (
                  <div className="license-sent-admin-note">✓ {sentAdminMsg}</div>
                )}
              </div>
            )}
          </div>

          {/* 2. Current Status Pill */}
          <div className={`license-status-bar ${isLicensed ? 'valid' : ''}`}>
            <div className="license-status-left">
              <span className="license-status-prefix">Current Status:</span>
              <span className={`license-status-text ${isLicensed ? 'valid' : 'expired'}`}>
                {isLicensed ? '✓' : '✕'} {licenseStatus}
              </span>
            </div>
            <div className="license-status-right">
              {daysRemaining} {daysRemaining === 1 ? 'day' : 'days'} remaining
            </div>
          </div>

          {/* 3. Validation Warning Box (when applicable) */}
          {warningMsg && (
            <div className="license-warning-box">
              <svg
                className="license-warning-icon"
                width="15"
                height="15"
                viewBox="0 0 24 24"
                fill="currentColor"
              >
                <path d="M12 2 1 21h22L12 2zm1 15h-2v-2h2v2zm0-4h-2v-4h2v4z" />
              </svg>
              <div>
                <strong>Validation Warning:</strong> {warningMsg}
              </div>
            </div>
          )}

          {/* 4. Enter / Paste License Key String */}
          <div className="license-paste-section">
            <div className="license-paste-header">
              <label className="license-paste-title">
                Enter / Paste Encrypted License Key String:
              </label>
              <div>
                <input
                  type="file"
                  ref={fileInputRef}
                  style={{ display: 'none' }}
                  accept=".json,.txt"
                  onChange={onFileInputChange}
                />
                <button
                  type="button"
                  className="license-btn-upload-link"
                  onClick={() => fileInputRef.current?.click()}
                >
                  Upload file
                </button>
              </div>
            </div>
            <textarea
              className="license-signed-textarea"
              rows={4}
              placeholder="Paste the signed license JSON or license key string here"
              value={licenseKeyInput}
              onChange={(e) => setLicenseKeyInput(e.target.value)}
            />
          </div>

          {/* 5. Validate & Activate Action Buttons */}
          <div className="license-actions-row">
            <button
              type="button"
              className="license-btn-validate"
              onClick={handleValidate}
              disabled={isValidating || isActivating}
            >
              <svg
                width="14"
                height="14"
                viewBox="0 0 24 24"
                fill="none"
                stroke="currentColor"
                strokeWidth="2.3"
                strokeLinecap="round"
                strokeLinejoin="round"
              >
                <circle cx="11" cy="11" r="8" />
                <line x1="21" y1="21" x2="16.65" y2="16.65" />
              </svg>
              <span>{isValidating ? 'Validating...' : 'Validate License'}</span>
            </button>

            <button
              type="button"
              className="license-btn-activate"
              onClick={handleActivate}
              disabled={isActivating || isValidating}
            >
              <svg
                width="14"
                height="14"
                viewBox="0 0 24 24"
                fill="none"
                stroke="currentColor"
                strokeWidth="2.2"
                strokeLinecap="round"
                strokeLinejoin="round"
              >
                <path d="M21 2l-2 2m-7.61 7.61a5.5 5.5 0 1 1-7.778 7.778 5.5 5.5 0 0 1 7.777-7.777zm0 0L15.5 7.5m0 0l3 3L22 7l-3-3m-3.5 3.5L19 4" />
              </svg>
              <span>{isActivating ? 'Activating...' : 'Activate License'}</span>
            </button>
          </div>

          {/* 6. Decrypted License Verification Results */}
          <div className="license-results-card">
            <div className="license-results-header">
              <span className="license-results-title">
                Decrypted License Verification Results
              </span>
              <span
                className={`license-result-pill ${
                  resState === 'valid' ? 'valid' : 'invalid'
                }`}
              >
                {resState === 'valid' ? 'VALID LICENSE' : 'INVALID LICENSE'}
              </span>
            </div>

            <div className="license-results-table">
              <div className="license-result-row">
                <div className="license-result-key">License ID</div>
                <div className="license-result-val">
                  {resDetails.licenseId || 'N/A'}
                </div>
              </div>

              <div className="license-result-row">
                <div className="license-result-key">Product</div>
                <div className="license-result-val">
                  {resDetails.product || 'N/A'}
                </div>
              </div>

              <div className="license-result-row">
                <div className="license-result-key">Target MAC Address</div>
                <div className="license-result-val">
                  <div className="license-result-inline">
                    <span>{targetMacDisplay}</span>
                    <span
                      className={`license-inline-badge ${
                        resDetails.fingerprintMatch ? 'match' : 'mismatch'
                      }`}
                    >
                      {resDetails.fingerprintMatch ? 'Host Match ✓' : 'Host Mismatch ✕'}
                    </span>
                  </div>
                </div>
              </div>

              <div className="license-result-row">
                <div className="license-result-key">Expiration Date</div>
                <div className="license-result-val">
                  {formatExpiry(resDetails.expiry)}
                </div>
              </div>

              <div className="license-result-row">
                <div className="license-result-key">{sigAlg} Signature</div>
                <div className="license-result-val">
                  <span
                    className={
                      resDetails.signatureValid ? 'license-check-pass' : 'license-check-fail'
                    }
                  >
                    {resDetails.signatureValid
                      ? '✓ Valid Signature'
                      : '✕ Invalid / Tampered Signature'}
                  </span>
                  <span className="license-mono-sub">
                    {resDetails.signaturePreview
                      ? `${resDetails.signaturePreview.slice(0, 44)}...`
                      : 'N/A'}
                  </span>
                </div>
              </div>

              <div className="license-result-row">
                <div className="license-result-key">SHA-256 Hash Checksum</div>
                <div className="license-result-val">
                  <span
                    className={
                      resDetails.fingerprintMatch ? 'license-check-pass' : 'license-check-fail'
                    }
                  >
                    {resDetails.fingerprintMatch
                      ? '✓ SHA-256 Hardware Match'
                      : '✕ SHA-256 Hash Mismatch'}
                  </span>
                  <span className="license-mono-sub">
                    {resDetails.fingerprint
                      ? `${resDetails.fingerprint.slice(0, 44)}...`
                      : 'N/A'}
                  </span>
                </div>
              </div>
            </div>
          </div>
        </div>
      </div>
    </div>
  )
}
