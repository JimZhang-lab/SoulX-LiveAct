// 后端服务地址配置
//
// 默认使用当前页面同源 (前端由后端 FastAPI 托管时)。
// 如果前端单独部署 (如 nginx / CDN)，可通过以下方式覆盖:
//   1. 构建时设置环境变量 VITE_API_BASE / VITE_WS_BASE
//   2. 运行时在 window 上注入 window.__API_BASE__ / window.__WS_BASE__

const ENV_API_BASE = import.meta.env?.VITE_API_BASE
const ENV_WS_BASE = import.meta.env?.VITE_WS_BASE

export function getApiBase() {
  if (typeof window !== 'undefined' && window.__API_BASE__) {
    return window.__API_BASE__.replace(/\/$/, '')
  }
  if (ENV_API_BASE) {
    return ENV_API_BASE.replace(/\/$/, '')
  }
  // 同源
  return ''
}

export function getWsBase() {
  if (typeof window !== 'undefined' && window.__WS_BASE__) {
    return window.__WS_BASE__.replace(/\/$/, '')
  }
  if (ENV_WS_BASE) {
    return ENV_WS_BASE.replace(/\/$/, '')
  }
  // 同源，根据当前协议推断 ws/wss
  const protocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:'
  return `${protocol}//${window.location.host}`
}

// 封装 fetch，自动拼接 API base
export async function apiFetch(path, options = {}) {
  const base = getApiBase()
  const url = base ? `${base}${path}` : path
  return fetch(url, options)
}
