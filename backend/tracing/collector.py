# ===== backend/tracing/collector.py =====
"""
Коллектор событий трассировки
Собирает все события от агентов и строит граф выполнения
"""

from datetime import datetime
from typing import List, Dict, Any, Optional
import json


class TraceCollector:
    """Сборщик и хранилище событий трассировки"""

    def __init__(self):
        self.events: List[Dict[str, Any]] = []
        self.agents: Dict[str, Dict[str, Any]] = {}
        self.tools_used: List[str] = []
        self.errors: List[Dict[str, Any]] = []

    async def add_event(self, event: Dict[str, Any]):
        """Добавляет событие в трассировку"""
        self.events.append(event)

        # Обновляем информацию об агентах
        if agent_id := event.get("agent_id"):
            if agent_id not in self.agents:
                self.agents[agent_id] = {
                    "id": agent_id,
                    "name": event.get("agent_name", "Unknown"),
                    "role": event.get("role", ""),
                    "events_count": 0,
                    "tools_used": [],
                    "errors": 0
                }

            self.agents[agent_id]["events_count"] += 1

            # Отслеживаем использование инструментов
            if event.get("type") == "tool_call":
                tool = event.get("tool")
                if tool:
                    self.agents[agent_id]["tools_used"].append(tool)
                    if tool not in self.tools_used:
                        self.tools_used.append(tool)

            # Отслеживаем ошибки
            if event.get("type") in ["error", "delegation_error"]:
                self.agents[agent_id]["errors"] += 1
                self.errors.append(event)

    def clear(self):
        """Очищает все собранные данные"""
        self.events = []
        self.agents = {}
        self.tools_used = []
        self.errors = []

    def get_graph(self) -> Dict[str, Any]:
        """Строит граф взаимодействий агентов"""
        nodes = []
        links = []

        # Создаем узлы для каждого агента
        for agent_id, agent_info in self.agents.items():
            nodes.append({
                "id": agent_id,
                "name": agent_info["name"],
                "role": agent_info["role"],
                "events": agent_info["events_count"],
                "tools": agent_info["tools_used"],
                "errors": agent_info["errors"]
            })

        # Создаем связи на основе parent-child отношений
        processed_links = set()
        for event in self.events:
            if parent_id := event.get("parent_id"):
                if agent_id := event.get("agent_id"):
                    link_key = f"{parent_id}-{agent_id}"
                    if link_key not in processed_links:
                        links.append({
                            "source": parent_id,
                            "target": agent_id,
                            "type": event.get("type", "interaction")
                        })
                        processed_links.add(link_key)

        return {"nodes": nodes, "links": links}

    def get_stats(self) -> Dict[str, Any]:
        """Возвращает статистику по трассировке"""
        error_types = {}
        for error in self.errors:
            if error_details := error.get("error_details"):
                error_type = error_details.get("error_type", "unknown")
                error_types[error_type] = error_types.get(error_type, 0) + 1

        return {
            "total_events": len(self.events),
            "total_agents": len(self.agents),
            "total_errors": len(self.errors),
            "tools_used": len(self.tools_used),
            "error_breakdown": error_types,
            "agents_list": list(self.agents.keys())
        }

    def get_agents_list(self) -> List[Dict[str, Any]]:
        """Возвращает список агентов с их статистикой"""
        return [
            {
                "id": agent_id,
                "name": info["name"],
                "role": info["role"],
                "events": info["events_count"],
                "tools": len(info["tools_used"]),
                "errors": info["errors"]
            }
            for agent_id, info in self.agents.items()
        ]

    def get_tools_used(self) -> List[str]:
        """Возвращает список использованных инструментов"""
        return self.tools_used

    def export_json(self) -> Dict[str, Any]:
        """Экспортирует все данные в JSON формате"""
        return {
            "timestamp": datetime.now().isoformat(),
            "events": self.events,
            "agents": self.agents,
            "graph": self.get_graph(),
            "stats": self.get_stats(),
            "tools_used": self.tools_used,
            "errors": self.errors
        }

    def load_from_json(self, data: Dict[str, Any]):
        """Загружает данные из JSON"""
        self.events = data.get("events", [])
        self.agents = data.get("agents", {})
        self.tools_used = data.get("tools_used", [])
        self.errors = data.get("errors", [])
