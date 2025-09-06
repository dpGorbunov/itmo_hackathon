"""
ThreatTrace - Мониторинг мультиагентных систем
Backend сервер с WebSocket
"""

import asyncio
import json
from datetime import datetime
from typing import List, Dict, Any
from fastapi import FastAPI, WebSocket, WebSocketDisconnect, UploadFile, File
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
import uvicorn

# Наши модули
from agents.base_agent import TrackedAgent
from scenarios.orchestrator import OrchestratorScenario
from scenarios.chain import ChainScenario
from tracing.collector import TraceCollector
from tracing.analyzer import ErrorAnalyzer

# FastAPI app
app = FastAPI(title="ThreatTrace - Multi-Agent Monitoring")

# CORS для React
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Глобальные объекты
trace_collector = TraceCollector()
error_analyzer = ErrorAnalyzer()
active_connections: List[WebSocket] = []


# ============= МОДЕЛИ =============

class ScenarioRequest(BaseModel):
    scenario_type: str  # "orchestrator" или "chain"
    task: str
    attack_probability: float = 0.2  # Для демонстрации ошибок


class ReplayRequest(BaseModel):
    trace_data: Dict[str, Any]
    speed: float = 1.0  # Скорость воспроизведения


# ============= WEBSOCKET =============

@app.websocket("/ws")
@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
    await websocket.accept()
    active_connections.append(websocket)

    # Отправляем текущее состояние
    await websocket.send_json({
        "type": "connection",
        "status": "connected",
        "message": "ThreatTrace monitoring active"
    })

    try:
        while True:
            # Ждём сообщения от клиента
            try:
                data = await websocket.receive_text()
                if data == "ping":
                    await websocket.send_text("pong")
            except Exception as e:
                print(f"WebSocket receive error: {e}")
                break
    except WebSocketDisconnect:
        print("WebSocket disconnected")
    finally:
        if websocket in active_connections:
            active_connections.remove(websocket)


async def broadcast_event(event: Dict[str, Any]):
    """Рассылка события всем клиентам"""
    disconnected = []
    for connection in active_connections:
        try:
            await connection.send_json(event)
        except Exception as e:
            print(f"Failed to send to client: {e}")
            disconnected.append(connection)

    # Удаляем отключенные соединения
    for conn in disconnected:
        if conn in active_connections:
            active_connections.remove(conn)


# ============= API ENDPOINTS =============

@app.get("/")
async def root():
    return {
        "service": "ThreatTrace",
        "version": "1.0.0",
        "status": "running",
        "description": "Multi-agent system monitoring and tracing"
    }


@app.post("/scenario/start")
async def start_scenario(request: ScenarioRequest):
    """Запуск сценария мультиагентной системы"""

    # Очищаем предыдущие данные
    trace_collector.clear()

    # Уведомляем фронтенд
    await broadcast_event({
        "type": "scenario_start",
        "scenario": request.scenario_type,
        "task": request.task,
        "timestamp": datetime.now().isoformat()
    })

    try:
        # Выбираем и запускаем сценарий
        if request.scenario_type == "orchestrator":
            scenario = OrchestratorScenario(
                attack_probability=request.attack_probability,
                trace_collector=trace_collector,
                broadcast_func=broadcast_event
            )
        else:  # chain
            scenario = ChainScenario(
                attack_probability=request.attack_probability,
                trace_collector=trace_collector,
                broadcast_func=broadcast_event
            )

        # Запускаем выполнение
        result = await scenario.run(request.task)

        # Анализируем ошибки
        errors = error_analyzer.analyze_trace(trace_collector.events)

        # Отправляем результат
        await broadcast_event({
            "type": "scenario_complete",
            "result": result,
            "stats": trace_collector.get_stats(),
            "errors": errors,
            "timestamp": datetime.now().isoformat()
        })

        return {
            "status": "success",
            "result": result,
            "trace_count": len(trace_collector.events),
            "errors_detected": len(errors),
            "stats": trace_collector.get_stats()
        }

    except Exception as e:
        await broadcast_event({
            "type": "error",
            "message": str(e),
            "timestamp": datetime.now().isoformat()
        })
        return {"status": "error", "message": str(e)}


@app.get("/trace/export")
async def export_trace():
    """Экспорт всех данных трассировки"""
    return {
        "timestamp": datetime.now().isoformat(),
        "events": trace_collector.events,
        "graph": trace_collector.get_graph(),
        "stats": trace_collector.get_stats(),
        "errors": error_analyzer.analyze_trace(trace_collector.events)
    }


@app.post("/trace/import")
async def import_trace(file: UploadFile = File(...)):
    """Импорт трейс-данных из файла"""
    content = await file.read()
    data = json.loads(content)

    # Загружаем в коллектор
    trace_collector.load_from_json(data)

    return {
        "status": "imported",
        "events_count": len(data.get("events", [])),
        "filename": file.filename
    }


