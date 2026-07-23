import json
import asyncio
import re
import aiofiles
import os
from datetime import datetime
from pathlib import Path

class AsyncAuditLogger:
    """Асинхронный логгер с буферизацией, PII-фильтром и ротацией."""
    
    def __init__(self, log_dir="logs", buffer_size=20, flush_interval=0.5):
        self.log_dir = Path(log_dir)
        self.log_dir.mkdir(exist_ok=True)
        self.buffer_size = buffer_size
        self.flush_interval = flush_interval
        self.buffer = []
        self._queue = asyncio.Queue()
        self._running = True
        self._lock = asyncio.Lock()
        self._pii_patterns = [
            (r'\b\d{10,15}\b', '[PHONE_REDACTED]'),  # Телефоны
            (r'\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b', '[EMAIL_REDACTED]'),
            (r'\b\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3}\b', '[IP_REDACTED]'),
            (r'\b[A-Z]{2}\d{6}\b', '[PASSPORT_REDACTED]'),
        ]
        asyncio.create_task(self._worker())
    
    def _redact_pii(self, text):
        """Маскирует личные данные."""
        if not isinstance(text, str):
            return text
        for pattern, replacement in self._pii_patterns:
            text = re.sub(pattern, replacement, text)
        return text
    
    async def log(self, level, module, event_type, message, payload=None, correlation_id=None, actor="system", status="info"):
        """Публичный метод для отправки события в лог."""
        entry = {
            "timestamp": datetime.utcnow().isoformat() + "Z",
            "level": level.upper(),
            "module": module,
            "event_type": event_type,
            "correlation_id": correlation_id,
            "actor": actor,
            "message": self._redact_pii(message),
            "payload": self._redact_pii(payload) if payload else None,
            "status": status
        }
        await self._queue.put(entry)
    
    async def _worker(self):
        """Фоновый процесс: накапливает и записывает логи."""
        while self._running:
            try:
                entry = await asyncio.wait_for(self._queue.get(), timeout=self.flush_interval)
                self.buffer.append(entry)
                if len(self.buffer) >= self.buffer_size:
                    await self._flush()
            except asyncio.TimeoutError:
                if self.buffer:
                    await self._flush()
    
    async def _flush(self):
        """Записывает буфер в файл (с ротацией)."""
        async with self._lock:
            if not self.buffer:
                return
            filename = self.log_dir / "audit.jsonl"
            # Если файл > 50 МБ, ротируем
            if filename.exists() and filename.stat().st_size > 50 * 1024 * 1024:
                timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
                archive = self.log_dir / f"audit_{timestamp}.jsonl"
                filename.rename(archive)
            async with aiofiles.open(filename, "a", encoding="utf-8") as f:
                for entry in self.buffer:
                    await f.write(json.dumps(entry, ensure_ascii=False) + "\n")
            self.buffer.clear()
    
    async def shutdown(self):
        """Завершает работу (сбрасывает буфер)."""
        self._running = False
        await self._flush()