import json
import os
from typing import Any

import httpx
from mcp.server.fastmcp import Context, FastMCP

MG_API_BASE_URL = os.environ.get("MG_API_BASE_URL", "https://monitor.mikhan-lab.com")
MG_API_KEY = os.environ.get("MG_API_KEY")

mcp = FastMCP(
    "mg-analytics-mcp",
    host=os.environ.get("MCP_HOST", "127.0.0.1"),
    port=int(os.environ.get("MCP_PORT", "8000")),
)


def _resolve_api_key(ctx: Context) -> str | None:
    request = ctx.request_context.request
    headers = request.headers if request is not None else None

    if headers is not None:
        api_key = headers.get("X-MG-Api-Key")
        if api_key:
            return api_key

        auth_header = headers.get("Authorization")
        if auth_header and auth_header.startswith("Bearer "):
            return auth_header.removeprefix("Bearer ")

    return MG_API_KEY


def _format(data: Any) -> str:
    return json.dumps(data, ensure_ascii=False, indent=2)


def _request(method: str, path: str, api_key: str | None, params: dict[str, Any] | None = None) -> str:
    if not api_key:
        return "API-ключ не передан (X-MG-Api-Key)."

    url = f"{MG_API_BASE_URL}{path}"
    headers = {"Authorization": f"Bearer {api_key}"}
    clean_params = {k: v for k, v in (params or {}).items() if v is not None}

    try:
        response = httpx.request(method, url, headers=headers, params=clean_params, timeout=30.0)
    except httpx.TimeoutException:
        return "Превышено время ожидания ответа от сервера. Попробуй повторить запрос позже."
    except httpx.RequestError as exc:
        return f"Сетевая ошибка при обращении к API: {exc}"

    if response.status_code == 401:
        return "Неверный API-ключ. Проверь X-MG-Api-Key / Authorization."
    if response.status_code == 429:
        return "Превышен лимит (60/мин на IP). Подожди и повтори."
    if response.status_code == 404:
        return "Не найдено (профиль/группа не существует)."
    if response.is_error:
        return f"Ошибка API (HTTP {response.status_code}): {response.text}"

    try:
        return _format(response.json())
    except json.JSONDecodeError:
        return response.text


@mcp.tool(
    description=(
        "Список аналитических профилей мониторинга.\n"
        "Профиль = тематика анализа (например, «Инвестиции РБ») + набор групп-источников (VK/TG).\n"
        "Вызови ПЕРВЫМ, чтобы узнать, какие аналитические выжимки доступны, и получить\n"
        "id профиля (для get_digests) или id группы (для get_group_messages).\n"
        "В ответе у каждого профиля есть массив groups — его источники (VK/TG), "
        "каждый с полями id и name; id группы оттуда и нужен для get_group_messages.\n"
        "Лимит API: 60 запросов/мин на IP — не дёргай инструменты часто, "
        "лучше брать страницу побольше, чем слать много мелких запросов."
    )
)
def list_profiles(ctx: Context) -> str:
    return _request("GET", "/api/profiles", _resolve_api_key(ctx))


@mcp.tool(
    description=(
        "Готовые аналитические сводки (дайджесты) по конкретному профилю.\n"
        "Дайджест — markdown-выжимка по сообщениям групп профиля, уже сгенерированная LLM.\n"
        "Используй, когда нужна готовая аналитика, а не сырые сообщения.\n"
        "profile_id — из list_profiles. start_date/end_date — период генерации (ISO 8601, опц.).\n"
        "Лимит API: 60 запросов/мин на IP — не дёргай инструмент часто."
    )
)
def get_digests(
    ctx: Context,
    profile_id: int,
    start_date: str | None = None,
    end_date: str | None = None,
    limit: int = 50,
) -> str:
    return _request(
        "GET",
        f"/api/profiles/{profile_id}/digests",
        _resolve_api_key(ctx),
        {"startDate": start_date, "endDate": end_date, "limit": limit},
    )


@mcp.tool(
    description=(
        "Сырые сообщения конкретной группы за период, СТРАНИЦАМИ. Возвращает "
        "{items, hasMore, nextCursor, totalCount}.\n"
        "totalCount — общее число сообщений за запрошенный период (не только в "
        "этой странице), по нему можно понять, сколько всего страниц листать.\n"
        "Если hasMore=true, вызови ещё раз с cursor=nextCursor, чтобы получить "
        "следующую страницу.\n"
        "limit — размер страницы (дефолт 100, максимум 200). group_id — из list_profiles.\n"
        "Вывод ограничен: максимум 200 сообщений за один вызов, дальше листай через cursor.\n"
        "Лимит API: 60 запросов/мин на IP — бери страницу побольше, а не много мелких запросов."
    )
)
def get_group_messages(
    ctx: Context,
    group_id: int,
    from_: str | None = None,
    to: str | None = None,
    limit: int = 100,
    cursor: int | None = None,
) -> str:
    return _request(
        "GET",
        f"/api/groups/{group_id}/messages",
        _resolve_api_key(ctx),
        {"from": from_, "to": to, "limit": limit, "cursor": cursor},
    )


def main() -> None:
    transport = os.environ.get("MCP_TRANSPORT", "stdio")
    mcp.run(transport=transport)


if __name__ == "__main__":
    main()
