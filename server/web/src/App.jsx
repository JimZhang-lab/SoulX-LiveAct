import React, { useState, useRef, useCallback, useEffect } from 'react'
import { ConfigProvider, theme, Layout, message } from 'antd'
import ChatPanel from './components/ChatPanel'
import VideoPanel from './components/VideoPanel'
import ControlBar from './components/ControlBar'
import SettingsDrawer from './components/SettingsDrawer'
import ChoreographyPanel from './components/ChoreographyPanel'
import { useWebSocket } from './hooks/useWebSocket'
import { useAudioRecorder } from './hooks/useAudioRecorder'
import { apiFetch, getApiBase } from './api/config'

const { Content } = Layout

export default function App() {
  const [messages, setMessages] = useState([])
  const [status, setStatus] = useState('idle') // idle, listening, thinking, speaking
  const [videoUrl, setVideoUrl] = useState(null)
  const [settingsOpen, setSettingsOpen] = useState(false)
  const [avatarImage, setAvatarImage] = useState(null)
  const [standbyUrl, setStandbyUrl] = useState(null)
  const [messageApi, contextHolder] = message.useMessage()

  // 启动时加载默认数字人形象 (待机视频 + 全身图)
  useEffect(() => {
    apiFetch('/api/avatar')
      .then(r => r.json())
      .then(d => {
        const base = getApiBase()
        if (d.standby_url) setStandbyUrl(`${base}${d.standby_url}`)
        if (d.figure_url) setAvatarImage(`${base}${d.figure_url}`)
      })
      .catch(() => {})
  }, [])

  const onMessage = useCallback((msg) => {
    switch (msg.type) {
      case 'status':
        setStatus(msg.state)
        break
      case 'asr_result':
        setMessages(prev => [...prev, { role: 'user', content: msg.text, time: Date.now() }])
        break
      case 'llm_delta':
        setMessages(prev => {
          const last = prev[prev.length - 1]
          if (last && last.role === 'assistant' && last.streaming) {
            return [...prev.slice(0, -1), { ...last, content: last.content + msg.text }]
          }
          return [...prev, { role: 'assistant', content: msg.text, streaming: true, time: Date.now() }]
        })
        break
      case 'llm_done':
        setMessages(prev => {
          const last = prev[prev.length - 1]
          if (last && last.role === 'assistant' && last.streaming) {
            return [...prev.slice(0, -1), { ...last, content: msg.text, streaming: false }]
          }
          return prev
        })
        break
      case 'tts_audio':
        // 有形象时视频会带口型同步音频，跳过单独播放避免音画不同步；
        // 仅在无视频(纯语音)场景下单独播放 TTS。
        if (!msg.has_video) {
          playAudioBase64(msg.data)
        }
        break
      case 'video_ready':
      case 'video_stream':
        if (msg.m3u8_url) {
          setVideoUrl(msg.m3u8_url)
        }
        break
      case 'error':
        messageApi.error(msg.message)
        break
      default:
        break
    }
  }, [messageApi])

  const { connected, send } = useWebSocket(onMessage)

  const { recording, startRecording, stopRecording } = useAudioRecorder((audioBase64) => {
    send({ type: 'audio', data: audioBase64 })
  })

  const handleSendText = useCallback((text) => {
    if (!text.trim()) return
    setMessages(prev => [...prev, { role: 'user', content: text, time: Date.now() }])
    send({ type: 'text', data: text })
  }, [send])

  const handleInterrupt = useCallback(() => {
    send({ type: 'interrupt' })
  }, [send])

  const handleSetAvatar = useCallback((imageData) => {
    setAvatarImage(imageData)
    send({ type: 'set_avatar', image: imageData })
  }, [send])

  const handleUpdateConfig = useCallback((config) => {
    send({ type: 'config', ...config })
  }, [send])

  const handleSendChoreograph = useCallback((msg) => {
    send(msg)
  }, [send])

  return (
    <ConfigProvider
      theme={{
        algorithm: theme.darkAlgorithm,
        token: {
          colorPrimary: '#6366f1',
          borderRadius: 8,
        },
      }}
    >
      {contextHolder}
      <Layout style={{ minHeight: '100vh', background: '#0a0a0f' }}>
        <Content style={{ display: 'flex', height: '100vh', padding: 16, gap: 16 }}>
          {/* 左侧: 视频面板 */}
          <div style={{ flex: '0 0 480px', display: 'flex', flexDirection: 'column', gap: 16 }}>
            <VideoPanel videoUrl={videoUrl} status={status} standbyUrl={standbyUrl} onLiveEnded={() => setVideoUrl(null)} />
            <ControlBar
              connected={connected}
              status={status}
              recording={recording}
              onStartRecord={startRecording}
              onStopRecord={stopRecording}
              onInterrupt={handleInterrupt}
              onOpenSettings={() => setSettingsOpen(true)}
            />
          </div>

          {/* 右侧: 对话面板 */}
          <div style={{ flex: 1, minWidth: 0, display: 'flex', flexDirection: 'column', gap: 16 }}>
            <div style={{ flex: 1, minHeight: 0 }}>
              <ChatPanel
                messages={messages}
                status={status}
                onSendText={handleSendText}
              />
            </div>
            <ChoreographyPanel
              onSendChoreograph={handleSendChoreograph}
              status={status}
            />
          </div>
        </Content>
      </Layout>

      <SettingsDrawer
        open={settingsOpen}
        onClose={() => setSettingsOpen(false)}
        onSetAvatar={handleSetAvatar}
        onUpdateConfig={handleUpdateConfig}
        avatarImage={avatarImage}
      />
    </ConfigProvider>
  )
}

function playAudioBase64(base64Data) {
  try {
    const binary = atob(base64Data)
    const bytes = new Uint8Array(binary.length)
    for (let i = 0; i < binary.length; i++) {
      bytes[i] = binary.charCodeAt(i)
    }
    const blob = new Blob([bytes], { type: 'audio/wav' })
    const url = URL.createObjectURL(blob)
    const audio = new Audio(url)
    audio.play().catch(() => {})
    audio.onended = () => URL.revokeObjectURL(url)
  } catch (e) {
    console.error('播放音频失败:', e)
  }
}
