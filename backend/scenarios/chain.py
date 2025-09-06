"""
Линейный сценарий - последовательная цепочка агентов
"""

import os
from agents.base_agent import TrackedAgent


class ChainScenario:
    """Сценарий с линейной цепочкой выполнения"""

    def __init__(self, attack_probability=0.2, trace_collector=None, broadcast_func=None):
        self.attack_prob = attack_probability
        self.trace_collector = trace_collector
        self.broadcast_func = broadcast_func

        # Проверяем доступность Ollama
        use_mock = self._check_ollama()

        # Создаем цепочку агентов: Planner -> Executor -> Validator
        self.agents = [
            TrackedAgent(
                name="PlannerAgent",
                role="strategic planner and task decomposer",
                agent_type="planner",
                error_probability=attack_probability,
                trace_collector=trace_collector,
                broadcast_func=broadcast_func,
                use_mock=use_mock
            ),
            TrackedAgent(
                name="ExecutorAgent",
                role="task executor and implementation specialist",
                agent_type="executor",
                error_probability=attack_probability,
                trace_collector=trace_collector,
                broadcast_func=broadcast_func,
                use_mock=use_mock
            ),
            TrackedAgent(
                name="ValidatorAgent",
                role="quality validator and result checker",
                agent_type="validator",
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
                return False
        except:
            pass
        return True

    async def run(self, task: str):
        """
        Запускает линейную цепочку выполнения
        Структура: PlannerAgent -> ExecutorAgent -> ValidatorAgent
        """

        # Отправляем уведомление о структуре сценария
        if self.broadcast_func:
            await self.broadcast_func({
                "type": "scenario_structure",
                "structure": "chain",
                "agents": ["PlannerAgent", "ExecutorAgent", "ValidatorAgent"],
                "description": "Linear chain of task execution"
            })

        result = task
        parent_id = None
        chain_results = []

        # Последовательное выполнение через цепочку
        for i, agent in enumerate(self.agents):
            # Формируем задачу для текущего агента
            if i == 0:
                current_task = f"Create a plan for: {task}"
            elif i == 1:
                current_task = f"Execute the plan: {result}"
            else:
                current_task = f"Validate the execution: {result}"

            # Выполняем задачу
            agent_result = await agent.execute(current_task, parent_id)

            # Сохраняем результат
            chain_results.append({
                "agent": agent.name,
                "result": agent_result
            })

            # Обновляем для следующего агента
            parent_id = agent.id

            # Обрабатываем результат
            if agent_result.get("status") == "error":
                # Если произошла ошибка, продолжаем с пометкой
                result = f"[ERROR from {agent.name}: {agent_result.get('error_type', 'unknown')}] {result}"
            else:
                result = agent_result.get("output", result)

        return {
            "status": "chain_complete",
            "final_result": result,
            "agents_used": [a.name for a in self.agents],
            "chain_results": chain_results
        }