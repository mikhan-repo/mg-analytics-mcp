# mg-analytics-mcp

MCP-сервер (Model Context Protocol), оборачивающий публичный HTTP API аналитики
MonitoringGroups. Экспонирует 3 инструмента для ИИ-агентов: `list_profiles`,
`get_digests`, `get_group_messages`. Транспорт — stdio.

## Установка

```bash
cd mg-analytics-mcp
uv sync
```

или через pip:

```bash
pip install mcp httpx
```

## Конфигурация

Переменные окружения:

- `MG_API_BASE_URL` — базовый URL API (по умолчанию `https://monitor.mikhan-lab.com`).
- `MG_API_KEY` — Bearer-ключ для авторизации (обязателен; без него инструменты
  вернут понятную ошибку).

## Запуск вручную

```bash
MG_API_KEY=your-key uv run main.py
```

## Подключение к Claude Desktop

В `claude_desktop_config.json` добавь:

```json
{
  "mcpServers": {
    "mg-analytics-mcp": {
      "command": "uv",
      "args": ["--directory", "/absolute/path/to/mg-analytics-mcp", "run", "main.py"],
      "env": {
        "MG_API_KEY": "your-key"
      }
    }
  }
}
```

## Подключение к Claude Code

```bash
claude mcp add mg-analytics-mcp -- uv --directory /absolute/path/to/mg-analytics-mcp run main.py
```

Не забудь передать `MG_API_KEY` в окружении процесса (например, через `-e` или
переменные окружения оболочки, если `claude mcp add` в твоей версии их поддерживает,
либо задав `env` в конфиге MCP-сервера).

## Инструменты

### `list_profiles()`

Список аналитических профилей мониторинга. Профиль = тематика анализа
(например, «Инвестиции РБ») + набор групп-источников (VK/TG). Вызывается первым,
чтобы узнать id профиля (для `get_digests`) или id группы (для
`get_group_messages`).

### `get_digests(profile_id, start_date=None, end_date=None, limit=50)`

Готовые аналитические сводки (дайджесты) по профилю — markdown-выжимки,
сгенерированные LLM.

### `get_group_messages(group_id, from_=None, to=None, limit=100, cursor=None)`

Сырые сообщения группы за период из постоянного архива. Ответ пагинированный:
`{items, hasMore, nextCursor}`. Если `hasMore=true`, вызови снова с
`cursor=nextCursor`, чтобы получить следующую страницу. `limit` — размер
страницы (дефолт 100, максимум 200).

## Обработка ошибок

- `401` → «Неверный API-ключ. Проверь MG_API_KEY.»
- `429` → «Превышен лимит (60/мин на IP). Подожди и повтори.»
- `404` → «Не найдено (профиль/группа не существует).»
- Сетевые ошибки/таймаут → понятное сообщение с причиной.
