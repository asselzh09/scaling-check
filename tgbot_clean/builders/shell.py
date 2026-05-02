import json
from typing import Any, Dict, List, Optional

from inbox_copy import get_inbox_copy
from inbox_utils import safe_qs_value


def _value(source: Any, key: str, default: Any = None) -> Any:
    if isinstance(source, dict):
        return source.get(key, default)
    return getattr(source, key, default)


def build_nav_items(
    p: Optional[str],
    lang: str,
    active_nav: str,
    client_config: Dict[str, Any],
) -> List[Dict[str, Any]]:
    query_suffix = str(client_config.get("query_suffix", "") or "")
    items = []
    for item in client_config.get("nav_items", []):
        separator = "&" if "?" in item["href"] else "?"
        href = f'{item["href"]}{separator}p={safe_qs_value(p)}&lang={lang}{query_suffix}'
        is_active = item["key"] == active_nav
        items.append(
            {
                "key": item["key"],
                "href": href,
                "icon": item["icon"],
                "label": item["label"],
                "count": item.get("count"),
                "is_active": is_active,
                "class_name": "cc-nav-link is-active" if is_active else "cc-nav-link",
            }
        )
    return items


def build_page_payload(shell: Dict[str, Any]) -> str:
    copy = shell["copy"]
    payload = {
        **(shell.get("page_data") or {}),
        "ui": {
            "send_file": copy["js_send_file"],
            "uploading": copy["js_uploading"],
            "file_ready": copy["js_file_ready"],
            "upload_failed": copy["js_upload_failed"],
            "bad_upload_response": copy["js_bad_upload_response"],
            "network_upload_error": copy["js_network_upload_error"],
            "sending": copy["js_sending"],
            "send_failed": copy["js_send_failed"],
            "send_to_whatsapp": copy["btn_send_to_whatsapp"],
        },
    }
    return json.dumps(payload, ensure_ascii=False).replace("<", "\\u003c")


def build_shell(request: Any, client_config: Dict[str, Any]) -> Dict[str, Any]:
    lang = str(_value(request, "lang", "ru"))
    p = _value(request, "p")
    nav = str(_value(request, "nav", "inbox"))
    copy = client_config.get("copy") or _value(request, "copy") or get_inbox_copy(lang)
    shell = {
        "title": _value(request, "page_title", _value(request, "title", "")),
        "lang": lang,
        "p": p,
        "nav": nav,
        "heading_title": _value(request, "heading_title", _value(request, "title", "")),
        "heading_subtitle": _value(request, "heading_subtitle", _value(request, "subtitle", "")),
        "include_charts": bool(_value(request, "include_charts", False)),
        "asset_version": str(client_config.get("asset_version", _value(request, "asset_version", "1"))),
        "page_data": _value(request, "page_data", None) or {"lang": lang, "p": p or ""},
        "lang_path": _value(request, "lang_path", "/inbox"),
        "query_suffix": _value(request, "query_suffix", client_config.get("query_suffix", "")),
        "copy": copy,
    }
    shell["nav_items"] = build_nav_items(
        p=shell["p"],
        lang=shell["lang"],
        active_nav=shell["nav"],
        client_config={
            **client_config,
            "query_suffix": shell["query_suffix"],
        },
    )
    shell["page_payload_json"] = build_page_payload(shell)
    return shell
