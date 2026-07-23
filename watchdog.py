 
import os
import sys
import time
import subprocess
import redis
import json
from pathlib import Path

class Watchdog:
    def __init__(self):
        self.redis_client = redis.Redis(host='localhost', port=6379, decode_responses=True)
        self.process = None
        self.running = True
        self.restart_count = 0
        self.max_restarts_per_hour = 3
        self.restart_window_start = time.time()
    
    def start_core(self):
        """Запускает main.py как дочерний процесс."""
        print("[WATCHDOG] Запуск main.py...")
        self.process = subprocess.Popen(
            [sys.executable, "main.py"],
            cwd=Path(__file__).parent,
            creationflags=subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0
        )
    
    def check_health(self):
        """Проверяет heartbeat в Redis."""
        try:
            heartbeat = self.redis_client.get('watchdog:heartbeat')
            if heartbeat:
                data = json.loads(heartbeat)
                if data.get('status') == 'alive':
                    return True
        except Exception:
            pass
        return False
    
    def run(self):
        """Главный цикл Watchdog."""
        self.start_core()
        while self.running:
            time.sleep(3)
            if not self.check_health():
                print("[WATCHDOG] Heartbeat не обнаружен! Перезапуск...")
                self.restart_core()
            # Сброс счётчика перезапусков каждый час
            if time.time() - self.restart_window_start > 3600:
                self.restart_count = 0
                self.restart_window_start = time.time()
    
    def restart_core(self):
        """Перезапуск ядра."""
        if self.process:
            self.process.terminate()
            time.sleep(2)
            if self.process.poll() is None:
                self.process.kill()
        self.restart_count += 1
        if self.restart_count > self.max_restarts_per_hour:
            print("[WATCHDOG] Слишком много перезапусков! Ожидание 5 минут...")
            time.sleep(300)
            self.restart_count = 0
        self.start_core()
    
    def stop(self):
        self.running = False
        if self.process:
            self.process.terminate()

if __name__ == "__main__":
    wd = Watchdog()
    try:
        wd.run()
    except KeyboardInterrupt:
        wd.stop()
        print("[WATCHDOG] Остановлен.")