import { useRef, useState, useEffect, useCallback } from 'react'
import { getWsBase } from '../api/config'

const MAX_RETRY_DELAY = 15000 // 重连退避上限 15s

export function useWebSocket(onMessage) {
  const [connected, setConnected] = useState(false)
  const wsRef = useRef(null)
  const reconnectTimer = useRef(null)
  const retryDelay = useRef(2000) // 初始 2s，失败后指数退避
  const closedByUs = useRef(false) // 组件卸载时主动关闭，不再重连

  const connect = useCallback(() => {
    const url = `${getWsBase()}/ws/chat`

    let ws
    try {
      ws = new WebSocket(url)
    } catch (e) {
      // 构造失败也走重连退避
      scheduleReconnect()
      return
    }
    wsRef.current = ws

    ws.onopen = () => {
      setConnected(true)
      retryDelay.current = 2000 // 连上后重置退避
      console.log('[WS] 已连接')
    }

    ws.onmessage = (event) => {
      try {
        onMessage(JSON.parse(event.data))
      } catch (e) {
        console.error('[WS] 解析消息失败:', e)
      }
    }

    ws.onclose = () => {
      setConnected(false)
      if (closedByUs.current) return
      scheduleReconnect()
    }

    // onerror 后浏览器会紧接着触发 onclose，由 onclose 统一处理重连，这里不重复关闭
    ws.onerror = () => {}

    function scheduleReconnect() {
      if (closedByUs.current) return
      if (reconnectTimer.current) clearTimeout(reconnectTimer.current)
      const delay = retryDelay.current
      console.log(`[WS] 连接断开，${Math.round(delay / 1000)}s 后重连...`)
      reconnectTimer.current = setTimeout(connect, delay)
      retryDelay.current = Math.min(delay * 2, MAX_RETRY_DELAY)
    }
  }, [onMessage])

  useEffect(() => {
    closedByUs.current = false
    connect()
    return () => {
      closedByUs.current = true
      if (reconnectTimer.current) clearTimeout(reconnectTimer.current)
      if (wsRef.current) wsRef.current.close()
    }
  }, [connect])

  const send = useCallback((msg) => {
    if (wsRef.current && wsRef.current.readyState === WebSocket.OPEN) {
      wsRef.current.send(JSON.stringify(msg))
    }
  }, [])

  return { connected, send }
}
