# Orbitra

Учебный информационный портал о космических запусках на Flask, SQLite и Launch Library 2.

## Локальный запуск

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python update_data.py
python app.py
```

Откройте `http://127.0.0.1:5000`.

## Обновление данных

```powershell
python update_data.py
```

Скрипт получает ближайшие запуски из официального API The Space Devs и сохраняет их в `spacewatch.db`.

## Размещение на Render

1. Загрузите проект в репозиторий GitHub.
2. В Render выберите **New → Blueprint**.
3. Подключите репозиторий и примените найденный `render.yaml`.
4. После сборки Render покажет публичную ссылку.

На бесплатном Render файловая система временная: база заново наполняется при каждом запуске сервиса. Для учебной проверки это подходит. Постоянное хранение SQLite требует платного Persistent Disk.
