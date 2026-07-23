import asyncio
import os
from dotenv import load_dotenv
from src.core.event_bus import AsyncPriorityEventBus, Priority
from src.core.logger import AsyncAuditLogger

class Orchestrator:
    """Центральный оркестратор — связывает все модули."""
    
    def __init__(self):
        load_dotenv()
        self.redis_host = os.getenv('REDIS_HOST', 'localhost')
        self.redis_port = int(os.getenv('REDIS_PORT', '6379'))
        self.dev_mode = os.getenv('DEV_MODE', 'True').lower() == 'true'
        
        self.event_bus = AsyncPriorityEventBus(self.redis_host, self.redis_port)
        self.logger = AsyncAuditLogger()
        self._running = True
    
    async def start(self):
        """Запуск оркестратора."""
        await self.logger.log('INFO', 'Orchestrator', 'SYSTEM_START', 'Система запускается', actor='system')
        
        # Регистрируем обработчики событий
        await self.event_bus.subscribe('test_command', self.handle_test_command)
        await self.event_bus.subscribe('test_response', self.handle_test_response)  # <-- ДОБАВЛЕНО
        await self.event_bus.subscribe('shutdown', self.handle_shutdown)
        
        # Запускаем фоновые задачи
        asyncio.create_task(self.heartbeat_task())
        asyncio.create_task(self.event_bus.process_events())
        
        await self.logger.log('INFO', 'Orchestrator', 'SYSTEM_READY', 'Оркестратор готов, жду команды')
        print("[SYSTEM] Оркестратор запущен. Жду команды... (введите 'test' для проверки)")
    
    async def heartbeat_task(self):
        """Отправка heartbeat в Redis для Watchdog."""
        while self._running:
            try:
                await self.event_bus.redis.set('watchdog:heartbeat', '{"status":"alive"}', ex=5)
                await asyncio.sleep(2)
            except Exception as e:
                await self.logger.log('ERROR', 'Orchestrator', 'HEARTBEAT_FAIL', f'Ошибка heartbeat: {e}')
                await asyncio.sleep(5)
    
    async def handle_test_command(self, event):
        """Обработчик тестовых команд (для проверки)."""
        data = event['data']
        text = data.get('text', '')
        await self.logger.log('INFO', 'Orchestrator', 'TEST_COMMAND', f'Получена команда: {text}', correlation_id=event.get('correlation_id'))
        print(f"[TEST] Выполняется команда: {text}")
        await self.event_bus.publish(Priority.P1_HIGH, 'test_response', {'response': f'Выполнено: {text}'})
    
    async def handle_test_response(self, event):
        """Обработчик ответа на тестовую команду."""
        data = event['data']
        response_text = data.get('response', 'Нет ответа')
        print(f"[SYSTEM] Получен ответ: {response_text}")
    
    async def handle_shutdown(self, event):
        """Обработка сигнала завершения."""
        await self.logger.log('INFO', 'Orchestrator', 'SHUTDOWN', 'Получен сигнал завершения')
        self._running = False
        await self.event_bus.shutdown()
        await self.logger.shutdown()
        print("[SYSTEM] Завершение работы.")
        # Больше НЕ вызываем stop() здесь — пусть main.py сам завершит цикл
    
    async def send_test_event(self, text="test"):
        """Публичный метод для отправки тестового события из консоли."""
        await self.event_bus.publish(Priority.P1_HIGH, 'test_command', {'text': text}, correlation_id='test_corr')