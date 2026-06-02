import { defineConfig, createLogger } from 'vite'
import react from '@vitejs/plugin-react'

// Vite 自带的代理错误处理会把 ws 代理的 EPIPE/ECONNRESET 打到日志里。
// 这些多为开发期 StrictMode 双挂载/后端重连导致的无害 socket 错误，用自定义 logger 过滤掉。
const NOISE = ['ws proxy socket error', 'EPIPE', 'ECONNRESET', 'ECONNREFUSED']
const logger = createLogger()
const origError = logger.error.bind(logger)
logger.error = (msg, options) => {
  if (typeof msg === 'string' && NOISE.some((n) => msg.includes(n))) return
  origError(msg, options)
}

// 给代理 socket 兜底 error 处理，避免错误冒泡成未捕获异常
function attachSocketGuards(proxy) {
  proxy.on('error', (err) => {
    if (NOISE.includes(err?.code)) return
  })
  proxy.on('proxyReqWs', (_proxyReq, _req, socket) => {
    socket.on('error', () => {})
  })
  proxy.on('open', (proxySocket) => {
    proxySocket.on('error', () => {})
  })
}

export default defineConfig({
  plugins: [react()],
  customLogger: logger,
  server: {
    port: 3000,
    proxy: {
      '/ws': {
        target: 'http://localhost:8080',
        ws: true,
        configure: (proxy) => attachSocketGuards(proxy),
      },
      '/api': {
        target: 'http://localhost:8080',
        configure: (proxy) => attachSocketGuards(proxy),
      },
      '/avatar': {
        target: 'http://localhost:8080',
        configure: (proxy) => attachSocketGuards(proxy),
      },
    },
  },
})
