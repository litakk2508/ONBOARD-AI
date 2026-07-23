from openwakeword.model import Model

# Эта команда скачает модель "hey_jarvis" (~30 МБ) при первом запуске[reference:3]
model = Model(wakeword="jarvis")
print("Модель успешно загружена!")