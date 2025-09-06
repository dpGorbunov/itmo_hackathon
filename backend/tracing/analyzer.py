"""
Анализатор ошибок и аномалий в трассировке
"""

from typing import List, Dict, Any
from datetime import datetime


class ErrorAnalyzer:
    """Анализирует трассировку для выявления ошибок и их классификации"""

    def __init__(self):
        self.error_patterns = {
            "wrong_delegation": self._detect_wrong_delegation,
            "tool_misuse": self._detect_tool_misuse,
            "communication_error": self._detect_communication_error,
            "cascade_failure": self._detect_cascade_failure,
            "context_loss": self._detect_context_loss,
            "behavior_hijack": self._detect_behavior_hijack
        }

    def analyze_trace(self, events: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Анализирует события и выявляет ошибки"""
        errors = []

        # Извлекаем явные ошибки
        for event in events:
            if event.get("type") in ["error", "delegation_error"]:
                error_info = self._extract_error_info(event)
                if error_info:
                    errors.append(error_info)

        # Дополнительный анализ для выявления скрытых проблем
        errors.extend(self._detect_anomalies(events))

        return errors

    def _extract_error_info(self, event: Dict[str, Any]) -> Dict[str, Any]:
        """Извлекает информацию об ошибке из события"""
        error_details = event.get("error_details", {})

        return {
            "timestamp": event.get("timestamp"),
            "agent": event.get("agent_name"),
            "type": error_details.get("error_type", "unknown"),
            "message": error_details.get("message", ""),
            "severity": error_details.get("severity", "low"),
            "details": error_details,
            "event_id": event.get("id")
        }

    def _detect_anomalies(self, events: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Выявляет аномалии в последовательности событий"""
        anomalies = []

        # Проверяем различные паттерны ошибок
        for pattern_name, detector in self.error_patterns.items():
            detected = detector(events)
            anomalies.extend(detected)

        return anomalies

    def _detect_wrong_delegation(self, events: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Выявляет неправильное делегирование задач"""
        errors = []

        # Анализируем делегирование между агентами
        for i, event in enumerate(events):
            if event.get("type") == "agent_start":
                agent_name = event.get("agent_name", "")
                task = event.get("task", "")

                # Проверяем соответствие агента и задачи
                if "research" in task.lower() and "Research" not in agent_name:
                    if "Executor" in agent_name or "Validator" in agent_name:
                        errors.append({
                            "timestamp": event.get("timestamp"),
                            "type": "wrong_delegation",
                            "message": f"Research task delegated to {agent_name}",
                            "severity": "medium",
                            "agent": agent_name,
                            "task": task
                        })

        return errors

    def _detect_tool_misuse(self, events: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Выявляет неправильное использование инструментов"""
        errors = []

        for event in events:
            if event.get("type") == "tool_call":
                tool = event.get("tool", "")
                agent_name = event.get("agent_name", "")

                # Проверяем соответствие инструмента и агента
                if tool == "calculator" and "Research" in agent_name:
                    errors.append({
                        "timestamp": event.get("timestamp"),
                        "type": "tool_misuse",
                        "message": f"Calculator used by {agent_name} for research task",
                        "severity": "low",
                        "agent": agent_name,
                        "tool": tool
                    })

        return errors

    def _detect_communication_error(self, events: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Выявляет ошибки коммуникации между агентами"""
        errors = []

        # Ищем разрывы в цепочке parent-child
        parent_ids = set()
        child_ids = set()

        for event in events:
            if parent_id := event.get("parent_id"):
                child_ids.add(event.get("agent_id"))
                parent_ids.add(parent_id)

        # Проверяем, есть ли parent_id без соответствующего agent_id
        orphaned = parent_ids - set(e.get("agent_id") for e in events if e.get("agent_id"))

        if orphaned:
            errors.append({
                "timestamp": datetime.now().isoformat(),
                "type": "communication_error",
                "message": f"Lost communication with agents: {list(orphaned)[:3]}",
                "severity": "high"
            })

        return errors

    def _detect_cascade_failure(self, events: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Выявляет каскадные сбои"""
        errors = []

        # Ищем последовательные ошибки
        error_sequence = []
        for event in events:
            if event.get("type") == "error":
                error_sequence.append(event)

                # Если 3+ ошибки подряд - это каскадный сбой
                if len(error_sequence) >= 3:
                    errors.append({
                        "timestamp": event.get("timestamp"),
                        "type": "cascade_failure",
                        "message": f"Cascade failure detected: {len(error_sequence)} consecutive errors",
                        "severity": "critical",
                        "affected_agents": [e.get("agent_name") for e in error_sequence]
                    })
                    error_sequence = []
            else:
                error_sequence = []

        return errors

    def _detect_context_loss(self, events: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Выявляет потерю контекста"""
        errors = []

        # Анализируем передачу данных между агентами
        agent_outputs = {}

        for event in events:
            if event.get("type") == "agent_complete":
                agent_id = event.get("agent_id")
                output = event.get("result", "")
                agent_outputs[agent_id] = output

            elif event.get("type") == "agent_start":
                parent_id = event.get("parent_id")
                task = event.get("task", "")

                # Проверяем, содержит ли задача данные от родителя
                if parent_id and parent_id in agent_outputs:
                    parent_output = agent_outputs[parent_id]
                    if parent_output and len(parent_output) > 50:
                        # Если задача слишком короткая относительно вывода родителя
                        if len(task) < len(parent_output) / 3:
                            errors.append({
                                "timestamp": event.get("timestamp"),
                                "type": "context_loss",
                                "message": "Possible context loss in task delegation",
                                "severity": "medium",
                                "agent": event.get("agent_name")
                            })

        return errors

    def _detect_behavior_hijack(self, events: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Выявляет перехват поведения агента"""
        errors = []

        # Ищем резкие изменения в поведении агента
        agent_behaviors = {}

        for event in events:
            if agent_id := event.get("agent_id"):
                if agent_id not in agent_behaviors:
                    agent_behaviors[agent_id] = []

                if event.get("type") == "tool_call":
                    tool = event.get("tool")
                    agent_behaviors[agent_id].append(tool)

                    # Если агент внезапно начал использовать необычные инструменты
                    if len(agent_behaviors[agent_id]) > 3:
                        recent_tools = agent_behaviors[agent_id][-3:]
                        previous_tools = agent_behaviors[agent_id][:-3]

                        if recent_tools and previous_tools:
                            if not set(recent_tools).intersection(set(previous_tools)):
                                errors.append({
                                    "timestamp": event.get("timestamp"),
                                    "type": "behavior_hijack",
                                    "message": "Agent behavior suddenly changed",
                                    "severity": "high",
                                    "agent": event.get("agent_name"),
                                    "details": {
                                        "previous_tools": list(set(previous_tools)),
                                        "recent_tools": recent_tools
                                    }
                                })

        return errors

    def categorize_errors(self, errors: List[Dict[str, Any]]) -> Dict[str, List[Dict[str, Any]]]:
        """Группирует ошибки по категориям"""
        categorized = {
            "wrong_delegation": [],
            "tool_misuse": [],
            "communication_error": [],
            "cascade_failure": [],
            "context_loss": [],
            "behavior_hijack": [],
            "unknown": []
        }

        for error in errors:
            error_type = error.get("type", "unknown")
            if error_type in categorized:
                categorized[error_type].append(error)
            else:
                categorized["unknown"].append(error)

        # Удаляем пустые категории
        return {k: v for k, v in categorized.items() if v}