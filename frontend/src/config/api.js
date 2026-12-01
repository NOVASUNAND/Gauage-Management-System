// API Configuration for different environments
const API_CONFIG = {
  development: 'http://127.0.0.1:5655',
  production: 'http://127.0.0.1:5655',
  staging: 'https://staging-subdomain.trycloudflare.com'
}

// Detect environment
const getEnvironment = () => {
  if (import.meta.env.DEV) return 'development'
  if (
    window.location.hostname === 'localhost' ||
    window.location.hostname === '127.0.0.1' ||
    window.location.hostname === 'tauri.localhost' ||
    window.__TAURI_IPC__
  ) {
    return 'development'
  }
  return 'production'
}

// Set API base URL
const API_BASE_URL = API_CONFIG[getEnvironment()]

if (typeof window !== 'undefined') {
  window.__API_BASE__ = window.__API_BASE__ || API_BASE_URL
  console.log(`API Base URL set to: ${window.__API_BASE__}`)

  // Intercept all relative fetch calls across the entire app
  const originalFetch = window.fetch
  window.fetch = async function (resource, config) {
    if (typeof resource === 'string' && resource.startsWith('/') && !resource.startsWith('//')) {
      resource = `${API_BASE_URL}${resource}`
    } else if (resource instanceof Request && resource.url.startsWith('/')) {
      resource = new Request(`${API_BASE_URL}${resource.url}`, resource)
    }
    const res = await originalFetch.call(this, resource, config)
    if (res.status === 423) {
      window.dispatchEvent(new CustomEvent('license-locked'))
    }
    return res
  }
}

export default API_BASE_URL
