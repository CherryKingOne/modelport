import { useCallback, useState } from 'react'
import {
  Background,
  BackgroundVariant,
  Controls,
  Handle,
  MiniMap,
  Panel,
  Position,
  ReactFlow,
  ReactFlowProvider,
  addEdge,
  useReactFlow,
  type Connection,
  type Edge,
  type Node,
  type NodeProps,
} from '@xyflow/react'
import '@xyflow/react/dist/style.css'
import './App.css'

type CardTone = 'violet' | 'blue' | 'amber' | 'green'

type CardData = {
  title: string
  description: string
  tag: string
  tone: CardTone
}

type CardNode = Node<CardData, 'card'>

const toneColors: Record<CardTone, string> = {
  violet: '#8b5cf6',
  blue: '#3b82f6',
  amber: '#f59e0b',
  green: '#10b981',
}

const initialNodes: CardNode[] = [
  {
    id: 'input',
    type: 'card',
    position: { x: 40, y: 190 },
    data: {
      title: '用户输入',
      description: '接收文本、文件或 API 请求',
      tag: 'INPUT',
      tone: 'violet',
    },
  },
  {
    id: 'model',
    type: 'card',
    position: { x: 390, y: 80 },
    data: {
      title: '模型推理',
      description: '调用模型服务并生成结果',
      tag: 'MODEL',
      tone: 'blue',
    },
  },
  {
    id: 'tool',
    type: 'card',
    position: { x: 390, y: 330 },
    data: {
      title: '工具调用',
      description: '执行插件、检索或外部工具',
      tag: 'TOOL',
      tone: 'amber',
    },
  },
  {
    id: 'output',
    type: 'card',
    position: { x: 750, y: 205 },
    data: {
      title: '输出结果',
      description: '流式返回最终响应',
      tag: 'OUTPUT',
      tone: 'green',
    },
  },
]

const initialEdges: Edge[] = [
  { id: 'input-model', source: 'input', target: 'model', animated: true },
  { id: 'input-tool', source: 'input', target: 'tool', animated: true },
  { id: 'model-output', source: 'model', target: 'output', animated: true },
  { id: 'tool-output', source: 'tool', target: 'output', animated: true },
]

function Card({ data, selected }: NodeProps<CardNode>) {
  return (
    <article className="canvas-node" data-tone={data.tone} data-selected={selected}>
      <Handle type="target" position={Position.Left} />
      <div className="canvas-node__topline">
        <span className="canvas-node__tag">{data.tag}</span>
        <span className="canvas-node__status" aria-label="节点已就绪" />
      </div>
      <h2>{data.title}</h2>
      <p>{data.description}</p>
      <Handle type="source" position={Position.Right} />
    </article>
  )
}

const nodeTypes = { card: Card }

function PlusIcon() {
  return (
    <svg viewBox="0 0 20 20" aria-hidden="true">
      <path d="M10 4v12M4 10h12" />
    </svg>
  )
}

function FitIcon() {
  return (
    <svg viewBox="0 0 20 20" aria-hidden="true">
      <path d="M7 3H3v4M13 3h4v4M17 13v4h-4M7 17H3v-4" />
    </svg>
  )
}

function LockIcon({ locked }: { locked: boolean }) {
  return (
    <svg viewBox="0 0 20 20" aria-hidden="true">
      {locked ? (
        <>
          <rect x="4.5" y="9" width="11" height="8" rx="2" />
          <path d="M7 9V6a3 3 0 0 1 6 0" />
        </>
      ) : (
        <>
          <rect x="4.5" y="9" width="11" height="8" rx="2" />
          <path d="M7 9V6a3 3 0 0 1 5.8-1" />
        </>
      )}
    </svg>
  )
}

function Canvas() {
  const [nodes, setNodes] = useState<CardNode[]>(initialNodes)
  const [edges, setEdges] = useState<Edge[]>(initialEdges)
  const [locked, setLocked] = useState(false)
  const { fitView, screenToFlowPosition } = useReactFlow<CardNode>()

  const onConnect = useCallback((connection: Connection) => {
    setEdges((currentEdges) => addEdge({ ...connection, animated: true }, currentEdges))
  }, [])

  const addCard = useCallback(() => {
    const id = `node-${Date.now()}`
    const tones: CardTone[] = ['violet', 'blue', 'amber', 'green']
    const tone = tones[nodes.length % tones.length]
    const position = screenToFlowPosition({
      x: window.innerWidth / 2,
      y: window.innerHeight / 2,
    })

    setNodes((currentNodes) => [
      ...currentNodes,
      {
        id,
        type: 'card',
        position,
        data: {
          title: '新节点',
          description: '拖动节点以组织你的工作流',
          tag: 'NODE',
          tone,
        },
      },
    ])
  }, [nodes.length, screenToFlowPosition])

  return (
    <ReactFlow<CardNode>
      nodes={nodes}
      edges={edges}
      nodeTypes={nodeTypes}
      onNodesChange={(changes) => {
        setNodes((currentNodes) => changes.applyTo(currentNodes))
      }}
      onEdgesChange={(changes) => {
        setEdges((currentEdges) => changes.applyTo(currentEdges))
      }}
      onConnect={onConnect}
      nodesDraggable={!locked}
      nodesConnectable={!locked}
      elementsSelectable={!locked}
      fitView
      fitViewOptions={{ padding: 0.18 }}
      minZoom={0.2}
      maxZoom={2}
      defaultEdgeOptions={{
        animated: true,
        style: { stroke: '#a78bfa', strokeWidth: 2 },
      }}
      connectionLineStyle={{ stroke: '#8b5cf6', strokeWidth: 2 }}
      proOptions={{ hideAttribution: true }}
    >
      <Background variant={BackgroundVariant.Dots} gap={22} size={1.4} color="#c4c4cf" />
      <Controls showInteractive={false} />
      <MiniMap
        pannable
        zoomable
        nodeColor={(node) => toneColors[(node.data as CardData).tone]}
        maskColor="rgba(15, 23, 42, 0.08)"
      />

      <Panel position="top-left" className="canvas-toolbar">
        <div className="canvas-toolbar__brand">
          <span className="canvas-toolbar__mark">M</span>
          <div>
            <strong>ModelPort</strong>
            <span>Workflow Canvas</span>
          </div>
        </div>
        <div className="canvas-toolbar__divider" />
        <button type="button" className="canvas-button canvas-button--primary" onClick={addCard}>
          <PlusIcon />
          添加节点
        </button>
        <button
          type="button"
          className="canvas-button"
          onClick={() => fitView({ padding: 0.18, duration: 500 })}
        >
          <FitIcon />
          适应视图
        </button>
        <button
          type="button"
          className="canvas-button"
          aria-pressed={locked}
          onClick={() => setLocked((current) => !current)}
        >
          <LockIcon locked={locked} />
          {locked ? '解锁画布' : '锁定画布'}
        </button>
      </Panel>

      <Panel position="top-right" className="canvas-status">
        <span className="canvas-status__dot" />
        {locked ? '画布已锁定' : '无限画布'}
      </Panel>

      <Panel position="bottom-left" className="canvas-hint">
        <span>拖拽空白处平移</span>
        <span>滚轮缩放</span>
        <span>选中节点后按 Delete 删除</span>
      </Panel>
    </ReactFlow>
  )
}

export default function App() {
  return (
    <main className="canvas-app">
      <ReactFlowProvider>
        <Canvas />
      </ReactFlowProvider>
    </main>
  )
}
