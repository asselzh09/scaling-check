from typing import Any, Dict, Optional

from builders.shell import build_shell
from inbox_copy import get_inbox_copy


def build_error_shell(
    *,
    p: Optional[str],
    lang: str,
    title: str,
    subtitle: str,
    page_title: Optional[str] = None,
    chat_key: Optional[str] = None,
    active_nav: str = "inbox",
    asset_version: str = "1",
) -> Dict[str, Any]:
    copy = get_inbox_copy(lang)
    page_data: Dict[str, Any] = {"lang": lang, "p": p or ""}
    if chat_key:
        page_data["chat_key"] = chat_key
    return build_shell(
        {
            "page_title": page_title or title,
            "lang": lang,
            "p": p,
            "nav": active_nav,
            "heading_title": title,
            "heading_subtitle": subtitle,
            "include_charts": False,
            "asset_version": asset_version,
            "page_data": page_data,
            "lang_path": "/inbox",
            "query_suffix": "",
            "copy": copy,
        },
        {
            "copy": copy,
            "asset_version": asset_version,
            "nav_items": [
                {"key": "inbox", "href": "/inbox", "label": copy["nav_inbox"], "icon": "◻"},
                {"key": "analytics", "href": "/inbox/analytics", "label": copy["nav_analytics"], "icon": "◫"},
                {"key": "clients", "href": "/inbox/clients", "label": copy["nav_clients"], "icon": "◎"},
                {"key": "forecast", "href": "/inbox/forecast", "label": copy["nav_forecast"], "icon": "◬"},
            ],
        },
    )