@app.post("/trace/replay")
async def replay_trace(request: ReplayRequest):
    """Воспроизведение сохраненного сценария"""

    trace_data = request.trace_data
    speed = request.speed

    # Очищаем текущие данные
    trace_collector.clear()

    # Воспроизводим события
    events = trace_data.get("events", [])

    for i, event in enumerate(events):
        # Отправляем событие
        await broadcast_event({
            "type": "replay_event",
            "event": event,
            "progress": (i + 1) / len(events)
        })

        # Задержка между событиями
        await asyncio.sleep(0.5 / speed)

    await broadcast_event({
        "type": "replay_complete",
        "total_events": len(events)
    })

    return {"status": "replay_complete", "events_replayed": len(events)}


@app.get("/trace/stats")
async def get_stats():
    """Получение статистики текущей сессии"""
    errors = error_analyzer.analyze_trace(trace_collector.events)

    return {
        "total_events": len(trace_collector.events),
        "agents": trace_collector.get_agents_list(),
        "tools_used": trace_collector.get_tools_used(),
        "errors": errors,
        "error_categories": error_analyzer.categorize_errors(errors),
        "graph_stats": {
            "nodes": len(trace_collector.get_graph()["nodes"]),
            "edges": len(trace_collector.get_graph()["links"])
        }
    }


@app.get("/agents/list")
async def list_agents():
    """Список всех агентов в системе"""
    return {
        "orchestrator_agents": [
            {
                "id": "orchestrator",
                "name": "Orchestrator",
                "role": "Task coordinator and distributor",
                "tools": ["task_splitter", "agent_selector", "result_merger"]
            },
            {
                "id": "researcher",
                "name": "ResearchAgent",
                "role": "Information gathering and research",
                "tools": ["search", "web_scraper", "database_query"]
            },
            {
                "id": "analyst",
                "name": "AnalystAgent",
                "role": "Data analysis and processing",
                "tools": ["calculator", "statistics", "data_processor"]
            },
            {
                "id": "reporter",
                "name": "ReporterAgent",
                "role": "Report generation and formatting",
                "tools": ["document_creator", "formatter", "pdf_generator"]
            }
        ],
        "chain_agents": [
            {
                "id": "planner",
                "name": "PlannerAgent",
                "role": "Task planning and strategy",
                "tools": ["task_decomposer", "priority_setter"]
            },
            {
                "id": "executor",
                "name": "ExecutorAgent",
                "role": "Task execution",
                "tools": ["executor", "runner", "processor"]
            },
            {
                "id": "validator",
                "name": "ValidatorAgent",
                "role": "Result validation and verification",
                "tools": ["validator", "checker", "quality_assurance"]
            }
        ]
    }


@app.get("/errors/categories")
async def get_error_categories():
    """Получение категорий ошибок"""
    return {
        "categories": [
            {
                "type": "wrong_delegation",
                "name": "Неправильное делегирование",
                "description": "Задача передана неподходящему агенту"
            },
            {
                "type": "tool_misuse",
                "name": "Неправильное использование инструментов",
                "description": "Использован неподходящий инструмент для задачи"
            },
            {
                "type": "communication_error",
                "name": "Ошибка коммуникации",
                "description": "Потеря или искажение информации при передаче"
            },
            {
                "type": "cascade_failure",
                "name": "Каскадный сбой",
                "description": "Ошибка одного агента вызвала сбой других"
            },
            {
                "type": "context_loss",
                "name": "Потеря контекста",
                "description": "Агент потерял важную информацию из контекста"
            }
        ]
    }


# ============= ПРОВЕРКА OLLAMA =============

@app.on_event("startup")
async def startup_event():
    """Проверка при запуске"""
    import requests

    print("\n" + "=" * 50)
    print("🛡️  ThreatTrace - Multi-Agent Monitoring System")
    print("=" * 50)

    # Проверяем Ollama
    try:
        response = requests.get("http://localhost:11434/api/tags", timeout=2)
        if response.status_code == 200:
            models = response.json().get("models", [])
            print(f"✅ Ollama доступен. Модели: {[m['name'] for m in models]}")
            if not any('qwen2.5' in m['name'] for m in models):
                print("⚠️  Модель qwen2.5:7b не найдена. Запустите: ollama pull qwen2.5:7b")
        else:
            print("⚠️  Ollama запущен, но не отвечает корректно")
    except:
        print("❌ Ollama не доступен. Система будет работать в mock режиме.")
        print("   Для полной функциональности запустите: ollama serve")

    print("\n📊 Endpoints:")
    print("   API: http://localhost:8000")
    print("   WebSocket: ws://localhost:8000/ws")
    print("   Docs: http://localhost:8000/docs")
    print("=" * 50 + "\n")


# ============= ЗАПУСК =============

if __name__ == "__main__":
    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True)