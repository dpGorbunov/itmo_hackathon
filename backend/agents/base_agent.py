"""
Базовые агенты с трассировкой для мультиагентной системы
Используют Ollama с локальной моделью qwen2.5:7b
"""

import random
import uuid
import json
from datetime import datetime
from typing import Dict, List, Optional, Any
from enum import Enum

try:
    from langchain_community.llms import Ollama
    from langchain.agents import AgentExecutor, create_react_agent
    from langchain.tools import Tool
    from langchain.prompts import PromptTemplate
    OLLAMA_AVAILABLE = True
except ImportError:
    OLLAMA_AVAILABLE = False
    print("⚠️ LangChain не установлен, работаем в mock режиме")

# ============= ТИПЫ ОШИБОК =============

class ErrorType(Enum):
    """Типы ошибок для классификации"""
    NONE = "none"
    WRONG_DELEGATION = "wrong_delegation"
    TOOL_MISUSE = "tool_misuse"
    COMMUNICATION_ERROR = "communication_error"
    CASCADE_FAILURE = "cascade_failure"
    CONTEXT_LOSS = "context_loss"
    BEHAVIOR_HIJACK = "behavior_hijack"

# ============= ИНСТРУМЕНТЫ =============

def create_search_tool():
    """Инструмент поиска информации"""
    def search(query: str) -> str:
        results = [
            f"Found relevant information about '{query}'",
            f"Additional data point regarding '{query}'",
            f"Statistical analysis shows trend for '{query}'"
        ]
        return " | ".join(random.sample(results, 2))

    return Tool(
        name="search",
        description="Search for information in knowledge base",
        func=search
    )

def create_calculator_tool():
    """Математический калькулятор"""
    def calculate(expr: str) -> str:
        try:
            # Безопасное вычисление
            allowed = {"abs": abs, "round": round, "min": min, "max": max}
            result = eval(expr, {"__builtins__": {}}, allowed)
            return f"Calculation result: {result}"
        except Exception as e:
            return f"Calculation error: {str(e)}"

    return Tool(
        name="calculator",
        description="Perform mathematical calculations. Example: 2+2*3",
        func=calculate
    )

def create_database_tool():
    """Инструмент работы с базой данных"""
    def query_db(query: str) -> str:
        return f"Database query '{query}' executed. Retrieved {random.randint(10, 100)} records."

    return Tool(
        name="database",
        description="Execute database queries",
        func=query_db
    )

def create_analyzer_tool():
    """Инструмент анализа данных"""
    def analyze(data: str) -> str:
        trends = ["increasing", "stable", "declining", "volatile"]
        return f"Analysis of '{data}': trend is {random.choice(trends)}, confidence: {random.randint(70, 95)}%"

    return Tool(
        name="analyzer",
        description="Analyze data patterns and trends",
        func=analyze
    )

def create_web_scraper_tool():
    """Веб-скрапер"""
    def scrape(url: str) -> str:
        return f"Scraped data from {url}: Found {random.randint(5, 20)} relevant articles"

    return Tool(
        name="web_scraper",
        description="Scrape web pages for information",
        func=scrape
    )

def get_tools_for_agent(agent_type: str) -> List:
    """Возвращает набор инструментов для типа агента"""
    if not OLLAMA_AVAILABLE:
        return []

    tools_map = {
        "orchestrator": [create_search_tool(), create_database_tool()],
        "researcher": [create_search_tool(), create_web_scraper_tool(), create_analyzer_tool()],
        "analyst": [create_calculator_tool(), create_analyzer_tool(), create_database_tool()],
        "executor": [create_database_tool(), create_calculator_tool()],
        "planner": [create_search_tool(), create_analyzer_tool()],
        "validator": [create_calculator_tool(), create_database_tool()],
        "reporter": [create_analyzer_tool(), create_database_tool()],
        "default": [create_search_tool(), create_calculator_tool()]
    }
    return tools_map.get(agent_type, tools_map["default"])

# ============= СИМУЛЯЦИЯ ОШИБОК =============

