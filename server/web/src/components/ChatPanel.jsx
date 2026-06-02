import React, { useRef, useEffect, useState } from 'react'
import { Card, Input, Button, Typography } from 'antd'
import { SendOutlined } from '@ant-design/icons'

const { Text } = Typography

export default function ChatPanel({ messages, status, onSendText }) {
  const [inputValue, setInputValue] = useState('')
  const listRef = useRef(null)

  useEffect(() => {
    if (listRef.current) {
      listRef.current.scrollTop = listRef.current.scrollHeight
    }
  }, [messages])

  const handleSend = () => {
    if (!inputValue.trim()) return
    onSendText(inputValue.trim())
    setInputValue('')
  }

  const handleKeyDown = (e) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault()
      handleSend()
    }
  }

  return (
    <Card
      title="对话"
      style={{
        height: '100%',
        background: '#12121a',
        border: '1px solid #2a2a3e',
        borderRadius: 12,
        display: 'flex',
        flexDirection: 'column',
      }}
      headStyle={{ borderBottom: '1px solid #2a2a3e', color: '#e0e0e0' }}
      bodyStyle={{ flex: 1, display: 'flex', flexDirection: 'column', padding: 0, overflow: 'hidden' }}
    >
      {/* 消息列表 */}
      <div
        ref={listRef}
        style={{
          flex: 1,
          overflowY: 'auto',
          padding: '16px',
          display: 'flex',
          flexDirection: 'column',
          gap: 12,
        }}
      >
        {messages.length === 0 && (
          <div style={{ textAlign: 'center', color: '#555', marginTop: 40 }}>
            <p>👋 开始对话吧</p>
            <p style={{ fontSize: 12 }}>点击麦克风说话，或在下方输入文字</p>
          </div>
        )}
        {messages.map((msg, idx) => (
          <MessageBubble key={idx} message={msg} />
        ))}
        {status === 'thinking' && messages[messages.length - 1]?.role !== 'assistant' && (
          <div style={{ color: '#888', fontSize: 13, paddingLeft: 8 }}>
            思考中...
          </div>
        )}
      </div>

      {/* 输入框 */}
      <div style={{ padding: '12px 16px', borderTop: '1px solid #2a2a3e', display: 'flex', gap: 8 }}>
        <Input
          value={inputValue}
          onChange={(e) => setInputValue(e.target.value)}
          onKeyDown={handleKeyDown}
          placeholder="输入消息..."
          style={{ background: '#1a1a2e', borderColor: '#3a3a5e' }}
        />
        <Button
          type="primary"
          icon={<SendOutlined />}
          onClick={handleSend}
          disabled={!inputValue.trim()}
        />
      </div>
    </Card>
  )
}

function MessageBubble({ message }) {
  const isUser = message.role === 'user'

  return (
    <div style={{
      display: 'flex',
      justifyContent: isUser ? 'flex-end' : 'flex-start',
    }}>
      <div style={{
        maxWidth: '80%',
        padding: '10px 14px',
        borderRadius: 12,
        background: isUser ? '#4338ca' : '#1e1e32',
        color: '#e0e0e0',
        fontSize: 14,
        lineHeight: 1.6,
        whiteSpace: 'pre-wrap',
        wordBreak: 'break-word',
      }}>
        {message.content}
        {message.streaming && <span className="cursor-blink">▌</span>}
      </div>
    </div>
  )
}
