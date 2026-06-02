import React from 'react'
import { Button, Space, Tag, Tooltip } from 'antd'
import {
  AudioOutlined,
  AudioMutedOutlined,
  PauseCircleOutlined,
  SettingOutlined,
  WifiOutlined,
  DisconnectOutlined,
} from '@ant-design/icons'

export default function ControlBar({
  connected,
  status,
  recording,
  onStartRecord,
  onStopRecord,
  onInterrupt,
  onOpenSettings,
}) {
  return (
    <div style={{
      display: 'flex',
      alignItems: 'center',
      justifyContent: 'space-between',
      padding: '12px 16px',
      background: '#12121a',
      border: '1px solid #2a2a3e',
      borderRadius: 12,
    }}>
      <Space>
        {/* 连接状态 */}
        <Tag
          icon={connected ? <WifiOutlined /> : <DisconnectOutlined />}
          color={connected ? 'success' : 'error'}
        >
          {connected ? '已连接' : '断开'}
        </Tag>
      </Space>

      <Space size="middle">
        {/* 录音按钮 */}
        <Tooltip title={recording ? '松开结束录音' : '按住说话'}>
          <Button
            type={recording ? 'primary' : 'default'}
            danger={recording}
            shape="circle"
            size="large"
            icon={recording ? <AudioOutlined /> : <AudioMutedOutlined />}
            onMouseDown={onStartRecord}
            onMouseUp={onStopRecord}
            onMouseLeave={recording ? onStopRecord : undefined}
            onTouchStart={onStartRecord}
            onTouchEnd={onStopRecord}
            style={recording ? { animation: 'pulse 1s infinite' } : {}}
          />
        </Tooltip>

        {/* 打断按钮 */}
        <Tooltip title="打断回复">
          <Button
            shape="circle"
            size="large"
            icon={<PauseCircleOutlined />}
            onClick={onInterrupt}
            disabled={status === 'idle'}
          />
        </Tooltip>

        {/* 设置 */}
        <Tooltip title="设置">
          <Button
            shape="circle"
            size="large"
            icon={<SettingOutlined />}
            onClick={onOpenSettings}
          />
        </Tooltip>
      </Space>

      <div style={{ width: 80 }} />
    </div>
  )
}