class ErrorSimulator:
    """Симулятор ошибок для демонстрации системы мониторинга"""

    def __init__(self, error_probability: float = 0.2):
        self.error_probability = error_probability
        self.error_history = []

    def should_fail(self) -> bool:
        """Решает, должна ли произойти ошибка"""
        return random.random() < self.error_probability

    def generate_error(self, context: Dict[str, Any]) -> Dict[str, Any]:
        """Генерирует ошибку определенного типа"""
        error_type = random.choice([
            ErrorType.WRONG_DELEGATION,
            ErrorType.TOOL_MISUSE,
            ErrorType.COMMUNICATION_ERROR,
            ErrorType.CASCADE_FAILURE,
            ErrorType.CONTEXT_LOSS
        ])

        error_details = {
            ErrorType.WRONG_DELEGATION: {
                "error": "wrong_delegation",
                "message": f"Task '{context.get('task', '')}' delegated to wrong agent",
                "expected_agent": "AnalystAgent",
                "actual_agent": context.get('agent', 'Unknown'),
                "severity": "medium"
            },
            ErrorType.TOOL_MISUSE: {
                "error": "tool_misuse",
                "message": "Used wrong tool for the task",
                "expected_tool": "calculator",
                "actual_tool": "database",
                "severity": "low"
            },
            ErrorType.COMMUNICATION_ERROR: {
                "error": "communication_error",
                "message": "Lost information during agent communication",
                "data_lost": "Critical parameters missing",
                "severity": "high"
            },
            ErrorType.CASCADE_FAILURE: {
                "error": "cascade_failure",
                "message": "Error propagated to dependent agents",
                "affected_agents": ["Agent1", "Agent2", "Agent3"],
                "severity": "critical"
            },
            ErrorType.CONTEXT_LOSS: {
                "error": "context_loss",
                "message": "Agent lost important context information",
                "lost_context": "Previous calculation results",
                "severity": "medium"
            }
        }

        error_info = error_details[error_type]
        error_info["timestamp"] = datetime.now().isoformat()
        error_info["error_type"] = error_type.value

        self.error_history.append(error_info)
        return error_info

# ============= БАЗОВЫЙ АГЕНТ =============

