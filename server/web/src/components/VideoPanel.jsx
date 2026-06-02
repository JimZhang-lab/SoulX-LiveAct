import React, { useRef, useEffect } from 'react'
import { Card, Tag } from 'antd'
import { LoadingOutlined } from '@ant-design/icons'
import Hls from 'hls.js'

const statusMap = {
  idle: { color: 'default', text: '待机' },
  listening: { color: 'blue', text: '聆听中...' },
  thinking: { color: 'orange', text: '思考中...' },
  speaking: { color: 'green', text: '说话中...' },
}

export default function VideoPanel({ videoUrl, status, standbyUrl, onLiveEnded }) {
  const videoRef = useRef(null)      // 生成的 HLS 直播流
  const standbyRef = useRef(null)    // 待机循环视频
  const hlsRef = useRef(null)

  // 播放生成的 HLS 流
  useEffect(() => {
    if (!videoUrl || !videoRef.current) return

    if (Hls.isSupported()) {
      if (hlsRef.current) hlsRef.current.destroy()
      const hls = new Hls({ liveSyncDurationCount: 2, liveMaxLatencyDurationCount: 5 })
      hls.loadSource(videoUrl)
      hls.attachMedia(videoRef.current)
      hls.on(Hls.Events.MANIFEST_PARSED, () => {
        videoRef.current.play().catch(() => {})
      })
      hlsRef.current = hls
    } else if (videoRef.current.canPlayType('application/vnd.apple.mpegurl')) {
      videoRef.current.src = videoUrl
      videoRef.current.play().catch(() => {})
    }

    return () => {
      if (hlsRef.current) {
        hlsRef.current.destroy()
        hlsRef.current = null
      }
    }
  }, [videoUrl])

  const st = statusMap[status] || statusMap.idle
  // 有生成的直播流时优先播放，否则展示待机循环视频(全身形象)
  const showLive = !!videoUrl

  return (
    <Card
      style={{
        background: '#12121a',
        border: '1px solid #2a2a3e',
        borderRadius: 12,
        overflow: 'hidden',
        flex: 1,
      }}
      bodyStyle={{ padding: 0, position: 'relative', aspectRatio: '3/4', maxHeight: 640 }}
    >
      {/* 待机循环视频: 始终挂载，直播流出现时隐藏 (避免切换黑屏) */}
      {standbyUrl ? (
        <video
          ref={standbyRef}
          src={standbyUrl}
          style={{
            width: '100%', height: '100%', objectFit: 'contain', background: '#000',
            display: showLive ? 'none' : 'block',
          }}
          autoPlay
          loop
          muted
          playsInline
        />
      ) : (
        !showLive && (
          <div style={{
            width: '100%', height: '100%', display: 'flex', flexDirection: 'column',
            alignItems: 'center', justifyContent: 'center',
            background: 'linear-gradient(135deg, #1a1a2e 0%, #0f0f1a 100%)',
          }}>
            <span style={{ color: '#666', fontSize: 14 }}>数字人加载中...</span>
          </div>
        )
      )}

      {/* 生成的直播流 */}
      <video
        ref={videoRef}
        style={{
          width: '100%', height: '100%', objectFit: 'contain', background: '#000',
          display: showLive ? 'block' : 'none',
        }}
        autoPlay
        playsInline
        onEnded={() => onLiveEnded && onLiveEnded()}
      />

      {/* 状态标签 */}
      <div style={{ position: 'absolute', top: 12, left: 12 }}>
        <Tag color={st.color} icon={status !== 'idle' ? <LoadingOutlined /> : null}>
          {st.text}
        </Tag>
      </div>
    </Card>
  )
}
