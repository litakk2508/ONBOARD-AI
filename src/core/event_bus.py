import asyncio
import json
import redis.asyncio as redis
from enum import IntEnum

class Priority(IntEnum):
    P0_CRITICAL = 0
    P1_HIGH = 1
    P2_MEDIUM = 2
    P3_LOW = 3

class AsyncPriorityEventBus:
    """Асинхронная приоритетная шина событий на Redis + asyncio."""
    
    def __init__(self, redis_host='localhost', redis_port=6379, max_queue_size=50):
        self.redis = redis.Redis(host=redis_host, port=redis_port, decode_responses=True)
        self._queues = {
            Priority.P0_CRITICAL: asyncio.PriorityQueue(),
            Priority.P1_HIGH: asyncio.PriorityQueue(),
            Priority.P2_MEDIUM: asyncio.PriorityQueue(),
            Priority.P3_LOW: asyncio.PriorityQueue(),
        }
        self.max_queue_size = max_queue_size
        self._subscribers = {}
        self._running = True
    
    async def publish(self, priority: Priority, event_type: str, data: dict, correlation_id=None):
        entry = {
            "priority": priority.value,
            "type": event_type,
            "data": data,
            "timestamp": asyncio.get_event_loop().time(),
            "correlation_id": correlation_id
        }
        queue = self._queues[priority]
        if queue.qsize() >= self.max_queue_size:
            if priority >= Priority.P2_MEDIUM:
                await queue.get()
            else:
                await asyncio.sleep(0.1)
        await queue.put((priority.value, entry))
        await self.redis.publish(f"event:{priority.name}", json.dumps(entry))
    
    async def subscribe(self, event_type, handler):
        if event_type not in self._subscribers:
            self._subscribers[event_type] = []
        self._subscribers[event_type].append(handler)
    
    async def process_events(self):
        while self._running:
            for priority in [Priority.P0_CRITICAL, Priority.P1_HIGH, Priority.P2_MEDIUM, Priority.P3_LOW]:
                queue = self._queues[priority]
                if not queue.empty():
                    _, event = await queue.get()
                    await self._dispatch(event)
                    break
            await asyncio.sleep(0.01)
    
    async def _dispatch(self, event):
        event_type = event['type']
        if event_type in self._subscribers:
            for handler in self._subscribers[event_type]:
                asyncio.create_task(handler(event))
        else:
            print(f"[WARN] Нет обработчика для события: {event_type}")
    
    async def shutdown(self):
        self._running = False
        await self.redis.close()