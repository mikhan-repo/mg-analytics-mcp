import json
import os
from typing import Any

import httpx
from mcp.server.fastmcp import FastMCP

MG_API_BASE_URL = os.environ.get("MG_API_BASE_URL", "https://monitor.mikhan-lab.com")
MG_API_KEY = os.environ.get("MG_API_KEY")

mcp = FastMCP("mg-analytics-mcp")


def _check_api_key() -> str | None:
    if not MG_API_KEY:
        return "MG_API_KEY не задан. Укажи переменную окружения MG_API_KEY (Bearer-ключ) и перезапусти сервер."
    return None


def _format(data: Any) -> str:
    return json.dumps(data, ensure_ascii=False, indent=2)


def _request(method: str, path: str, params: dict[str, Any] | None = None) -> str:
    key_error = _check_api_key()
    if key_error:
        return key_error

    url = f"{MG_API_BASE_URL}{path}"
    headers = {"Authorization": f"Bearer {MG_API_KEY}"}
    clean_params = {k: v for k, v in (params or {}).items() if v is not None}

    try:
        response = httpx.request(method, url, headers=headers, params=clean_params, timeout=30.0)
    except httpx.TimeoutException:
        return "Превышено время ожидания ответа от сервера. Попробуй повторить запрос позже."
    except httpx.RequestError as exc:
        return f"Сетевая ошибка при обращении к API: {exc}"

    if response.status_code == 401:
        return "Неверный API-ключ. Проверь MG_API_KEY."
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
        "id профиля (для get_digests) или id группы (для get_group_messages)."
    )
)
def list_profiles() -> str:
    return _request("GET", "/api/profiles")


@mcp.tool(
    description=(
        "Готовые аналитические сводки (дайджесты) по конкретному профилю.\n"
        "Дайджест — markdown-выжимка по сообщениям групп профиля, уже сгенерированная LLM.\n"
        "Используй, когда нужна готовая аналитика, а не сырые сообщения.\n"
        "profile_id — из list_profiles. start_date/end_date — период генерации (ISO 8601, опц.)."
    )
)
def get_digests(
    profile_id: int,
    start_date: str | None = None,
    end_date: str | None = None,
    limit: int = 50,
) -> str:
    return _request(
        "GET",
        f"/api/profiles/{profile_id}/digests",
        {"startDate": start_date, "endDate": end_date, "limit": limit},
    )


@mcp.tool(
    description=(
        "Сырые сообщения конкретной группы за период, СТРАНИЦАМИ. Возвращает "
        "{items, hasMore, nextCursor}.\n"
        "Если hasMore=true, вызови ещё раз с cursor=nextCursor, чтобы получить "
        "следующую страницу.\n"
        "limit — размер страницы (дефолт 100, максимум 200). group_id — из list_profiles."
    )
)
def get_group_messages(
    group_id: int,
    from_: str | None = None,
    to: str | None = None,
    limit: int = 100,
    cursor: int | None = None,
) -> str:
    return _request(
        "GET",
        f"/api/groups/{group_id}/messages",
        {"from": from_, "to": to, "limit": limit, "cursor": cursor},
    )


def main() -> None:
    mcp.run(transport="stdio")


if __name__ == "__main__":
    main()
