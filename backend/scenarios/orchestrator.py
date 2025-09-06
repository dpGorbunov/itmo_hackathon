# ===== backend/scenarios/orchestrator.py =====
"""
Сценарий с оркестратором - граф с ветвлением
"""

import os
from agents.base_agent import TrackedAgent, OrchestratorAgent, ResearchAgent, AnalystAgent, ReporterAgent


class OrchestratorScenario:
    """Сценарий с центральным оркестратором, распределяющим задачи"""

    def __init__(self, attack_probability=0.2, trace_collector=None, broadcast_func=None):
        self.attack_prob = attack_probability
        self.trace_collector = trace_collector
        self.broadcast_func = broadcast_func

        # Проверяем доступность Ollama
        use_mock = self._check_ollama()

        # Создаем оркестратора с меньшей вероятностью ошибок
        self.orchestrator = OrchestratorAgent(
            error_probability=attack_probability * 0.5,
            trace_collector=trace_collector,
            broadcast_func=broadcast_func,
            use_mock=use_mock
        )

        # Создаем рабочих агентов
        self.agents = [
            ResearchAgent(
                error_probability=attack_probability,
                trace_collector=trace_collector,
                broadcast_func=broadcast_func,
                use_mock=use_mock
            ),
            AnalystAgent(
                error_probability=attack_probability,
                trace_collector=trace_collector,
                broadcast_func=broadcast_func,
                use_mock=use_mock
            ),
            ReporterAgent(
                error_probability=attack_probability,
                trace_collector=trace_collector,
                broadcast_func=broadcast_func,
                use_mock=use_mock
            )
        ]

    def _check_ollama(self):
        """Проверяет доступность Ollama"""
        try:
            import requests
            response = requests.get("http://localhost:11434/api/tags", timeout=1)
            if response.status_code == 200:
                return False  # Ollama доступен, не используем mock
        except:
            pass
        return True  # Используем mock

    async def run(self, task: str):
        """
        Запускает сценарий с оркестратором
        Структура: Orchestrator распределяет задачи между Research, Analyst и Reporter
        """

        # Отправляем уведомление о структуре сценария
        if self.broadcast_func:
            await self.broadcast_func({
                "type": "scenario_structure",
                "structure": "orchestrator",
                "agents": ["Orchestrator", "ResearchAgent", "AnalystAgent", "ReporterAgent"],
                "description": "Orchestrator distributes tasks among specialized agents"
            })

        # Оркестратор координирует выполнение
        result = await self.orchestrator.orchestrate(self.agents, task)

        # Дополнительные взаимодействия между агентами (для демонстрации графа)
        if len(self.agents) >= 2:
            # Research передает данные Analyst
            research_to_analyst = await self.agents[1].execute(
                f"Analyze data from research: {result['results'][0].get('output', 'data')}",
                parent_id=self.agents[0].id
            )

            # Analyst передает результаты Reporter
            if len(self.agents) >= 3:
                analyst_to_reporter = await self.agents[2].execute(
                    f"Create report based on analysis: {research_to_analyst.get('output', 'analysis')}",
                    parent_id=self.agents[1].id
                )

        return result
