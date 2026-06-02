import React, { useState } from 'react'
import {
  Card, Input, Button, Timeline, Tag, Space, InputNumber,
  Collapse, Typography, Spin, Switch, Divider, Select, Tooltip
} from 'antd'
import {
  ThunderboltOutlined, EditOutlined, PlayCircleOutlined,
  PlusOutlined, DeleteOutlined, RobotOutlined, ToolOutlined
} from '@ant-design/icons'
import { apiFetch } from '../api/config'

const { TextArea } = Input
const { Text } = Typography

const intensityColors = {
  subtle: 'blue',
  normal: 'green',
  exaggerated: 'red',
}

// 预设动作列表
const PRESET_ACTIONS = [
  { label: '微笑', value: '微笑' },
  { label: '大笑', value: '大笑' },
  { label: '苦笑', value: '苦笑' },
  { label: '惊讶', value: '惊讶' },
  { label: '疑惑表情', value: '疑惑表情' },
  { label: '点头', value: '点头' },
  { label: '摇头', value: '摇头' },
  { label: '歪头', value: '歪头' },
  { label: '向前鞠躬', value: '向前鞠躬' },
  { label: '挥手', value: '挥手' },
  { label: '招手', value: '招手' },
  { label: '拍手', value: '拍手' },
  { label: '耸肩', value: '耸肩' },
  { label: '竖大拇指', value: '竖大拇指' },
  { label: '手在面前挥动', value: '手在面前挥动' },
  { label: '自然说话', value: '自然说话' },
  { label: '激动说话', value: '激动说话' },
  { label: '陶醉的跟着音乐点头', value: '陶醉的跟着音乐点头' },
  { label: '睁大眼睛', value: '睁大眼睛' },
  { label: '皱眉', value: '皱眉' },
]

