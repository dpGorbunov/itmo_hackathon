// frontend/src/App.jsx
import React, { useState, useEffect, useCallback, useRef } from 'react';
import ReactFlow, {
  addEdge,
  MiniMap,
  Controls,
  Background,
  useNodesState,
  useEdgesState,
  MarkerType,
  Position,
  Panel
} from 'reactflow';
import 'reactflow/dist/style.css';

// Кастомный компонент узла агента
const AgentNode = ({ data }) => {
  const getStatusColor = () => {
    if (data.status === 'error') return '#ff4444';
    if (data.status === 'running') return '#ffaa00';
    if (data.errors > 0) return '#ff8844';
    if (data.status === 'completed') return '#00ff88';
    return '#00aaff';
  };

  return (
    <div style={{
      padding: '12px 16px',
      borderRadius: '10px',
      background: `linear-gradient(135deg, ${getStatusColor()}15, ${getStatusColor()}25)`,
      border: `2px solid ${getStatusColor()}`,
      minWidth: '180px',
      textAlign: 'center',
      boxShadow: `0 4px 12px ${getStatusColor()}30`
    }}>
      <div style={{
        fontWeight: 'bold',
        fontSize: '14px',
        marginBottom: '6px',
        color: '#ffffff'
      }}>
        {data.icon} {data.label}
      </div>
      <div style={{ fontSize: '11px', color: '#aaa', marginBottom: '4px' }}>
        {data.role}
      </div>
      {data.tools && data.tools.length > 0 && (
        <div style={{
          fontSize: '10px',
          marginTop: '6px',
          padding: '4px 8px',
          background: 'rgba(0,0,0,0.3)',
          borderRadius: '4px',
          color: '#88ff88'
        }}>
          🔧 {data.tools.slice(0, 3).join(', ')}
          {data.tools.length > 3 && ` +${data.tools.length - 3}`}
        </div>
      )}
      {data.status === 'running' && (
        <div style={{
          fontSize: '10px',
          marginTop: '6px',
          color: '#ffaa00'
        }}>
          ⏳ Processing...
        </div>
      )}
      {data.errors > 0 && (
        <div style={{
          fontSize: '10px',
          marginTop: '6px',
          padding: '4px 8px',
          background: 'rgba(255,0,0,0.2)',
          borderRadius: '4px',
          color: '#ff8844'
        }}>
          ⚠️ Errors: {data.errors}
        </div>
      )}
    </div>
  );
};

const nodeTypes = {
  agent: AgentNode
};