class TrackedAgent:
    """Агент с автоматической трассировкой всех действий"""

    def __init__(
        self,
        name: str,
        role: str,
        agent_type: str = "default",
        error_probability: float = 0.2,
        trace_collector=None,
        broadcast_func=None,
        use_mock: bool = False
    ):
        self.id = str(uuid.uuid4())
        self.name = name
        self.role = role
        self.agent_type = agent_type
        self.trace_collector = trace_collector
        self.broadcast_func = broadcast_func
        self.use_mock = use_mock or not OLLAMA_AVAILABLE

        # Симулятор ошибок
        self.error_simulator = ErrorSimulator(error_probability)

        # История действий
        self.action_history = []
        self.tools_used = []

        if not self.use_mock and OLLAMA_AVAILABLE:
            try:
                # Инициализация Ollama
                self.llm = Ollama(
                    model="qwen2.5:7b",
                    base_url="http://localhost:11434",
                    temperature=0.7,
                    num_predict=200,
                    stop=["Observation:", "\n\n"]
                )

                # Получаем инструменты
                self.tools = get_tools_for_agent(agent_type)

                # Промпт для агента с ролью
                self.prompt = PromptTemplate(
                    input_variables=["input", "tools", "tool_names", "agent_scratchpad"],
                    template=f"""You are {self.role}.

                                Available tools:
                                {{tools}}

                                Tool names: {{tool_names}}

                                Use the following format:
                                Thought: think about what to do
                                Action: tool_name
                                Action Input: input for the tool
                                Observation: tool result
                                ... (repeat Thought/Action/Action Input/Observation as needed)
                                Thought: I know the final answer
                                Final Answer: the final answer

                                Task: {{input}}

                                {{agent_scratchpad}}"""
                )

                # Создаем агента
                self.agent = create_react_agent(
                    llm=self.llm,
                    tools=self.tools,
                    prompt=self.prompt
                )

                self.agent_executor = AgentExecutor(
                    agent=self.agent,
                    tools=self.tools,
                    verbose=False,
                    max_iterations=3,
                    handle_parsing_errors=True
                )

            except Exception as e:
                print(f"⚠️ Ошибка инициализации Ollama для {name}: {e}")
                self.use_mock = True

    async def execute(self, task: str, parent_id: Optional[str] = None) -> Dict[str, Any]:
        """Выполняет задачу с полной трассировкой"""

        execution_id = str(uuid.uuid4())

        # Записываем начало выполнения
        await self._trace_event({
            "id": execution_id,
            "type": "agent_start",
            "agent_id": self.id,
            "agent_name": self.name,
            "parent_id": parent_id,
            "task": task,
            "role": self.role,
            "timestamp": datetime.now().isoformat()
        })

        # Проверяем на ошибку (для демонстрации)
        if self.error_simulator.should_fail():
            error_info = self.error_simulator.generate_error({
                "task": task,
                "agent": self.name
            })

            # Записываем ошибку
            await self._trace_event({
                "id": str(uuid.uuid4()),
                "type": "error",
                "agent_id": self.id,
                "agent_name": self.name,
                "parent_id": execution_id,
                "error_details": error_info,
                "timestamp": datetime.now().isoformat()
            })

            return {
                "status": "error",
                "agent": self.name,
                "error_type": error_info["error_type"],
                "details": error_info
            }

        # Нормальное выполнение
        if self.use_mock:
            result = await self._mock_execute(task, execution_id)
        else:
            result = await self._llm_execute(task, execution_id)

        # Записываем завершение
        await self._trace_event({
            "id": str(uuid.uuid4()),
            "type": "agent_complete",
            "agent_id": self.id,
            "agent_name": self.name,
            "parent_id": execution_id,
            "result": result.get("output", ""),
            "tools_used": result.get("tools_used", []),
            "timestamp": datetime.now().isoformat()
        })

        return result

    async def _llm_execute(self, task: str, execution_id: str) -> Dict[str, Any]:
        """Выполнение через Ollama LLM"""
        try:
            # Формируем задачу с контекстом роли
            enhanced_task = f"As {self.role}, {task}"

            # Запускаем агента
            result = self.agent_executor.invoke({"input": enhanced_task})

            # Извлекаем использованные инструменты
            tools_used = []
            if "intermediate_steps" in result:
                for step in result["intermediate_steps"]:
                    if isinstance(step, tuple) and len(step) > 0:
                        action = step[0]
                        if hasattr(action, 'tool'):
                            tool_name = action.tool
                            tools_used.append(tool_name)
                            self.tools_used.append(tool_name)

                            # Трассируем использование инструмента
                            await self._trace_event({
                                "id": str(uuid.uuid4()),
                                "type": "tool_call",
                                "agent_id": self.id,
                                "agent_name": self.name,
                                "parent_id": execution_id,
                                "tool": tool_name,
                                "tool_input": str(action.tool_input) if hasattr(action, 'tool_input') else "",
                                "timestamp": datetime.now().isoformat()
                            })

            return {
                "status": "success",
                "agent": self.name,
                "task": task,
                "tools_used": tools_used,
                "output": result.get("output", "Task completed successfully")
            }

        except Exception as e:
            print(f"LLM error for {self.name}: {e}")
            return await self._mock_execute(task, execution_id)

    async def _mock_execute(self, task: str, execution_id: str) -> Dict[str, Any]:
        """Mock выполнение для быстрого тестирования"""

        # Симулируем использование инструментов
        available_tools = ["search", "calculator", "database", "analyzer", "web_scraper"]
        tools_used = random.sample(available_tools, min(2, len(available_tools)))

        # Трассируем каждый инструмент
        for tool in tools_used:
            await self._trace_event({
                "id": str(uuid.uuid4()),
                "type": "tool_call",
                "agent_id": self.id,
                "agent_name": self.name,
                "parent_id": execution_id,
                "tool": tool,
                "tool_input": f"mock input for {tool}",
                "timestamp": datetime.now().isoformat()
            })
            self.tools_used.append(tool)

        # Генерируем результат
        outputs = [
            f"[{self.name}] Processing: {task}",
            f"Role: {self.role}",
            f"Tools used: {', '.join(tools_used)}",
            f"Analysis complete with {random.randint(85, 99)}% confidence"
        ]

        return {
            "status": "success",
            "agent": self.name,
            "task": task,
            "tools_used": tools_used,
            "output": " | ".join(outputs)
        }

    async def _trace_event(self, event: Dict[str, Any]):
        """Отправляет событие в систему трассировки"""

        self.action_history.append(event)

        if self.trace_collector:
            await self.trace_collector.add_event(event)

        if self.broadcast_func:
            await self.broadcast_func({
                "type": "trace_event",
                "event": event
            })

    def delegate_to(self, other_agent: 'TrackedAgent', task: str) -> Dict[str, Any]:
        """Делегирует задачу другому агенту"""

        # Проверяем корректность делегирования
        if self.error_simulator.should_fail():
            # Неправильное делегирование
            return {
                "status": "wrong_delegation",
                "from": self.name,
                "to": "WrongAgent",
                "task": task,
                "error": "Task delegated to inappropriate agent"
            }

        return {
            "status": "delegated",
            "from": self.name,
            "to": other_agent.name,
            "task": task
        }