export default function ChoreographyPanel({ onSendChoreograph, status }) {
  // 模式切换: 'ai' = 大模型编排, 'manual' = 手动设置
  const [mode, setMode] = useState('ai')

  // AI 编排状态
  const [description, setDescription] = useState('')
  const [duration, setDuration] = useState(null)
  const [loading, setLoading] = useState(false)
  const [result, setResult] = useState(null)
  const [feedback, setFeedback] = useState('')

  // 手动编排状态
  const [manualActions, setManualActions] = useState([
    { start_iter: 0, end_iter: 3, action: '自然说话', intensity: 'normal' }
  ])
  const [scenePrompt, setScenePrompt] = useState('一个人在说话')

  // ==================== AI 编排 ====================
  const handleAIGenerate = async () => {
    if (!description.trim()) return
    setLoading(true)
    try {
      const resp = await apiFetch('/api/choreograph', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          description: description.trim(),
          duration_seconds: duration,
          fps: 20,
        }),
      })
      const data = await resp.json()
      if (data.status === 'success') {
        setResult(data.data)
      }
    } catch (e) {
      console.error('编排失败:', e)
    } finally {
      setLoading(false)
    }
  }

  const handleRefine = async () => {
    if (!feedback.trim() || !result) return
    setLoading(true)
    try {
      const resp = await apiFetch('/api/choreograph/refine', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          current_actions: result.liveact_params.edit_prompt,
          scene_description: result.scene_description,
          total_iterations: result.total_iterations,
          fps: result.fps,
          feedback: feedback.trim(),
        }),
      })
      const data = await resp.json()
      if (data.status === 'success') {
        setResult(data.data)
        setFeedback('')
      }
    } catch (e) {
      console.error('修改失败:', e)
    } finally {
      setLoading(false)
    }
  }

  const handleApplyAI = () => {
    if (!result) return
    onSendChoreograph({
      type: 'choreograph',
      description: description,
      duration: duration,
    })
  }

  // ==================== 手动编排 ====================
  const addManualAction = () => {
    const last = manualActions[manualActions.length - 1]
    const newStart = last ? last.end_iter + 1 : 0
    setManualActions([
      ...manualActions,
      { start_iter: newStart, end_iter: newStart + 3, action: '自然说话', intensity: 'normal' }
    ])
  }

  const removeManualAction = (index) => {
    setManualActions(manualActions.filter((_, i) => i !== index))
  }

  const updateManualAction = (index, field, value) => {
    const updated = [...manualActions]
    updated[index] = { ...updated[index], [field]: value }
    setManualActions(updated)
  }

  const handleApplyManual = () => {
    // 构建 edit_prompt 并通过 WebSocket 发送
    const editPrompt = manualActions.map(a => {
      let actionText = a.action
      if (a.intensity === 'exaggerated') {
        actionText = `${a.action}！${a.action}！`
      }
      return [a.start_iter, a.end_iter, actionText]
    })

    onSendChoreograph({
      type: 'choreograph_manual',
      scene_description: scenePrompt,
      edit_prompt: editPrompt,
      fps: 20,
    })
  }

  // 将 AI 结果导入到手动编辑
  const importAIToManual = () => {
    if (!result) return
    setManualActions(result.actions.map(a => ({
      start_iter: a.start_iter,
      end_iter: a.end_iter,
      action: a.action,
      intensity: a.intensity,
    })))
    setScenePrompt(result.scene_description)
    setMode('manual')
  }

  return (
    <Card
      title={
        <Space>
          <ThunderboltOutlined />
          <span>动作编排</span>
          <Switch
            checkedChildren={<><RobotOutlined /> AI 编排</>}
            unCheckedChildren={<><ToolOutlined /> 手动设置</>}
            checked={mode === 'ai'}
            onChange={(checked) => setMode(checked ? 'ai' : 'manual')}
          />
        </Space>
      }
      size="small"
      style={{
        background: '#12121a',
        border: '1px solid #2a2a3e',
        borderRadius: 12,
      }}
      headStyle={{ borderBottom: '1px solid #2a2a3e', color: '#e0e0e0' }}
    >
      {mode === 'ai' ? (
        // ==================== AI 编排模式 ====================
        <Space direction="vertical" style={{ width: '100%' }} size="middle">
          <TextArea
            rows={3}
            value={description}
            onChange={(e) => setDescription(e.target.value)}
            placeholder={"描述你想要的动作序列，如：\n做一段开场白，先鞠躬打招呼，然后微笑着说话，中间加一些点头和手势"}
            style={{ background: '#1a1a2e', borderColor: '#3a3a5e' }}
          />

          <Space>
            <InputNumber
              value={duration}
              onChange={setDuration}
              placeholder="时长(秒)"
              min={3}
              max={120}
              style={{ width: 120 }}
            />
            <Button
              type="primary"
              icon={<ThunderboltOutlined />}
              onClick={handleAIGenerate}
              loading={loading}
              disabled={!description.trim()}
            >
              AI 编排
            </Button>
          </Space>

          {loading && <Spin tip="AI 正在编排动作..." />}

          {result && (
            <>
              <Collapse
                defaultActiveKey={['timeline']}
                items={[
                  {
                    key: 'timeline',
                    label: `动作时间轴 (${result.actions.length} 个动作, ${result.total_iterations} 迭代)`,
                    children: (
                      <div>
                        <Text type="secondary" style={{ display: 'block', marginBottom: 8 }}>
                          场景: {result.scene_description}
                        </Text>
                        <Timeline
                          items={result.actions.map((action, idx) => ({
                            color: intensityColors[action.intensity] || 'green',
                            children: (
                              <div key={idx}>
                                <Tag color="purple">{action.start_iter}-{action.end_iter}</Tag>
                                <Tag color={intensityColors[action.intensity]}>{action.intensity}</Tag>
                                <span>{action.action}</span>
                              </div>
                            ),
                          }))}
                        />
                        {result.notes && (
                          <Text type="secondary" style={{ fontSize: 12 }}>💡 {result.notes}</Text>
                        )}
                      </div>
                    ),
                  },
                ]}
              />

              <Space.Compact style={{ width: '100%' }}>
                <Input
                  value={feedback}
                  onChange={(e) => setFeedback(e.target.value)}
                  placeholder="输入修改意见，如'第二个动作改成挥手'"
                  onPressEnter={handleRefine}
                  style={{ background: '#1a1a2e', borderColor: '#3a3a5e' }}
                />
                <Button icon={<EditOutlined />} onClick={handleRefine} loading={loading}>
                  修改
                </Button>
              </Space.Compact>

              <Space style={{ width: '100%' }}>
                <Button
                  type="primary"
                  icon={<PlayCircleOutlined />}
                  onClick={handleApplyAI}
                  disabled={status !== 'idle'}
                >
                  应用并生成
                </Button>
                <Button
                  icon={<ToolOutlined />}
                  onClick={importAIToManual}
                >
                  导入到手动编辑
                </Button>
              </Space>
            </>
          )}
        </Space>
      ) : (
        // ==================== 手动编排模式 ====================
        <Space direction="vertical" style={{ width: '100%' }} size="middle">
          {/* 场景描述 */}
          <Input
            value={scenePrompt}
            onChange={(e) => setScenePrompt(e.target.value)}
            placeholder="场景描述 (prompt)"
            addonBefore="场景"
            style={{ background: '#1a1a2e' }}
          />

          {/* 动作列表 */}
          <div style={{ maxHeight: 300, overflowY: 'auto' }}>
            {manualActions.map((action, idx) => (
              <div
                key={idx}
                style={{
                  display: 'flex',
                  gap: 8,
                  alignItems: 'center',
                  marginBottom: 8,
                  padding: '8px 12px',
                  background: '#1a1a2e',
                  borderRadius: 8,
                  border: '1px solid #2a2a3e',
                }}
              >
                <InputNumber
                  size="small"
                  min={0}
                  max={200}
                  value={action.start_iter}
                  onChange={(v) => updateManualAction(idx, 'start_iter', v)}
                  style={{ width: 60 }}
                  placeholder="起始"
                />
                <span style={{ color: '#666' }}>→</span>
                <InputNumber
                  size="small"
                  min={0}
                  max={200}
                  value={action.end_iter}
                  onChange={(v) => updateManualAction(idx, 'end_iter', v)}
                  style={{ width: 60 }}
                  placeholder="结束"
                />
                <Select
                  size="small"
                  value={action.action}
                  onChange={(v) => updateManualAction(idx, 'action', v)}
                  style={{ flex: 1, minWidth: 120 }}
                  showSearch
                  allowClear={false}
                  options={PRESET_ACTIONS}
                  dropdownRender={(menu) => (
                    <>
                      {menu}
                      <Divider style={{ margin: '4px 0' }} />
                      <div style={{ padding: '4px 8px', fontSize: 12, color: '#888' }}>
                        也可直接输入自定义动作
                      </div>
                    </>
                  )}
                  // 允许输入自定义值
                  mode={undefined}
                  filterOption={(input, option) =>
                    option.label.toLowerCase().includes(input.toLowerCase())
                  }
                  onSearch={() => {}}
                />
                <Select
                  size="small"
                  value={action.intensity}
                  onChange={(v) => updateManualAction(idx, 'intensity', v)}
                  style={{ width: 90 }}
                  options={[
                    { value: 'subtle', label: '轻微' },
                    { value: 'normal', label: '正常' },
                    { value: 'exaggerated', label: '夸张' },
                  ]}
                />
                <Tooltip title="删除">
                  <Button
                    size="small"
                    type="text"
                    danger
                    icon={<DeleteOutlined />}
                    onClick={() => removeManualAction(idx)}
                    disabled={manualActions.length <= 1}
                  />
                </Tooltip>
              </div>
            ))}
          </div>

          <Button
            type="dashed"
            icon={<PlusOutlined />}
            onClick={addManualAction}
            block
            size="small"
          >
            添加动作
          </Button>

          <Button
            type="primary"
            icon={<PlayCircleOutlined />}
            onClick={handleApplyManual}
            disabled={status !== 'idle' || manualActions.length === 0}
            block
          >
            应用编排并生成视频
          </Button>
        </Space>
      )}
    </Card>
  )
}