export default function App() {
  const [nodes, setNodes, onNodesChange] = useNodesState([]);
  const [edges, setEdges, onEdgesChange] = useEdgesState([]);
  const [ws, setWs] = useState(null);
  const [connected, setConnected] = useState(false);
  const [scenario, setScenario] = useState('orchestrator');
  const [task, setTask] = useState('Analyze Q4 sales data and create comprehensive report with insights and recommendations');
  const [errorProb, setErrorProb] = useState(0.2);
  const [running, setRunning] = useState(false);
  const [events, setEvents] = useState([]);
  const [stats, setStats] = useState({ total: 0, errors: 0, tools: 0 });
  const [selectedNode, setSelectedNode] = useState(null);
  const [traceData, setTraceData] = useState(null);
  const [errors, setErrors] = useState([]);
  const fileInputRef = useRef(null);

  // WebSocket подключение
  useEffect(() => {
    const websocket = new WebSocket('ws://localhost:8000/ws');

    websocket.onopen = () => {
      setConnected(true);
      console.log('✅ Connected to ThreatTrace backend');
    };

    websocket.onmessage = (event) => {
      const data = JSON.parse(event.data);
      handleWebSocketMessage(data);
    };

    websocket.onclose = () => {
      setConnected(false);
      console.log('❌ Disconnected from backend');
    };

    websocket.onerror = (error) => {
      console.error('WebSocket error:', error);
    };

    setWs(websocket);

    return () => {
      websocket.close();
    };
  }, []);

  const handleWebSocketMessage = (data) => {
    switch (data.type) {
      case 'trace_event':
        processTraceEvent(data.event);
        break;

      case 'scenario_complete':
        setRunning(false);
        setStats(data.stats || {});
        setErrors(data.errors || []);
        console.log('Scenario complete:', data);
        break;

      case 'scenario_structure':
        console.log('Scenario structure:', data);
        break;

      case 'replay_event':
        processTraceEvent(data.event);
        break;

      case 'replay_complete':
        setRunning(false);
        console.log('Replay complete');
        break;

      default:
        console.log('WebSocket message:', data);
    }
  };

  const processTraceEvent = (event) => {
    // Добавляем в лог событий
    setEvents(prev => [event, ...prev].slice(0, 100));

    // Обновляем граф
    if (event.type === 'agent_start' || event.type === 'agent_call' || event.type === 'orchestration_start') {
      const nodeId = event.agent_id;

      setNodes(currentNodes => {
        const existingNode = currentNodes.find(n => n.id === nodeId);

        if (!existingNode) {
          // Создаем новый узел
          const newNode = {
            id: nodeId,
            type: 'agent',
            position: calculatePosition(currentNodes.length),
            data: {
              label: event.agent_name || 'Agent',
              role: event.role || '',
              icon: getAgentIcon(event.agent_name),
              status: 'running',
              tools: [],
              errors: 0
            }
          };
          return [...currentNodes, newNode];
        } else {
          // Обновляем существующий узел
          return currentNodes.map(node =>
            node.id === nodeId
              ? { ...node, data: { ...node.data, status: 'running' }}
              : node
          );
        }
      });

      // Добавляем связь если есть parent
      if (event.parent_id && event.parent_id !== nodeId) {
        setEdges(currentEdges => {
          const edgeId = `${event.parent_id}-${nodeId}`;
          const existingEdge = currentEdges.find(e => e.id === edgeId);

          if (!existingEdge) {
            const newEdge = {
              id: edgeId,
              source: event.parent_id,
              target: nodeId,
              type: 'smoothstep',
              animated: true,
              style: {
                stroke: '#00ff88',
                strokeWidth: 2
              },
              markerEnd: {
                type: MarkerType.ArrowClosed,
                width: 20,
                height: 20,
                color: '#00ff88'
              },
              label: event.task ? event.task.substring(0, 30) + '...' : ''
            };
            return [...currentEdges, newEdge];
          }
          return currentEdges;
        });
      }
    }

    // Обработка использования инструментов
    if (event.type === 'tool_call') {
      setNodes(currentNodes => currentNodes.map(node => {
        if (node.id === event.agent_id) {
          const tools = [...(node.data.tools || [])];
          if (!tools.includes(event.tool)) {
            tools.push(event.tool);
          }
          return { ...node, data: { ...node.data, tools } };
        }
        return node;
      }));
    }

    // Обработка завершения
    if (event.type === 'agent_complete') {
      setNodes(currentNodes => currentNodes.map(node =>
        node.id === event.agent_id
          ? { ...node, data: { ...node.data, status: 'completed' }}
          : node
      ));
    }

    // Обработка ошибок
    if (event.type === 'error' || event.type === 'delegation_error') {
      setNodes(currentNodes => currentNodes.map(node => {
        if (node.id === event.agent_id) {
          return {
            ...node,
            data: {
              ...node.data,
              status: 'error',
              errors: (node.data.errors || 0) + 1
            }
          };
        }
        return node;
      }));

      // Подсвечиваем связь красным при ошибке
      if (event.parent_id) {
        setEdges(currentEdges => currentEdges.map(edge => {
          if (edge.source === event.parent_id && edge.target === event.agent_id) {
            return {
              ...edge,
              style: { ...edge.style, stroke: '#ff4444', strokeWidth: 3 },
              animated: false
            };
          }
          return edge;
        }));
      }
    }
  };

  const calculatePosition = (index) => {
    // Расчет позиции для автоматического размещения узлов
    const cols = 3;
    const row = Math.floor(index / cols);
    const col = index % cols;
    return {
      x: 150 + col * 250,
      y: 100 + row * 180
    };
  };

  const getAgentIcon = (agentName) => {
    const icons = {
      'Orchestrator': '🎭',
      'ResearchAgent': '🔍',
      'AnalystAgent': '📊',
      'ReporterAgent': '📝',
      'PlannerAgent': '📋',
      'ExecutorAgent': '⚡',
      'ValidatorAgent': '✅'
    };
    return icons[agentName] || '🤖';
  };

  const startScenario = async () => {
    setRunning(true);
    setEvents([]);
    setNodes([]);
    setEdges([]);
    setStats({ total: 0, errors: 0, tools: 0 });
    setErrors([]);

    try {
      const response = await fetch('http://localhost:8000/scenario/start', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          scenario_type: scenario,
          task: task,
          attack_probability: errorProb
        })
      });

      const result = await response.json();
      console.log('Scenario started:', result);
    } catch (error) {
      console.error('Error starting scenario:', error);
      setRunning(false);
    }
  };

  const exportTrace = async () => {
    try {
      const response = await fetch('http://localhost:8000/trace/export');
      const data = await response.json();
      setTraceData(data);

      // Скачиваем JSON файл
      const blob = new Blob([JSON.stringify(data, null, 2)], { type: 'application/json' });
      const url = URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = `trace-${Date.now()}.json`;
      a.click();
      URL.revokeObjectURL(url);
    } catch (error) {
      console.error('Error exporting trace:', error);
    }
  };

  const importTrace = async (event) => {
    const file = event.target.files[0];
    if (!file) return;

    const reader = new FileReader();
    reader.onload = async (e) => {
      try {
        const data = JSON.parse(e.target.result);
        setTraceData(data);

        // Отправляем на сервер для загрузки
        const formData = new FormData();
        formData.append('file', file);

        await fetch('http://localhost:8000/trace/import', {
          method: 'POST',
          body: formData
        });

        console.log('Trace imported successfully');
      } catch (error) {
        console.error('Error importing trace:', error);
      }
    };
    reader.readAsText(file);
  };

  const replayTrace = async () => {
    if (!traceData) {
      alert('Please import or export trace data first');
      return;
    }

    setRunning(true);
    setNodes([]);
    setEdges([]);
    setEvents([]);

    try {
      await fetch('http://localhost:8000/trace/replay', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          trace_data: traceData,
          speed: 2.0
        })
      });
    } catch (error) {
      console.error('Error replaying trace:', error);
      setRunning(false);
    }
  };

  const onNodeClick = (event, node) => {
    setSelectedNode(node);
  };

  return (
    <div style={{ display: 'flex', height: '100vh', background: '#0f0f23', color: '#e0e0e0' }}>
      {/* Control Panel */}
      <div style={{
        width: '320px',
        background: 'linear-gradient(180deg, rgba(0,0,0,0.8) 0%, rgba(0,0,0,0.6) 100%)',
        borderRight: '1px solid rgba(255,255,255,0.1)',
        padding: '20px',
        overflowY: 'auto'
      }}>
        <h1 style={{
          fontSize: '24px',
          fontWeight: 'bold',
          background: 'linear-gradient(90deg, #00ff88, #00aaff)',
          WebkitBackgroundClip: 'text',
          WebkitTextFillColor: 'transparent',
          marginBottom: '20px',
          textAlign: 'center'
        }}>
          🛡️ ThreatTrace
        </h1>

        <div style={{
          padding: '10px',
          background: connected ? 'rgba(0,255,136,0.1)' : 'rgba(255,68,68,0.1)',
          borderRadius: '8px',
          marginBottom: '20px',
          textAlign: 'center',
          border: `1px solid ${connected ? '#00ff88' : '#ff4444'}`
        }}>
          {connected ? '🟢 Connected' : '🔴 Disconnected'}
        </div>

        <div style={{ marginBottom: '20px' }}>
          <label style={{ display: 'block', marginBottom: '8px', fontSize: '12px', color: '#888' }}>
            Architecture Type:
          </label>
          <select
            value={scenario}
            onChange={(e) => setScenario(e.target.value)}
            style={{
              width: '100%',
              padding: '10px',
              background: 'rgba(255,255,255,0.1)',
              border: '1px solid rgba(255,255,255,0.2)',
              borderRadius: '6px',
              color: '#fff',
              fontSize: '14px'
            }}
          >
            <option value="orchestrator">🎭 Orchestrator (Graph)</option>
            <option value="chain">⛓️ Linear Chain</option>
          </select>
        </div>

        <div style={{ marginBottom: '20px' }}>
          <label style={{ display: 'block', marginBottom: '8px', fontSize: '12px', color: '#888' }}>
            Task Description:
          </label>
          <textarea
            value={task}
            onChange={(e) => setTask(e.target.value)}
            style={{
              width: '100%',
              padding: '10px',
              background: 'rgba(255,255,255,0.1)',
              border: '1px solid rgba(255,255,255,0.2)',
              borderRadius: '6px',
              color: '#fff',
              fontSize: '13px',
              minHeight: '80px',
              resize: 'vertical'
            }}
          />
        </div>

        <div style={{ marginBottom: '20px' }}>
          <label style={{ display: 'block', marginBottom: '8px', fontSize: '12px', color: '#888' }}>
            Error Probability: {(errorProb * 100).toFixed(0)}%
          </label>
          <input
            type="range"
            min="0"
            max="0.5"
            step="0.05"
            value={errorProb}
            onChange={(e) => setErrorProb(parseFloat(e.target.value))}
            style={{ width: '100%' }}
          />
        </div>

        <button
          onClick={startScenario}
          disabled={running || !connected}
          style={{
            width: '100%',
            padding: '12px',
            background: running ? '#666' : 'linear-gradient(135deg, #00ff88, #00aaff)',
            border: 'none',
            borderRadius: '8px',
            color: running ? '#999' : '#000',
            fontWeight: 'bold',
            cursor: running ? 'not-allowed' : 'pointer',
            marginBottom: '10px',
            fontSize: '14px'
          }}
        >
          {running ? '⏳ Running...' : '▶️ Start Scenario'}
        </button>

        <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '10px', marginBottom: '20px' }}>
          <button
            onClick={exportTrace}
            style={{
              padding: '10px',
              background: 'rgba(255,255,255,0.1)',
              border: '1px solid rgba(255,255,255,0.2)',
              borderRadius: '6px',
              color: '#fff',
              cursor: 'pointer',
              fontSize: '13px'
            }}
          >
            💾 Export
          </button>

          <button
            onClick={() => fileInputRef.current?.click()}
            style={{
              padding: '10px',
              background: 'rgba(255,255,255,0.1)',
              border: '1px solid rgba(255,255,255,0.2)',
              borderRadius: '6px',
              color: '#fff',
              cursor: 'pointer',
              fontSize: '13px'
            }}
          >
            📂 Import
          </button>

          <input
            ref={fileInputRef}
            type="file"
            accept=".json"
            onChange={importTrace}
            style={{ display: 'none' }}
          />
        </div>

        <button
          onClick={replayTrace}
          disabled={!traceData}
          style={{
            width: '100%',
            padding: '10px',
            background: traceData ? 'rgba(255,255,255,0.1)' : 'rgba(255,255,255,0.05)',
            border: '1px solid rgba(255,255,255,0.2)',
            borderRadius: '6px',
            color: traceData ? '#fff' : '#666',
            cursor: traceData ? 'pointer' : 'not-allowed',
            marginBottom: '20px',
            fontSize: '13px'
          }}
        >
          🔄 Replay Trace
        </button>

        {/* Statistics */}
        <div style={{
          padding: '15px',
          background: 'rgba(255,255,255,0.05)',
          borderRadius: '8px',
          marginBottom: '20px'
        }}>
          <h3 style={{ color: '#00ff88', marginBottom: '10px', fontSize: '14px' }}>
            📊 Statistics
          </h3>
          <div style={{ fontSize: '13px', color: '#aaa' }}>
            <div>Total Events: {events.length}</div>
            <div>Agents: {nodes.length}</div>
            <div>Connections: {edges.length}</div>
            <div>Errors Detected: {stats.errors || errors.length}</div>
            <div>Tools Used: {stats.tools || 0}</div>
          </div>
        </div>

        {/* Selected Node Info */}
        {selectedNode && (
          <div style={{
            padding: '15px',
            background: 'rgba(0,255,136,0.1)',
            borderRadius: '8px',
            border: '1px solid rgba(0,255,136,0.3)'
          }}>
            <h3 style={{ color: '#00ff88', marginBottom: '10px', fontSize: '14px' }}>
              🎯 {selectedNode.data.label}
            </h3>
            <div style={{ fontSize: '12px', color: '#aaa' }}>
              <div>ID: {selectedNode.id.substring(0, 8)}...</div>
              <div>Role: {selectedNode.data.role}</div>
              <div>Status: {selectedNode.data.status}</div>
              <div>Tools: {selectedNode.data.tools?.length || 0}</div>
              <div>Errors: {selectedNode.data.errors || 0}</div>
            </div>
          </div>
        )}
      </div>

      {/* Graph Visualization */}
      <div style={{ flex: 1, position: 'relative' }}>
        <ReactFlow
          nodes={nodes}
          edges={edges}
          onNodesChange={onNodesChange}
          onEdgesChange={onEdgesChange}
          onNodeClick={onNodeClick}
          nodeTypes={nodeTypes}
          fitView
          attributionPosition="bottom-left"
        >
          <Controls />
          <MiniMap
            nodeColor={(node) => {
              if (node.data.status === 'error' || node.data.errors > 0) return '#ff4444';
              if (node.data.status === 'running') return '#ffaa00';
              if (node.data.status === 'completed') return '#00ff88';
              return '#00aaff';
            }}
            style={{
              backgroundColor: 'rgba(0,0,0,0.8)',
              border: '1px solid rgba(255,255,255,0.1)'
            }}
          />
          <Background color="#444" gap={20} />

          <Panel position="top-center" style={{
            background: 'rgba(0,0,0,0.8)',
            padding: '10px 20px',
            borderRadius: '8px',
            border: '1px solid rgba(255,255,255,0.1)'
          }}>
            <div style={{ fontSize: '14px', color: '#fff' }}>
              {scenario === 'orchestrator'
                ? '🎭 Orchestrator Architecture - Task distribution graph'
                : '⛓️ Chain Architecture - Sequential processing'}
            </div>
          </Panel>
        </ReactFlow>
      </div>

      {/* Events Panel */}
      <div style={{
        width: '350px',
        background: 'linear-gradient(180deg, rgba(0,0,0,0.8) 0%, rgba(0,0,0,0.6) 100%)',
        borderLeft: '1px solid rgba(255,255,255,0.1)',
        padding: '20px',
        overflowY: 'auto'
      }}>
        <h3 style={{ color: '#00ff88', marginBottom: '15px', fontSize: '16px' }}>
          📜 Event Log
        </h3>

        {/* Error Summary */}
        {errors.length > 0 && (
          <div style={{
            padding: '10px',
            background: 'rgba(255,0,0,0.1)',
            border: '1px solid rgba(255,0,0,0.3)',
            borderRadius: '6px',
            marginBottom: '15px'
          }}>
            <div style={{ color: '#ff8844', fontWeight: 'bold', marginBottom: '5px', fontSize: '13px' }}>
              ⚠️ Errors Detected: {errors.length}
            </div>
            {Object.entries(
              errors.reduce((acc, err) => {
                acc[err.type] = (acc[err.type] || 0) + 1;
                return acc;
              }, {})
            ).map(([type, count]) => (
              <div key={type} style={{ fontSize: '11px', color: '#ffaa88' }}>
                • {type}: {count}
              </div>
            ))}
          </div>
        )}

        <div style={{ maxHeight: 'calc(100vh - 200px)', overflowY: 'auto' }}>
          {events.length === 0 ? (
            <div style={{
              textAlign: 'center',
              color: '#666',
              padding: '40px 20px',
              fontSize: '13px'
            }}>
              No events yet. Start a scenario to see the trace.
            </div>
          ) : (
            events.map((event, idx) => (
              <div
                key={idx}
                style={{
                  padding: '10px',
                  marginBottom: '8px',
                  background: event.type?.includes('error') || event.type?.includes('delegation_error')
                    ? 'rgba(255,0,0,0.1)'
                    : event.type?.includes('tool')
                    ? 'rgba(0,170,255,0.05)'
                    : 'rgba(0,255,136,0.05)',
                  borderLeft: `3px solid ${
                    event.type?.includes('error') ? '#ff4444' :
                    event.type?.includes('tool') ? '#00aaff' :
                    '#00ff88'
                  }`,
                  borderRadius: '4px',
                  fontSize: '12px'
                }}
              >
                <div style={{ display: 'flex', justifyContent: 'space-between', marginBottom: '4px' }}>
                  <span style={{
                    fontWeight: 'bold',
                    color: event.type?.includes('error') ? '#ff4444' : '#00ff88'
                  }}>
                    {event.type}
                  </span>
                  <span style={{ fontSize: '10px', color: '#666' }}>
                    {new Date(event.timestamp).toLocaleTimeString()}
                  </span>
                </div>
                <div style={{ color: '#aaa' }}>
                  {event.agent_name || event.agent_id?.substring(0, 8)}...
                </div>
                {event.task && (
                  <div style={{ fontSize: '11px', color: '#888', marginTop: '4px' }}>
                    📝 {event.task.substring(0, 60)}...
                  </div>
                )}
                {event.tool && (
                  <div style={{ fontSize: '11px', color: '#00aaff', marginTop: '4px' }}>
                    🔧 {event.tool}
                  </div>
                )}
                {event.error_details && (
                  <div style={{ fontSize: '11px', color: '#ff8844', marginTop: '4px' }}>
                    ⚠️ {event.error_details.message || event.error_details.error}
                  </div>
                )}
              </div>
            ))
          )}
        </div>
      </div>
    </div>
  );
}