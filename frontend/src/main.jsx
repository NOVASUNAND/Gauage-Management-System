import React from 'react'
import { createRoot } from 'react-dom/client'
import { BrowserRouter, Routes, Route, Navigate } from 'react-router-dom'
import './index.css'
import 'antd/dist/reset.css'
import { ConfigProvider, theme } from 'antd'
import Layout from './layouts/Layout.jsx'
import App from './App.jsx'
import AdminRegister from './pages/AdminRegister.jsx'
import LicenseModal from './components/LicenseModal.jsx'
import AdminDashboard from './pages/AdminDashboard.jsx'
import OperatorDashboard from './pages/OperatorDashboard.jsx'
import OperatorGaugeInventory from './pages/operator/GaugeInventory.jsx'
import OperatorGaugeTracker from './pages/operator/GaugeTracker.jsx'
import ToolRequest from './pages/operator/ToolRequest.jsx'
import CalibrationReport from './pages/operator/CalibrationReport.jsx'
import GaugeInventory from './pages/admin/GaugeInventory.jsx'
import CalibrationPlanner from './pages/admin/CalibrationPlanner.jsx'
import GaugeTracker from './pages/admin/GaugeTracker.jsx'
import ReportManager from './pages/admin/ReportManager.jsx'
import EmailConfig from './pages/admin/EmailConfig.jsx'
import LabelManager from './pages/admin/LabelManager.jsx'
import CreateUser from './pages/admin/CreateUser.jsx'
import AdminHome from './pages/admin/Home.jsx'
import './config/api.js' // Import API configuration

class RootErrorBoundary extends React.Component {
  constructor(props) {
    super(props)
    this.state = { hasError: false, errorMessage: '' }
  }

  static getDerivedStateFromError(error) {
    return {
      hasError: true,
      errorMessage: error?.message ? String(error.message) : 'Unexpected application error'
    }
  }

  componentDidCatch(error, info) {
    console.error('RootErrorBoundary caught:', error, info)
  }

  render() {
    if (this.state.hasError) {
      return (
        <div
          style={{
            minHeight: '100vh',
            width: '100vw',
            backgroundColor: '#f3f5f4',
            display: 'flex',
            flexDirection: 'column',
            alignItems: 'center',
            justifyContent: 'center',
            padding: 24,
            fontFamily: '-apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif',
            color: '#0f172a',
            textAlign: 'center',
            gap: 12
          }}
        >
          <div style={{ fontSize: 18, fontWeight: 700, color: '#006d5b' }}>
            Gauge Management System — Display Recovery
          </div>
          <div style={{ fontSize: 13, color: '#475569', maxWidth: 480 }}>
            {this.state.errorMessage}
          </div>
          <button
            type="button"
            onClick={() => {
              this.setState({ hasError: false, errorMessage: '' })
              window.location.href = '/'
            }}
            style={{
              marginTop: 8,
              padding: '10px 20px',
              backgroundColor: '#006d5b',
              color: '#ffffff',
              border: 'none',
              borderRadius: 6,
              fontSize: 14,
              fontWeight: 600,
              cursor: 'pointer'
            }}
          >
            Reload Application
          </button>
        </div>
      )
    }
    return this.props.children
  }
}

const root = createRoot(document.getElementById('root'))
root.render(
  <React.StrictMode>
    <ConfigProvider 
      theme={{
        algorithm: theme.defaultAlgorithm,
        token: {
          colorPrimary: '#1677ff',
        },
      }}
    >
      <RootErrorBoundary>
        <BrowserRouter>
        <Routes future={{ v7_relativeSplatPath: true }}>
          <Route path="/" element={<Layout />}> 
            <Route index element={<App />} />
            <Route path="admin" element={<AdminDashboard />} >
              <Route index element={<Navigate to="gauge-inventory" replace />} />
              <Route path="create-user" element={<CreateUser />} />
              <Route path="gauge-inventory" element={<GaugeInventory />} />
              <Route path="calibration-planner" element={<CalibrationPlanner />} />
              <Route path="gauge-tracker" element={<GaugeTracker />} />
              <Route path="report-manager" element={<ReportManager />} />
              <Route path="label-manager" element={<LabelManager />} />
              <Route path="email-config" element={<EmailConfig />} />
            </Route>
            <Route path="operator" element={<OperatorDashboard />} >
              <Route index element={<Navigate to="gauge-inventory" replace />} />
              <Route path="gauge-inventory" element={<OperatorGaugeInventory />} />
              <Route path="gauge-tracker" element={<OperatorGaugeTracker />} />
              <Route path="tool-request" element={<ToolRequest />} />
              <Route path="calibration-report" element={<CalibrationReport />} />
            </Route>
            <Route path="register" element={<AdminRegister />} />
            <Route path="license" element={<LicenseModal isOpen={true} isStandalone={true} />} />
            <Route path="dev" element={<Navigate to="/" replace />} />
            <Route path="*" element={<Navigate to="/" replace />} />
          </Route>
        </Routes>
      </BrowserRouter>
      </RootErrorBoundary>
    </ConfigProvider>
  </React.StrictMode>
)
