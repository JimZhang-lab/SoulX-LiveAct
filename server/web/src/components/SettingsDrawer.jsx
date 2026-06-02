import React, { useState } from 'react'
import { Drawer, Form, Input, Button, Upload, Avatar, Space, Select, Switch, message } from 'antd'
import { UploadOutlined, UserOutlined } from '@ant-design/icons'

const { TextArea } = Input

export default function SettingsDrawer({ open, onClose, onSetAvatar, onUpdateConfig, avatarImage }) {
  const [voice, setVoice] = useState('中文女')
  const [systemPrompt, setSystemPrompt] = useState(
    '你是一个友好的数字人助手，正在与用户进行实时视频对话。请用简洁自然的口语回复，每次回复控制在2-3句话以内。'
  )
  const [autoChoreograph, setAutoChoreograph] = useState(true)

  const handleAvatarUpload = (info) => {
    const file = info.file
    if (!file) return

    const reader = new FileReader()
    reader.onload = (e) => {
      const dataUrl = e.target.result
      onSetAvatar(dataUrl)
      message.success('数字人形象已设置')
    }
    reader.readAsDataURL(file)
    return false // 阻止默认上传
  }

  const handleSaveConfig = () => {
    onUpdateConfig({ voice, prompt: systemPrompt, auto_choreograph: autoChoreograph })
    message.success('配置已更新')
  }

  return (
    <Drawer
      title="设置"
      placement="right"
      width={400}
      open={open}
      onClose={onClose}
      styles={{ body: { background: '#12121a' }, header: { background: '#12121a', borderBottom: '1px solid #2a2a3e' } }}
    >
      <Form layout="vertical">
        {/* 数字人形象 */}
        <Form.Item label="数字人形象">
          <Space direction="vertical" align="center" style={{ width: '100%' }}>
            {avatarImage ? (
              <Avatar src={avatarImage} size={100} />
            ) : (
              <Avatar icon={<UserOutlined />} size={100} style={{ background: '#2a2a4a' }} />
            )}
            <Upload
              accept="image/*"
              showUploadList={false}
              beforeUpload={(file) => {
                handleAvatarUpload({ file })
                return false
              }}
            >
              <Button icon={<UploadOutlined />}>上传形象图片</Button>
            </Upload>
            <span style={{ fontSize: 12, color: '#888' }}>
              已内置默认全身形象，可直接对话。如需更换，上传完整全身照即可(服务端自动补边适配，不裁切人物)
            </span>
          </Space>
        </Form.Item>

        {/* 音色选择 */}
        <Form.Item label="TTS 音色">
          <Select
            value={voice}
            onChange={setVoice}
            options={[
              { value: '中文女', label: '中文女' },
              { value: '中文男', label: '中文男' },
              { value: '英文女', label: '英文女' },
              { value: '英文男', label: '英文男' },
            ]}
          />
        </Form.Item>

        {/* 系统提示词 */}
        <Form.Item label="系统提示词">
          <TextArea
            rows={4}
            value={systemPrompt}
            onChange={(e) => setSystemPrompt(e.target.value)}
            placeholder="设置数字人的角色和行为..."
          />
        </Form.Item>

        {/* 对话时自动编排开关 */}
        <Form.Item label="对话时自动 AI 编排动作">
          <Space>
            <Switch
              checked={autoChoreograph}
              onChange={setAutoChoreograph}
            />
            <span style={{ fontSize: 12, color: '#888' }}>
              {autoChoreograph
                ? '开启: 对话时 LLM 自动根据回复内容编排表情/动作'
                : '关闭: 对话时不编排动作，使用默认说话姿态'}
            </span>
          </Space>
        </Form.Item>

        <Form.Item>
          <Button type="primary" block onClick={handleSaveConfig}>
            保存配置
          </Button>
        </Form.Item>
      </Form>
    </Drawer>
  )
}
