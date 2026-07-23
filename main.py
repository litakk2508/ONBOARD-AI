import asyncio
import sys
import os
from pathlib import Path

# Добавляем корень проекта в sys.path, чтобы импорты работали
sys.path.insert(0, str(Path(__file__).parent))

from src.core.orchestrator import Orchestrator

async def console_input(orchestrator):
    """Читает команды из консоли и отправляет в оркестратор."""
    loop = asyncio.get_event_loop()
    while True:
        try:
            user_input = await loop.run_in_executor(None, sys.stdin.readline)
            if not user_input:
                continue
            user_input = user_input.strip()
            if user_input.lower() in ['exit', 'quit', 'shutdown']:
                await orchestrator.event_bus.publish(Priority.P0_CRITICAL, 'shutdown', {})
                break
            # Отправляем любую другую команду как тестовую
            await orchestrator.send_test_event(user_input)
        except Exception as e:
            print(f"[ERROR] Ошибка ввода: {e}")

async def main():
    orchestrator = Orchestrator()
    await orchestrator.start()
    # Запускаем консольный ввод
    await console_input(orchestrator)

if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\n[SYSTEM] Принудительная остановка.") 