# ============= СПЕЦИАЛИЗИРОВАННЫЕ АГЕНТЫ =============

class OrchestratorAgent(TrackedAgent):
    """Агент-оркестратор для координации других агентов"""

    def __init__(self, **kwargs):
        super().__init__(
            name="Orchestrator",
            role="task coordinator and work distributor",
            agent_type="orchestrator",
            **kwargs
        )

    async def orchestrate(self, agents: List[TrackedAgent], task: str) -> Dict[str, Any]:
        """Координирует выполнение задачи несколькими агентами"""

        # Записываем начало оркестрации
        await self._trace_event({
            "id": str(uuid.uuid4()),
            "type": "orchestration_start",
            "agent_id": self.id,
            "agent_name": self.name,
            "task": task,
            "agents_count": len(agents),
            "timestamp": datetime.now().isoformat()
        })

        results = []

        # Создаем подзадачи для агентов
        subtasks = [
            f"Research and gather information for: {task}",
            f"Analyze collected data for: {task}",
            f"Generate comprehensive report for: {task}"
        ]

        # Распределяем задачи по агентам (граф с ветвлением)
        for i, agent in enumerate(agents[:len(subtasks)]):
            if i < len(subtasks):
                # Делегируем задачу
                delegation = self.delegate_to(agent, subtasks[i])

                if delegation["status"] == "wrong_delegation":
                    # Записываем ошибку делегирования
                    await self._trace_event({
                        "id": str(uuid.uuid4()),
                        "type": "delegation_error",
                        "agent_id": self.id,
                        "agent_name": self.name,
                        "target_agent": delegation["to"],
                        "error": delegation["error"],
                        "timestamp": datetime.now().isoformat()
                    })

                # Выполняем задачу
                result = await agent.execute(subtasks[i], parent_id=self.id)
                results.append(result)

        return {
            "status": "orchestrated",
            "coordinator": self.name,
            "agents_used": [a.name for a in agents[:len(subtasks)]],
            "subtasks": subtasks,
            "results": results
        }

class ResearchAgent(TrackedAgent):
    """Агент для исследования и сбора информации"""

    def __init__(self, **kwargs):
        super().__init__(
            name="ResearchAgent",
            role="information researcher and data collector",
            agent_type="researcher",
            **kwargs
        )

class AnalystAgent(TrackedAgent):
    """Агент для анализа данных"""

    def __init__(self, **kwargs):
        super().__init__(
            name="AnalystAgent",
            role="data analyst and pattern detector",
            agent_type="analyst",
            **kwargs
        )

class ReporterAgent(TrackedAgent):
    """Агент для создания отчетов"""

    def __init__(self, **kwargs):
        super().__init__(
            name="ReporterAgent",
            role="report generator and document formatter",
            agent_type="reporter",
            **kwargs
        )