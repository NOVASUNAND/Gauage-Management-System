import React, { useEffect, useState } from 'react'
import { Card, Table, Button, Input, InputNumber, Tag, Space, message, Modal } from 'antd'
import { ReloadOutlined, KeyOutlined, CopyOutlined, DownloadOutlined, SafetyCertificateOutlined } from '@ant-design/icons'

const getAuthHeaders = () => {
  const token = localStorage.getItem('token')
  const headers = { 'Content-Type': 'application/json' }
  if (token) {
    headers['Authorization'] = `Bearer ${token}`
  }
  return headers
}

export default function LicenseManager() {
  const [requests, setRequests] = useState([])
  const [loading, setLoading] = useState(false)
  const [generating, setGenerating] = useState(false)

  const [fingerprintInput, setFingerprintInput] = useState('')
  const [licenseIdInput, setLicenseIdInput] = useState('GMS-10001')
  const [productInput, setProductInput] = useState('GaugeManagement')
  const [daysInput, setDaysInput] = useState(365)
  const [selectedRequestId, setSelectedRequestId] = useState(null)

  const [generatedLicenseJson, setGeneratedLicenseJson] = useState('')
  const [previewRequestText, setPreviewRequestText] = useState('')

  async function loadRequests() {
    setLoading(true)
    try {
      const res = await fetch('/api/license/admin/requests', { headers: getAuthHeaders() })
      const data = await res.json().catch(() => ({}))
      if (res.ok && data?.success) {
        setRequests(Array.isArray(data.requests) ? data.requests : [])
      } else {
        message.error(data?.detail || 'Failed to load hardware machine requests.')
      }
    } catch {
      message.error('Unable to reach backend to load license requests.')
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    loadRequests()
  }, [])

  async function handleGenerate(fpOverride = null, reqIdOverride = null) {
    const fp = (fpOverride || fingerprintInput || '').trim().toUpperCase()
    if (!fp || fp.length !== 64) {
      message.warning('Please enter or select a valid 64-character SHA-256 machine fingerprint.')
      return
    }
    setGenerating(true)
    try {
      const res = await fetch('/api/license/admin/generate', {
        method: 'POST',
        headers: getAuthHeaders(),
        body: JSON.stringify({
          fingerprint: fp,
          license_id: (licenseIdInput || 'GMS-10001').trim(),
          product: (productInput || 'GaugeManagement').trim(),
          days: Number(daysInput) || 365,
          request_id: reqIdOverride ?? selectedRequestId ?? null
        })
      })
      const data = await res.json().catch(() => ({}))
      if (res.ok && data?.success) {
        setGeneratedLicenseJson(data.license_json || JSON.stringify(data.license_dict, null, 2))
        message.success('Signed license generated successfully!')
        loadRequests()
      } else {
        message.error(data?.detail || 'Failed to generate license.')
      }
    } catch {
      message.error('Network error while generating license.')
    } finally {
      setGenerating(false)
    }
  }

  async function copyText(val, label) {
    try {
      await navigator.clipboard.writeText(val)
      message.success(`${label} copied to clipboard.`)
    } catch {
      message.error(`Could not copy ${label}.`)
    }
  }

  function downloadLicenseJson() {
    if (!generatedLicenseJson) return
    const blob = new Blob([generatedLicenseJson + '\n'], { type: 'application/json;charset=utf-8' })
    const url = URL.createObjectURL(blob)
    const a = document.createElement('a')
    a.href = url
    a.download = 'license.json'
    document.body.appendChild(a)
    a.click()
    document.body.removeChild(a)
    URL.revokeObjectURL(url)
  }

  const columns = [
    {
      title: 'ID',
      dataIndex: 'id',
      key: 'id',
      width: 64
    },
    {
      title: 'MAC Address',
      dataIndex: 'mac_address',
      key: 'mac_address',
      render: (v) => <code>{v || '—'}</code>
    },
    {
      title: 'System UUID',
      dataIndex: 'system_uuid',
      key: 'system_uuid',
      ellipsis: true
    },
    {
      title: 'SHA-256 Fingerprint',
      dataIndex: 'fingerprint',
      key: 'fingerprint',
      ellipsis: true,
      render: (v) => <code style={{ fontSize: 11 }}>{v}</code>
    },
    {
      title: 'Status',
      dataIndex: 'status',
      key: 'status',
      width: 110,
      render: (st) => (
        <Tag color={st === 'generated' ? 'green' : 'orange'}>
          {(st || 'pending').toUpperCase()}
        </Tag>
      )
    },
    {
      title: 'Received At',
      dataIndex: 'created_at',
      key: 'created_at',
      width: 170,
      render: (v) => (v ? new Date(v).toLocaleString() : '—')
    },
    {
      title: 'Actions',
      key: 'actions',
      width: 240,
      render: (_, record) => (
        <Space size="small">
          <Button
            size="small"
            onClick={() => setPreviewRequestText(record.request_text || '')}
          >
            View
          </Button>
          <Button
            size="small"
            type="primary"
            icon={<KeyOutlined />}
            onClick={() => {
              setFingerprintInput(record.fingerprint || '')
              setSelectedRequestId(record.id)
              handleGenerate(record.fingerprint, record.id)
            }}
          >
            Generate License
          </Button>
        </Space>
      )
    }
  ]

  return (
    <div style={{ padding: 24, background: '#f5f7fa', minHeight: 'calc(100vh - 64px)', marginTop: 64 }}>
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 20 }}>
        <div>
          <h2 style={{ margin: 0, fontSize: 22, fontWeight: 700, color: '#1a1f2e' }}>
            <SafetyCertificateOutlined style={{ marginRight: 8, color: '#16a34a' }} />
            Admin License Requests &amp; Generator
          </h2>
          <p style={{ margin: '4px 0 0', color: '#64748b', fontSize: 13 }}>
            Review client hardware machine requests and generate signed RSA-3072 licenses.
          </p>
        </div>
        <Button icon={<ReloadOutlined />} onClick={loadRequests} loading={loading}>
          Refresh Requests
        </Button>
      </div>

      <Card title="Incoming Client Hardware Requests" style={{ marginBottom: 20 }}>
        <Table
          rowKey="id"
          columns={columns}
          dataSource={requests}
          loading={loading}
          pagination={{ pageSize: 8 }}
          size="middle"
        />
      </Card>

      <Card title="Generate License Key">
        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(200px, 1fr))', gap: 12, marginBottom: 14 }}>
          <div>
            <div style={{ fontSize: 12, fontWeight: 600, marginBottom: 4 }}>SHA-256 Fingerprint *</div>
            <Input
              placeholder="64-char SHA-256 Fingerprint"
              value={fingerprintInput}
              onChange={(e) => {
                setFingerprintInput(e.target.value)
                setSelectedRequestId(null)
              }}
            />
          </div>
          <div>
            <div style={{ fontSize: 12, fontWeight: 600, marginBottom: 4 }}>License ID</div>
            <Input value={licenseIdInput} onChange={(e) => setLicenseIdInput(e.target.value)} />
          </div>
          <div>
            <div style={{ fontSize: 12, fontWeight: 600, marginBottom: 4 }}>Product</div>
            <Input value={productInput} onChange={(e) => setProductInput(e.target.value)} />
          </div>
          <div>
            <div style={{ fontSize: 12, fontWeight: 600, marginBottom: 4 }}>Validity (Days)</div>
            <InputNumber
              min={1}
              max={3650}
              style={{ width: '100%' }}
              value={daysInput}
              onChange={(v) => setDaysInput(v || 365)}
            />
          </div>
        </div>

        <Button
          type="primary"
          icon={<KeyOutlined />}
          loading={generating}
          onClick={() => handleGenerate()}
        >
          Generate Signed License
        </Button>

        {generatedLicenseJson && (
          <div style={{ marginTop: 16 }}>
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 6 }}>
              <span style={{ fontWeight: 600, fontSize: 13 }}>Generated Signed License (license.json)</span>
              <Space>
                <Button size="small" icon={<CopyOutlined />} onClick={() => copyText(generatedLicenseJson, 'License JSON')}>
                  Copy License
                </Button>
                <Button size="small" icon={<DownloadOutlined />} onClick={downloadLicenseJson}>
                  Download license.json
                </Button>
              </Space>
            </div>
            <pre
              style={{
                background: '#0f172a',
                color: '#e2e8f0',
                padding: 12,
                borderRadius: 6,
                fontSize: 11.5,
                overflowX: 'auto',
                margin: 0
              }}
            >
              {generatedLicenseJson}
            </pre>
          </div>
        )}
      </Card>

      <Modal
        open={Boolean(previewRequestText)}
        title="Hardware Machine Request Details"
        onCancel={() => setPreviewRequestText('')}
        footer={[
          <Button key="copy" icon={<CopyOutlined />} onClick={() => copyText(previewRequestText, 'Request text')}>
            Copy Request
          </Button>,
          <Button key="close" type="primary" onClick={() => setPreviewRequestText('')}>
            Close
          </Button>
        ]}
        width={680}
      >
        <pre
          style={{
            background: '#0f172a',
            color: '#e2e8f0',
            padding: 14,
            borderRadius: 6,
            fontSize: 12,
            overflowX: 'auto',
            whiteSpace: 'pre',
            margin: 0
          }}
        >
          {previewRequestText}
        </pre>
      </Modal>
    </div>
  )
}

