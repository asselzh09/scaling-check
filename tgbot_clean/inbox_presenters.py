import re
from datetime import datetime, timezone
from typing import Any, Callable, Dict, List, Optional
from urllib.parse import urlencode

from builders.shell import build_shell
from builders.chat import build_badge_class, build_chat_card
from texts import INBOX_TXT

from inbox_copy import get_inbox_copy
from inbox_services import (
    build_dashboard_payload,
    build_forecast_payload,
    chat_primary_label,
    chat_secondary_label,
    chat_context,
    compute_chat_radar_flags,
    counter_map,
    filter_chats,
    is_raw_instagram_identifier,
    is_unread,
    normalize_chat_rows,
    quick_reply_items,
    risk_code,
)
from inbox_utils import (
    escape_html,
    format_dt_short,
    format_money_value,
    get_inbox_lang,
    normalize_mode,
    normalize_source,
    normalize_status,
    parse_iso_dt,
    render_status_label,
    safe_qs_value,
)


PRIMARY_SOURCES = ("whatsapp", "telegram", "instagram")


def _shell_model(
    *,
    lang: str,
    p: Optional[str],
    nav: str,
    title: str,
    subtitle: str,
    page_title: str,
    include_charts: bool = False,
    page_data: Optional[Dict[str, Any]] = None,
    lang_path: str = "/inbox",
    query_suffix: str = "",
    asset_version: str = "1",
) -> Dict[str, Any]:
    copy = get_inbox_copy(lang)
    return build_shell(
        {
            "page_title": page_title,
            "lang": lang,
            "p": p,
            "nav": nav,
            "heading_title": title,
            "heading_subtitle": subtitle,
            "include_charts": include_charts,
            "asset_version": asset_version,
            "page_data": page_data or {"lang": lang, "p": p or ""},
            "lang_path": lang_path,
            "query_suffix": query_suffix,
            "copy": copy,
        },
        {
            "copy": copy,
            "asset_version": asset_version,
            "query_suffix": query_suffix,
            "nav_items": [
                {"key": "inbox", "href": "/inbox", "label": "Inbox", "icon": "I"},
                {"key": "clients", "href": "/inbox/clients", "label": "Leads", "icon": "L"},
                {"key": "alerts", "href": "/inbox?risk=hot", "label": "Alerts", "icon": "A"},
                {"key": "analytics", "href": "/inbox/analytics", "label": "Analytics", "icon": "N"},
                {"key": "settings", "href": "/inbox/forecast", "label": "Settings", "icon": "S"},
            ],
        },
    )


def _risk_badges(risk: str, copy: Dict[str, str]) -> List[Dict[str, str]]:
    if risk == "hot":
        return [{"label": copy["badge_hot"], "class_name": build_badge_class("warning")}]
    if risk == "stuck":
        return [{"label": copy["badge_overdue"], "class_name": build_badge_class("warning")}]
    if risk == "lost":
        return [{"label": copy["badge_no_response"], "class_name": build_badge_class("danger")}]
    return []


def _status_options(lang: str, selected: str, allowed_statuses: List[str]) -> List[Dict[str, str]]:
    txt = INBOX_TXT[get_inbox_lang(lang)]
    mapping = {
        "new_lead": txt["new_lead"],
        "qualified": txt["qualified"],
        "proposal_sent": txt["proposal_sent"],
        "booked": txt["booked"],
        "paid": txt["paid"],
        "closed_lost": txt["closed_lost"],
        "no_response": txt["no_response"],
    }
    items = [{"value": "", "label": txt["all"], "selected": selected == ""}]
    for status in sorted(allowed_statuses):
        items.append(
            {
                "value": status,
                "label": mapping.get(status, status),
                "selected": selected == status,
            }
        )
    return items


def _mode_label(mode: str, copy: Dict[str, str]) -> str:
    return copy["mode_human"] if normalize_mode(mode) == "human" else copy["mode_bot"]


def _temperature_label(value: str, risk: str, copy: Dict[str, str]) -> str:
    if (value or "").strip():
        return value.strip()
    mapping = {
        "hot": copy["temperature_hot"],
        "stuck": copy["temperature_follow_up"],
        "lost": copy["temperature_at_risk"],
        "normal": copy["temperature_normal"],
    }
    return mapping.get(risk, copy["temperature_normal"])


def _instagram_primary_label(chat: Dict[str, Any]) -> str:
    return chat_primary_label(chat)


def _conversation_subtitle(chat: Dict[str, Any], context: Dict[str, str], chat_key: str, copy: Dict[str, str]) -> str:
    source = normalize_source(chat.get("source"), chat.get("phone"))
    if source != "instagram":
        return f'{context["customer_name"]} · {chat_key}'
    return chat_secondary_label(chat) or _source_label("instagram", copy)


def _display_context(chat: Dict[str, Any], lang: str, copy: Dict[str, str]) -> Dict[str, str]:
    context = chat_context(chat, lang)
    risk = risk_code(chat)
    source = normalize_source(chat.get("source"), chat.get("phone"))
    fallback_contact = _instagram_primary_label(chat) if source == "instagram" else str(chat.get("phone") or copy["fallback_unknown_contact"])
    customer_name = context["customer_name"] or context["company_name"] or fallback_contact
    company_name = context["company_name"] or context["customer_name"] or (_instagram_primary_label(chat) if source == "instagram" else copy["fallback_company_name"])
    if source == "instagram" and is_raw_instagram_identifier(customer_name):
        customer_name = chat_secondary_label(chat) or _instagram_primary_label(chat)
    if source == "instagram" and is_raw_instagram_identifier(company_name):
        company_name = _instagram_primary_label(chat)
    bot_state_raw = context["bot_state"] or normalize_mode(chat.get("mode"))
    bot_state_label = (
        _mode_label(bot_state_raw, copy)
        if bot_state_raw in {"bot", "human"}
        else bot_state_raw
    )
    return {
        **context,
        "customer_name": customer_name,
        "company_name": company_name,
        "client_type": context["client_type"] or copy["fallback_not_specified"],
        "city": context["city"] or copy["fallback_not_specified"],
        "interest_product": context["interest_product"] or copy["fallback_not_specified"],
        "deal_value": context["deal_value"] or copy["fallback_on_request"],
        "pipeline_stage": context["pipeline_stage"] or render_status_label(chat.get("status"), lang),
        "bot_state": bot_state_raw,
        "bot_state_label": bot_state_label,
        "lead_temperature": _temperature_label(context["lead_temperature"], risk, copy),
        "assigned_manager": context["assigned_manager"] or copy["fallback_not_assigned"],
        "next_action": context["next_action"] or copy["fallback_needs_clarification"],
        "next_action_at": context["next_action_at"] or copy["fallback_not_scheduled"],
        "qualification_summary": context["qualification_summary"] or copy["fallback_qualification_summary"],
    }


def _fmt_number(value: Any, digits: int = 0) -> str:
    amount = float(value or 0.0)
    if digits <= 0:
        if abs(amount - round(amount)) < 0.01:
            return str(int(round(amount)))
        return f"{amount:.2f}".rstrip("0").rstrip(".")
    return f"{amount:.{digits}f}".rstrip("0").rstrip(".")


def _fmt_pct(value: Any) -> str:
    return f"{float(value or 0.0) * 100:.1f}%"


def _filter_query_suffix(
    *,
    q: str,
    status: str,
    source: str,
    unread: str,
    risk: str,
    date_from: str,
    date_to: str,
) -> str:
    params = {
        "q": q or "",
        "status": status or "",
        "source": source or "",
        "unread": unread or "",
        "risk": risk or "",
        "date_from": date_from or "",
        "date_to": date_to or "",
    }
    compact = {key: value for key, value in params.items() if value}
    return f'&{urlencode(compact)}' if compact else ""


def _filter_model(
    *,
    normalized: List[Dict[str, Any]],
    lang: str,
    q: str,
    status: str,
    source: str,
    unread: str,
    risk: str,
    date_from: str,
    date_to: str,
    allowed_statuses: List[str],
) -> Dict[str, Any]:
    txt = INBOX_TXT[lang]
    copy = get_inbox_copy(lang)
    extra_sources = sorted(
        {
            normalize_source(chat.get("source"), chat.get("phone"))
            for chat in normalized
            if normalize_source(chat.get("source"), chat.get("phone")) not in PRIMARY_SOURCES
        }
    )
    source_values = list(PRIMARY_SOURCES) + extra_sources
    return {
        "q": q,
        "date_from": date_from,
        "date_to": date_to,
        "unread_selected": unread,
        "status_options": _status_options(lang, status, allowed_statuses),
        "source_options": [{"value": "", "label": copy["source_all"], "selected": source == ""}]
        + [{"value": value, "label": _source_label(value, copy), "selected": normalize_source(source) == value} for value in source_values],
        "risk_options": [
            {"value": "", "label": txt["all"], "selected": risk == ""},
            {"value": "hot", "label": txt["needs_reply"], "selected": risk == "hot"},
            {"value": "stuck", "label": txt["stuck_human"], "selected": risk == "stuck"},
            {"value": "lost", "label": txt["no_response_risk"], "selected": risk == "lost"},
        ],
        "labels": {
            "search": txt["search"],
            "status": txt["filter_status"],
            "source": txt["filter_source"],
            "risk": txt["risk_filter"],
            "unread": txt["unread_only"],
            "date_from": txt["filter_date_from"],
            "date_to": txt["filter_date_to"],
            "all": txt["all"],
            "apply": txt["apply"],
            "reset": txt["reset"],
        },
    }


def _relative_time_label(value: Optional[str], copy: Dict[str, str]) -> str:
    dt = parse_iso_dt(value)
    if not dt:
        return format_dt_short(value)

    delta = datetime.now(timezone.utc) - dt.astimezone(timezone.utc)
    minutes = max(0, int(delta.total_seconds() // 60))
    if minutes <= 0:
        return copy["relative_time_now"]
    if minutes < 60:
        return f"{minutes} {copy['relative_time_min']}"
    if minutes < 24 * 60:
        return f"{minutes // 60} {copy['relative_time_hour']}"
    if minutes < 48 * 60:
        return copy["relative_time_yesterday"]
    return format_dt_short(value)


def _avatar_initials(value: str, fallback: str = "?") -> str:
    cleaned = re.sub(r"\s+", " ", str(value or "").strip())
    if not cleaned:
        return fallback
    parts = [part[0] for part in cleaned.split(" ") if part]
    if not parts:
        return fallback
    return "".join(parts[:2]).upper()


def _preview_pattern(lang: str) -> re.Pattern[str]:
    keywords = {
        "ru": ["цена", "оплата", "купить", "бюджет"],
        "kz": ["баға", "төлем", "сатып"],
        "en": ["price", "payment", "buy", "budget"],
    }
    items = keywords.get(lang, keywords["ru"])
    return re.compile(r"(" + "|".join(re.escape(word) for word in items) + r")", re.IGNORECASE)


def _highlight_preview(text: str, lang: str, limit: int = 120) -> str:
    clean = re.sub(r"\s+", " ", str(text or "").strip())
    if not clean:
        return ""
    shortened = clean[:limit].rstrip()
    if len(clean) > limit:
        shortened += "…"

    pattern = _preview_pattern(lang)
    parts: List[str] = []
    last_index = 0
    for match in pattern.finditer(shortened):
        parts.append(escape_html(shortened[last_index:match.start()]))
        parts.append(f"<strong>{escape_html(match.group(0))}</strong>")
        last_index = match.end()
    parts.append(escape_html(shortened[last_index:]))
    return "".join(parts)


def _status_badge_tone(status: str) -> str:
    normalized = status.strip().lower()
    if normalized == "paid":
        return "success"
    if normalized in {"closed_lost", "no_response"}:
        return "danger"
    if normalized in {"new_lead", "proposal_sent"}:
        return "warning"
    return "neutral"


def _status_badge(chat: Dict[str, Any], lang: str) -> Dict[str, str]:
    normalized = str(chat.get("status") or "").strip().lower()
    return {
        "label": render_status_label(chat.get("status"), lang).upper(),
        "class_name": build_badge_class(_status_badge_tone(normalized)),
    }


def _source_label(source: str, copy: Dict[str, str]) -> str:
    if not (source or "").strip():
        return copy["source_all"]
    labels = {
        "whatsapp": copy["source_whatsapp"],
        "telegram": copy["source_telegram"],
        "instagram": copy["source_instagram"],
    }
    normalized = normalize_source(source)
    return labels.get(normalized, normalized or copy["fallback_unknown_source"])


def _source_chip(source: str, copy: Dict[str, str]) -> Dict[str, str]:
    normalized = normalize_source(source)
    return {
        "label": _source_label(normalized, copy),
        "class_name": build_badge_class("neutral", f"is-source is-source-{normalized}"),
    }


def _message_cache_get(
    cache: Dict[Any, List[Dict[str, Any]]],
    chat_id: Any,
    get_chat_messages: Callable[..., List[Dict[str, Any]]],
    limit: int = 40,
) -> List[Dict[str, Any]]:
    if not chat_id:
        return []
    if chat_id not in cache:
        cache[chat_id] = [dict(row) for row in get_chat_messages(chat_id, limit=limit)]
    return cache[chat_id]


def _last_message_row(messages: List[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
    if not messages:
        return None
    latest = None
    latest_dt = None
    for message in messages:
        created_at = parse_iso_dt(message.get("created_at"))
        if created_at and (latest_dt is None or created_at > latest_dt):
            latest = message
            latest_dt = created_at
    return latest or messages[-1]


def _extract_message_preview(
    last_message: Optional[Dict[str, Any]],
    copy: Dict[str, str],
) -> str:
    if not last_message:
        return ""

    media_type = (last_message.get("media_type") or "").strip().lower()
    text = str(last_message.get("text") or "").strip()
    if media_type == "image":
        return copy["preview_image"]
    if media_type == "video":
        return copy["preview_video"]
    if media_type == "audio":
        return copy["preview_audio"]
    if media_type == "document":
        if ".pdf" in (last_message.get("media_url") or "").lower() or ".pdf" in text.lower():
            return copy["preview_pdf"]
        return copy["preview_document"]
    if text:
        return text
    return copy["preview_document"]


def _tab_counts(
    chats: List[Dict[str, Any]],
    get_inbox_read_at: Callable[[str], Optional[str]],
    get_chat_messages: Callable[..., List[Dict[str, Any]]],
) -> Dict[str, int]:
    counts = {
        "action_required": 0,
        "focus": 0,
        "all": len(chats),
        "archive": 0,
        "unread": 0,
        "hot": 0,
        "proposal_sent": 0,
        "no_response": 0,
        "assigned_to_me": 0,
        "human_mode": 0,
    }
    for chat in chats:
        flags = compute_chat_radar_flags(chat, get_inbox_read_at, get_chat_messages)
        for key in counts.keys():
            if key == "all":
                continue
            if key in flags["tab_keys"]:
                counts[key] += 1
    return counts


def _queue_tabs(
    *,
    copy: Dict[str, str],
    base_href: str,
    p: Optional[str],
    lang: str,
    filter_suffix: str,
    counts: Dict[str, int],
) -> List[Dict[str, Any]]:
    tabs = [
        ("hot", "Hot"),
        ("proposal_sent", "Proposal sent"),
        ("no_response", "No response"),
        ("assigned_to_me", "Assigned to me"),
    ]
    items = []
    for key, label in tabs:
        items.append(
            {
                "key": key,
                "label": label,
                "count": counts.get(key, 0),
                "href": f"{base_href}?p={safe_qs_value(p)}&lang={lang}{filter_suffix}&tab={key}",
            }
        )
    return items


def _source_counts(chats: List[Dict[str, Any]]) -> Dict[str, int]:
    counts = {"": len(chats)}
    for source in PRIMARY_SOURCES:
        counts[source] = 0
    for chat in chats:
        source = normalize_source(chat.get("source"), chat.get("phone"))
        if source in PRIMARY_SOURCES:
            counts[source] += 1
    return counts


def _source_tabs(
    *,
    copy: Dict[str, str],
    base_href: str,
    p: Optional[str],
    lang: str,
    selected_source: str,
    counts: Dict[str, int],
    q: str = "",
    status: str = "",
    unread: str = "",
    risk: str = "",
    date_from: str = "",
    date_to: str = "",
) -> List[Dict[str, Any]]:
    selected = normalize_source(selected_source) if selected_source else ""
    items = [
        {"key": "", "label": copy["source_all"], "source": "", "tab": ""},
        {"key": "instagram", "label": copy["source_instagram"], "source": "instagram", "tab": ""},
        {"key": "whatsapp", "label": copy["source_whatsapp"], "source": "whatsapp", "tab": ""},
        {"key": "telegram", "label": copy["source_telegram"], "source": "telegram", "tab": ""},
        {"key": "unread", "label": copy["badge_unread"].title(), "source": selected_source if selected_source else "", "tab": "unread"},
        {"key": "action_required", "label": "Needs reply", "source": selected_source if selected_source else "", "tab": "action_required"},
        {"key": "human_mode", "label": "Human mode", "source": selected_source if selected_source else "", "tab": "human_mode"},
    ]
    tabs = []
    for item in items:
        source_key = item["source"]
        tab_key = item["tab"]
        suffix = _filter_query_suffix(
            q=q,
            status=status,
            source=source_key,
            unread=unread,
            risk=risk,
            date_from=date_from,
            date_to=date_to,
        )
        tab_suffix = f"&tab={tab_key}" if tab_key else ""
        tabs.append(
            {
                "key": item["key"] or "all",
                "label": item["label"],
                "count": counts.get(tab_key or source_key, 0),
                "is_active": (selected == source_key and not tab_key),
                "active": (selected == source_key and not tab_key),
                "tab_key": tab_key,
                "href": f"{base_href}?p={safe_qs_value(p)}&lang={lang}{suffix}{tab_suffix}",
            }
        )
    return tabs


def _default_tab(counts: Dict[str, int]) -> str:
    return "action_required" if counts.get("action_required", 0) > 0 else "all"


def _queue_card_model(
    *,
    chat: Dict[str, Any],
    lang: str,
    copy: Dict[str, str],
    p: Optional[str],
    href: str,
    get_inbox_read_at: Callable[[str], Optional[str]],
    get_chat_messages: Callable[..., List[Dict[str, Any]]],
    message_cache: Dict[Any, List[Dict[str, Any]]],
    active: bool = False,
) -> Dict[str, Any]:
    context = _display_context(chat, lang, copy)
    radar_flags = compute_chat_radar_flags(chat, get_inbox_read_at, get_chat_messages)
    messages = _message_cache_get(message_cache, chat.get("id"), get_chat_messages)
    last_message = _last_message_row(messages)
    preview_text = _extract_message_preview(last_message, copy) or context["qualification_summary"]
    if radar_flags.get("next_action_due"):
        preview_text = f"{copy['badge_due']} · {preview_text}"
    deal_value = context.get("deal_value") or ""
    has_money_signal = bool(deal_value and deal_value != copy["fallback_on_request"])
    has_high_value = has_money_signal and len(deal_value) > 3
    source_value = normalize_source(chat.get("source"), chat.get("phone"))
    source_label = _source_label(source_value, copy)

    chips = [
        _source_chip(source_value, copy),
        {
            "label": copy["badge_human"] if context["bot_state"] == "human" else copy["badge_bot"],
            "class_name": build_badge_class("neutral", "is-human" if context["bot_state"] == "human" else "is-bot"),
        }
    ]
    if radar_flags["unread"]:
        chips.append({"label": copy["badge_unread"], "class_name": build_badge_class("unread")})
    reason = ""
    if radar_flags.get("next_action_due"):
        reason = copy["badge_due"]
    elif radar_flags.get("last_direction") == "inbound" and radar_flags.get("unread"):
        reason = copy["badge_unread"]
    elif str(chat.get("status") or "").strip().lower() == "new_lead":
        reason = copy["badge_new"]
    elif radar_flags.get("focus"):
        reason = copy["tab_focus"]

    meta_parts = [part for part in [context["interest_product"], context["city"]] if part]

    return build_chat_card({
        "href": href,
        "risk": radar_flags["risk"],
        "active": active,
        "title": context["company_name"],
        "subtitle": context["customer_name"],
        "source_key": source_value,
        "source_label": source_label,
        "avatar_initials": _avatar_initials(context["company_name"] or context["customer_name"] or str(chat.get("phone") or "")),
        "relative_time": _relative_time_label(chat.get("last_user_at") or chat.get("updated_at"), copy),
        "preview_html": _highlight_preview(preview_text, lang),
        "status_badge": _status_badge(chat, lang),
        "chips": chips,
        "unread": radar_flags["unread"],
        "reason_label": reason,
        "deal_value": deal_value,
        "has_money_signal": has_money_signal,
        "has_high_value": has_high_value,
        "due_label": copy["badge_due"],
        "urgency_score": (
            int(radar_flags["action_required"]) * 3
            + int(radar_flags["next_action_due"]) * 2
            + int(radar_flags["unread"]) * 1
        ),
        "is_top_priority": radar_flags["action_required"] and radar_flags["next_action_due"],
        "meta_line": " · ".join(meta_parts),
        "tab_keys": ",".join(radar_flags["tab_keys"]),
        "temperature_class": f"cc-chat-card--{radar_flags['risk']}",
        "is_urgent": radar_flags["is_urgent"],
        "next_action_due": radar_flags["next_action_due"],
    })


def _media_filename(value: str) -> str:
    raw = str(value or "").strip().rstrip("/")
    if not raw:
        return ""
    return raw.rsplit("/", 1)[-1]


def _message_kind_and_label(message: Dict[str, Any], copy: Dict[str, str]) -> Dict[str, str]:
    media_type = (message.get("media_type") or "").strip().lower()
    media_url = (message.get("media_url") or "").strip()
    text = str(message.get("text") or "").strip()
    text_lower = text.lower()
    url_lower = media_url.lower()

    if media_type == "image" or text_lower.startswith("[image]"):
        return {"kind": "image", "label": copy["preview_image"]}
    if media_type == "video" or text_lower.startswith("[video]"):
        return {"kind": "video", "label": copy["preview_video"]}
    if media_type == "audio" or text_lower.startswith("[audio]"):
        return {"kind": "audio", "label": copy["preview_audio"]}
    if media_type == "document" or text_lower.startswith("[document]"):
        if ".pdf" in url_lower or ".pdf" in text_lower:
            return {"kind": "pdf", "label": copy["preview_pdf"]}
        return {"kind": "document", "label": copy["preview_document"]}
    if ".pdf" in url_lower or ".pdf" in text_lower:
        return {"kind": "pdf", "label": copy["preview_pdf"]}
    return {"kind": "text", "label": ""}


def _forecast_weekday_label(key: str, copy: Dict[str, str]) -> str:
    return copy.get(f"weekday_{key}", key.title())


def _forecast_confidence_label(value: str, copy: Dict[str, str]) -> str:
    return copy.get(f"forecast_confidence_{value}", value)


def _forecast_mode_label(value: str, copy: Dict[str, str]) -> str:
    return copy.get(f"forecast_mode_{value}", value)


def _forecast_headline_label(value: str, copy: Dict[str, str]) -> str:
    return copy.get(f"forecast_headline_{value}", value)


def _forecast_point_label(value: str, copy: Dict[str, str]) -> str:
    return copy.get(f"forecast_point_{value}", value)


def _forecast_warning_label(value: str, copy: Dict[str, str]) -> str:
    return copy.get(f"forecast_warning_{value}", value)


def present_inbox_dashboard(
    *,
    chats: List[Dict[str, Any]],
    p: Optional[str],
    lang: str,
    q: str,
    status: str,
    source: str,
    unread: str,
    risk: str,
    date_from: str,
    date_to: str,
    get_inbox_read_at: Callable[[str], Optional[str]],
    get_chat_messages: Callable[..., List[Dict[str, Any]]],
    allowed_statuses: List[str],
    asset_version: str = "1",
) -> Dict[str, Any]:
    lang = get_inbox_lang(lang)
    copy = get_inbox_copy(lang)
    txt = INBOX_TXT[lang]

    normalized = normalize_chat_rows([dict(row) for row in chats])
    source_scope = filter_chats(
        normalized,
        q=q,
        status=status,
        source="",
        unread=unread,
        risk=risk,
        date_from=date_from,
        date_to=date_to,
        get_inbox_read_at=get_inbox_read_at,
    )
    filtered = filter_chats(
        normalized,
        q=q,
        status=status,
        source=source,
        unread=unread,
        risk=risk,
        date_from=date_from,
        date_to=date_to,
        get_inbox_read_at=get_inbox_read_at,
    )
    source_tab_counts = _source_counts(source_scope)
    source_tab_counts["unread"] = sum(1 for item in source_scope if is_unread(item, get_inbox_read_at))
    source_tab_counts["action_required"] = sum(
        1 for item in source_scope
        if compute_chat_radar_flags(item, get_inbox_read_at, get_chat_messages)["action_required"]
    )
    source_tab_counts["human_mode"] = sum(1 for item in source_scope if (item.get("mode_raw") or item.get("mode") or "").strip().lower() == "human")
    source_tabs_model = _source_tabs(
        copy=copy,
        base_href="/inbox",
        p=p,
        lang=lang,
        selected_source=source,
        counts=source_tab_counts,
        q=q,
        status=status,
        unread=unread,
        risk=risk,
        date_from=date_from,
        date_to=date_to,
    )
    counts = counter_map(filtered)
    dashboard = build_dashboard_payload(
        filtered,
        lang,
        get_inbox_read_at=get_inbox_read_at,
        get_chat_messages=get_chat_messages,
    )
    filter_suffix = _filter_query_suffix(
        q=q,
        status=status,
        source=source,
        unread=unread,
        risk=risk,
        date_from=date_from,
        date_to=date_to,
    )

    message_cache: Dict[Any, List[Dict[str, Any]]] = {}
    queue_cards = [
        _queue_card_model(
            chat=chat,
            lang=lang,
            copy=copy,
            p=p,
            href=f"/inbox/{escape_html(str(chat.get('phone') or ''))}?p={safe_qs_value(p)}&lang={lang}{filter_suffix}",
            get_inbox_read_at=get_inbox_read_at,
            get_chat_messages=get_chat_messages,
            message_cache=message_cache,
        )
        for chat in filtered
    ]
    queue_cards = sorted(queue_cards, key=lambda x: x.get("urgency_score", 0), reverse=True)

    tab_counts = _tab_counts(filtered, get_inbox_read_at, get_chat_messages)
    lead_preview = filtered[0] if filtered else None
    lead_preview_context = _display_context(lead_preview, lang, copy) if lead_preview else None
    right_panel = {
        "insight": {
            "label": copy["label_qualification_insight"],
            "value": (lead_preview_context or {}).get("qualification_summary", copy["fallback_qualification_summary"]),
        },
        "action_rows": [
            {"label": copy["field_next_action"], "value": (lead_preview_context or {}).get("next_action", copy["fallback_needs_clarification"])},
            {"label": copy["field_next_action_at"], "value": (lead_preview_context or {}).get("next_action_at", copy["fallback_not_scheduled"])},
            {"label": copy["field_lead_temperature"], "value": (lead_preview_context or {}).get("lead_temperature", copy["temperature_normal"])},
            {"label": copy["field_assigned_manager"], "value": (lead_preview_context or {}).get("assigned_manager", copy["fallback_not_assigned"])},
        ],
        "details_title": copy["section_additional_details"],
        "detail_rows": [
            {"label": copy["field_city"], "value": (lead_preview_context or {}).get("city", copy["fallback_not_specified"])},
            {"label": copy["field_client_type"], "value": (lead_preview_context or {}).get("client_type", copy["fallback_not_specified"])},
            {"label": copy["field_source"], "value": (lead_preview or {}).get("source", copy["fallback_unknown_source"]) if lead_preview else copy["fallback_unknown_source"]},
            {"label": copy["field_product"], "value": (lead_preview_context or {}).get("interest_product", copy["fallback_not_specified"])},
            {"label": copy["field_deal_amount"], "value": (lead_preview_context or {}).get("deal_value", copy["fallback_on_request"])},
        ],
        "cards": [
            {
                "title": copy["panel_pipeline_snapshot"],
                "rows": [
                    {"label": copy["panel_snapshot_pipeline"], "value": format_money_value(dashboard["pipeline_total"], lang)},
                    {"label": copy["panel_snapshot_qualified"], "value": str(counts["qualified"])},
                    {"label": copy["panel_snapshot_proposal_sent"], "value": str(counts["proposal_sent"])},
                    {"label": copy["panel_snapshot_paid"], "value": str(counts["paid"])},
                ],
            },
            {
                "title": copy["panel_top_products"],
                "rows": [{"label": name, "value": str(value)} for name, value in dashboard["top_products"]],
            },
            {
                "title": copy["panel_top_cities"],
                "rows": [{"label": name, "value": str(value)} for name, value in dashboard["top_cities"]],
            },
        ],
    }

    return {
        "shell": _shell_model(
            lang=lang,
            p=p,
            nav="inbox",
            title=copy["page_inbox_title"],
            subtitle=copy["page_inbox_subtitle"],
            page_title=txt["title"],
            lang_path="/inbox",
            query_suffix=filter_suffix,
            asset_version=asset_version,
            page_data={"lang": lang, "p": p or "", "source_tabs": source_tabs_model},
        ),
        "copy": copy,
        "filters": _filter_model(
            normalized=normalized,
            lang=lang,
            q=q,
            status=status,
            source=source,
            unread=unread,
            risk=risk,
            date_from=date_from,
            date_to=date_to,
            allowed_statuses=allowed_statuses,
        ),
        "kpis": [
            {
                "label": copy["kpi_pipeline"],
                "value": format_money_value(dashboard["pipeline_total"], lang),
                "foot": f'{dashboard["total_chats"]} {copy["kpi_pipeline_foot"]}',
            },
            {"label": copy["kpi_active"], "value": str(dashboard["active_deals"]), "foot": copy["kpi_active_foot"]},
            {
                "label": copy["kpi_avg_response"],
                "value": str(dashboard["avg_response"] if dashboard["avg_response"] is not None else "—"),
                "foot": copy["kpi_minutes"],
            },
            {"label": copy["kpi_hot"], "value": str(dashboard["hot_count"]), "foot": copy["kpi_hot_foot"]},
            {
                "label": copy["kpi_stuck"],
                "value": str(dashboard["stuck_count"] + dashboard["overdue_count"]),
                "foot": copy["kpi_stuck_foot"],
            },
        ],
        "queue_panel": {
            "title": copy["queue_title"],
            "subtitle": copy["queue_subtitle"],
            "cards": queue_cards,
            "source_tabs": source_tabs_model,
            "tabs": _queue_tabs(
                copy=copy,
                base_href="/inbox",
                p=p,
                lang=lang,
                filter_suffix=filter_suffix,
                counts=tab_counts,
            ),
            "default_tab": _default_tab(tab_counts),
            "empty": {"title": txt["zero_chats"], "text": copy["empty_filtered_text"]},
        },
        "center_empty": {"title": copy["empty_inbox_title"], "text": copy["empty_inbox_text"]},
        "right_panel": right_panel,
    }


def present_analytics_page(
    *,
    chats: List[Dict[str, Any]],
    p: Optional[str],
    lang: str,
    q: str,
    status: str,
    source: str,
    unread: str,
    risk: str,
    date_from: str,
    date_to: str,
    get_inbox_read_at: Callable[[str], Optional[str]],
    get_chat_messages: Callable[..., List[Dict[str, Any]]],
    allowed_statuses: List[str],
    asset_version: str = "1",
) -> Dict[str, Any]:
    lang = get_inbox_lang(lang)
    copy = get_inbox_copy(lang)
    normalized = normalize_chat_rows([dict(row) for row in chats])
    filtered = filter_chats(
        normalized,
        q=q,
        status=status,
        source=source,
        unread=unread,
        risk=risk,
        date_from=date_from,
        date_to=date_to,
        get_inbox_read_at=get_inbox_read_at,
    )
    dashboard = build_dashboard_payload(
        filtered,
        lang,
        get_inbox_read_at=get_inbox_read_at,
        get_chat_messages=get_chat_messages,
    )
    counts = counter_map(filtered)
    filter_suffix = _filter_query_suffix(
        q=q,
        status=status,
        source=source,
        unread=unread,
        risk=risk,
        date_from=date_from,
        date_to=date_to,
    )

    return {
        "shell": _shell_model(
            lang=lang,
            p=p,
            nav="analytics",
            title=copy["page_analytics_title"],
            subtitle=copy["page_analytics_subtitle"],
            page_title=copy["nav_analytics"],
            include_charts=True,
            lang_path="/inbox/analytics",
            query_suffix=filter_suffix,
            asset_version=asset_version,
            page_data={"lang": lang, "p": p or "", "analytics": dashboard},
        ),
        "copy": copy,
        "filters": _filter_model(
            normalized=normalized,
            lang=lang,
            q=q,
            status=status,
            source=source,
            unread=unread,
            risk=risk,
            date_from=date_from,
            date_to=date_to,
            allowed_statuses=allowed_statuses,
        ),
        "dashboard": dashboard,
        "kpis": [
            {"label": copy["kpi_pipeline"], "value": format_money_value(dashboard["pipeline_total"], lang), "foot": copy["kpi_pipeline_open"]},
            {"label": copy["kpi_active"], "value": str(dashboard["active_deals"]), "foot": copy["kpi_active_analytics_foot"]},
            {
                "label": copy["kpi_avg_response_analytics"],
                "value": str(dashboard["avg_response"] if dashboard["avg_response"] is not None else "—"),
                "foot": copy["kpi_minutes"],
            },
            {"label": copy["kpi_hot"], "value": str(dashboard["hot_count"]), "foot": copy["kpi_hot_analytics_foot"]},
            {"label": copy["kpi_handoff"], "value": str(dashboard["bot_vs_human"]["human"]), "foot": copy["kpi_handoff_foot"]},
        ],
        "funnel": [
            {"label": copy["funnel_entered"], "value": str(dashboard["total_chats"])},
            {"label": copy["funnel_qualified"], "value": str(counts["qualified"])},
            {"label": copy["funnel_proposal"], "value": str(counts["proposal_sent"])},
            {"label": copy["funnel_paid"], "value": str(counts["paid"])},
        ],
        "top_products": [{"label": name, "value": str(count)} for name, count in dashboard["top_products"]],
        "top_cities": [{"label": city, "value": str(count)} for city, count in dashboard["top_cities"]],
    }


def present_clients_page(*, chats: List[Dict[str, Any]], p: Optional[str], lang: str, asset_version: str = "1") -> Dict[str, Any]:
    lang = get_inbox_lang(lang)
    copy = get_inbox_copy(lang)
    cards = []
    pipeline = [
        {"key": "new_lead", "label": "New", "cards": []},
        {"key": "qualified", "label": "Qualified", "cards": []},
        {"key": "proposal_sent", "label": "Proposal", "cards": []},
        {"key": "paid", "label": "Paid", "cards": []},
        {"key": "lost", "label": "Lost", "cards": []},
    ]
    pipeline_by_key = {column["key"]: column for column in pipeline}
    for row in normalize_chat_rows([dict(item) for item in chats]):
        context = _display_context(row, lang, copy)
        status = normalize_status(row.get("status"))
        source_key = normalize_source(row.get("source"), row.get("phone"))
        card = {
            "title": context["company_name"],
            "subtitle": context["customer_name"],
            "href": f"/inbox/{escape_html(str(row.get('phone') or ''))}?p={safe_qs_value(p)}&lang={lang}",
            "source_label": _source_label(source_key, copy),
            "status": status,
            "status_label": render_status_label(status, lang),
            "relative_time": _relative_time_label(row.get("last_user_at") or row.get("updated_at"), copy),
            "rows": [
                {"label": copy["field_city"], "value": context["city"]},
                {"label": copy["field_client_type"], "value": context["client_type"]},
                {"label": copy["field_interest"], "value": context["interest_product"]},
                {"label": copy["field_value"], "value": context["deal_value"]},
                {"label": copy["field_stage"], "value": context["pipeline_stage"]},
                {"label": copy["field_source"], "value": row.get("source") or copy["fallback_unknown_source"]},
            ],
        }
        cards.append(card)
        column_key = "lost" if status in {"closed_lost", "no_response"} else status
        pipeline_by_key.get(column_key, pipeline_by_key["new_lead"])["cards"].append(card)

    return {
        "shell": _shell_model(
            lang=lang,
            p=p,
            nav="clients",
            title="Leads",
            subtitle="Pipeline view across Instagram, WhatsApp, and Telegram.",
            page_title="Leads",
            lang_path="/inbox/clients",
            asset_version=asset_version,
        ),
        "copy": copy,
        "cards": cards,
        "pipeline": pipeline,
        "empty": {"title": copy["empty_clients_title"], "text": ""},
    }


def present_forecast_page(
    *,
    chats: List[Dict[str, Any]],
    p: Optional[str],
    lang: str,
    source: str,
    current_budget: float,
    planned_budget: float,
    deterioration_pct: float,
    daily_capacity_limit: float,
    get_chat_messages: Callable[..., List[Dict[str, Any]]],
    asset_version: str = "1",
) -> Dict[str, Any]:
    lang = get_inbox_lang(lang)
    copy = get_inbox_copy(lang)

    current_budget = float(current_budget or 0.0)
    planned_budget = float(planned_budget or 0.0)
    if planned_budget <= 0 and current_budget > 0:
        planned_budget = current_budget

    forecast = build_forecast_payload(
        chats=chats,
        source=source,
        current_budget=current_budget,
        planned_budget=planned_budget,
        deterioration_pct=deterioration_pct,
        daily_capacity_limit=daily_capacity_limit,
        get_chat_messages=get_chat_messages,
    )

    summary = forecast["summary"]
    rows = []
    for row in forecast["rows"]:
        rows.append(
            {
                "weekday": _forecast_weekday_label(row["weekday_key"], copy),
                "baseline_chats": _fmt_number(row["baseline_chats"], 2),
                "qual_rate": _fmt_pct(row["qual_rate"]),
                "paid_rate": _fmt_pct(row["paid_rate"]),
                "projected_chats": _fmt_number(row["projected_chats"], 2),
                "projected_qualified": _fmt_number(row["projected_qualified"], 2),
                "projected_paid": _fmt_number(row["projected_paid"], 2),
                "projected_revenue": format_money_value(row["projected_revenue"], lang) if row["projected_revenue"] > 0 else copy["forecast_none"],
                "capacity_badge": {
                    "label": copy["forecast_capacity_overloaded"] if row["capacity_status"] == "overloaded" else copy["forecast_capacity_ok"],
                    "class_name": build_badge_class("warning" if row["capacity_status"] == "overloaded" else "success"),
                },
                "confidence_badge": {
                    "label": _forecast_confidence_label(row["confidence"], copy),
                    "class_name": build_badge_class("danger" if row["confidence"] == "low" else ("warning" if row["confidence"] == "medium" else "success")),
                },
            }
        )

    source_options = [{"value": "", "label": copy["forecast_all_sources"], "selected": source == ""}]
    source_options.extend(
        {"value": item, "label": _source_label(item, copy), "selected": normalize_source(source) == item}
        for item in forecast["inputs"]["source_options"]
    )

    warning_labels = [_forecast_warning_label(item, copy) for item in forecast["warnings"]]
    recommendation = forecast["recommendation"]
    recommendation_points = [_forecast_point_label(item, copy) for item in recommendation["points"]]

    def join_weekdays(items: List[str]) -> str:
        labels = [_forecast_weekday_label(item, copy) for item in items]
        return ", ".join(labels) if labels else copy["forecast_none"]

    economics_rows = [
        {"label": copy["forecast_metric_mode"], "value": _forecast_mode_label(summary["mode_key"], copy)},
        {"label": copy["forecast_metric_budget_multiplier"], "value": f'{summary["budget_multiplier"]:.2f}x'},
        {"label": copy["forecast_metric_effective_multiplier"], "value": f'{summary["effective_multiplier"]:.2f}x'},
        {"label": copy["forecast_metric_weeks_covered"], "value": _fmt_number(summary["weeks_covered"], 2)},
        {"label": copy["forecast_metric_qual_rate"], "value": _fmt_pct(summary["overall_qual_rate"])},
        {"label": copy["forecast_metric_paid_rate"], "value": _fmt_pct(summary["overall_paid_rate"])},
        {"label": copy["forecast_metric_avg_deal_value"], "value": format_money_value(summary["overall_avg_deal_value"], lang) if summary["overall_avg_deal_value"] > 0 else copy["forecast_none"]},
        {"label": copy["forecast_metric_cost_per_conversation"], "value": format_money_value(summary["cost_per_conversation"], lang) if summary["cost_per_conversation"] > 0 else copy["forecast_none"]},
        {"label": copy["forecast_metric_projected_cost_per_conversation"], "value": format_money_value(summary["projected_cost_per_conversation"], lang) if summary["projected_cost_per_conversation"] > 0 else copy["forecast_none"]},
        {"label": copy["forecast_metric_real_cac"], "value": format_money_value(summary["real_cac"], lang) if summary["real_cac"] else copy["forecast_none"]},
        {"label": copy["forecast_metric_estimated_cac"], "value": format_money_value(summary["estimated_cac"], lang) if summary["estimated_cac"] > 0 else copy["forecast_none"]},
        {"label": copy["forecast_metric_break_even_cac"], "value": format_money_value(summary["break_even_cac"], lang) if summary["break_even_cac"] > 0 else copy["forecast_none"]},
        {"label": copy["forecast_metric_target_cac"], "value": format_money_value(summary["target_cac"], lang) if summary["target_cac"] > 0 else copy["forecast_none"]},
        {"label": copy["forecast_metric_max_cost_per_conversation"], "value": format_money_value(summary["max_cost_per_conversation"], lang) if summary["max_cost_per_conversation"] > 0 else copy["forecast_none"]},
        {"label": copy["forecast_metric_recommended_test_budget"], "value": format_money_value(summary["recommended_test_budget"], lang) if summary["recommended_test_budget"] > 0 else copy["forecast_none"]},
        {"label": copy["forecast_metric_safe_scale_limit"], "value": f'{_fmt_number(summary["safe_scale_limit_pct"])}%'},
        {"label": copy["forecast_metric_loss_point_spend"], "value": format_money_value(summary["loss_point_spend"], lang) if summary["loss_point_spend"] else copy["forecast_none"]},
        {"label": copy["forecast_metric_peak_profit"], "value": format_money_value(summary["peak_profit"], lang) if summary["peak_profit"] else copy["forecast_none"]},
    ]

    return {
        "shell": _shell_model(
            lang=lang,
            p=p,
            nav="forecast",
            title=copy["page_forecast_title"],
            subtitle=copy["page_forecast_subtitle"],
            page_title=copy["nav_forecast"],
            include_charts=True,
            lang_path="/inbox/forecast",
            asset_version=asset_version,
            page_data={
                "lang": lang,
                "p": p or "",
                "path": "/inbox/forecast",
                "forecast": forecast["charts"],
            },
        ),
        "copy": copy,
        "filters": {
            "source": source,
            "source_options": source_options,
            "current_budget": _fmt_number(current_budget, 2),
            "planned_budget": _fmt_number(planned_budget, 2),
            "deterioration_pct": _fmt_number(deterioration_pct, 2),
            "daily_capacity_limit": _fmt_number(daily_capacity_limit, 2),
        },
        "kpis": [
            {"label": copy["forecast_kpi_projected_chats"], "value": _fmt_number(summary["projected_chats"], 2), "foot": copy["forecast_kpi_projected_chats_foot"]},
            {"label": copy["forecast_kpi_projected_qualified"], "value": _fmt_number(summary["projected_qualified"], 2), "foot": copy["forecast_kpi_projected_qualified_foot"]},
            {"label": copy["forecast_kpi_projected_paid"], "value": _fmt_number(summary["projected_paid"], 2), "foot": copy["forecast_kpi_projected_paid_foot"]},
            {"label": copy["forecast_kpi_projected_revenue"], "value": format_money_value(summary["projected_revenue"], lang) if summary["projected_revenue"] > 0 else copy["forecast_none"], "foot": copy["forecast_kpi_projected_revenue_foot"]},
            {"label": copy["forecast_kpi_overloaded_days"], "value": _fmt_number(len(summary["overloaded_days"])), "foot": copy["forecast_kpi_overloaded_days_foot"]},
            {"label": copy["forecast_kpi_confidence"], "value": _forecast_confidence_label(summary["confidence"]["label"], copy), "foot": copy["forecast_kpi_confidence_foot"]},
        ],
        "table": {
            "title": copy["forecast_table_title"],
            "subtitle": copy["forecast_table_subtitle"],
            "columns": [
                copy["forecast_col_weekday"],
                copy["forecast_col_baseline_chats"],
                copy["forecast_col_qual_rate"],
                copy["forecast_col_paid_rate"],
                copy["forecast_col_projected_chats"],
                copy["forecast_col_projected_qualified"],
                copy["forecast_col_projected_paid"],
                copy["forecast_col_projected_revenue"],
                copy["forecast_col_capacity"],
                copy["forecast_col_confidence"],
            ],
            "rows": rows,
        },
        "recommendation": {
            "title": copy["forecast_recommend_title"],
            "subtitle": copy["forecast_recommend_subtitle"],
            "headline": _forecast_headline_label(recommendation["headline"], copy),
            "points": recommendation_points,
            "best_days": join_weekdays(recommendation["best_weekdays"]),
            "weak_days": join_weekdays(recommendation["weak_weekdays"]),
            "sparse_days": join_weekdays(recommendation["sparse_weekdays"]),
            "warning_title": copy["forecast_warning_title"],
            "warnings": warning_labels,
            "best_days_label": copy["forecast_best_days"],
            "weak_days_label": copy["forecast_weak_days"],
            "sparse_days_label": copy["forecast_sparse_days"],
        },
        "economics": {
            "title": copy["forecast_econ_title"],
            "subtitle": copy["forecast_econ_subtitle"],
            "rows": economics_rows,
        },
        "charts": {
            "volume_title": copy["forecast_chart_volume_title"],
            "volume_subtitle": copy["forecast_chart_volume_subtitle"],
            "paid_title": copy["forecast_chart_paid_title"],
            "paid_subtitle": copy["forecast_chart_paid_subtitle"],
        },
    }


def present_chat_page(
    *,
    chat_key: str,
    p: Optional[str],
    lang: str,
    chat_row: Dict[str, Any],
    all_chats: List[Dict[str, Any]],
    messages: List[Dict[str, Any]],
    get_inbox_read_at: Callable[[str], Optional[str]],
    get_chat_messages: Callable[..., List[Dict[str, Any]]],
    allowed_statuses: List[str],
    asset_version: str = "1",
) -> Dict[str, Any]:
    lang = get_inbox_lang(lang)
    copy = get_inbox_copy(lang)
    txt = INBOX_TXT[lang]

    chat = normalize_chat_rows([dict(chat_row)])[0]
    normalized = normalize_chat_rows([dict(item) for item in all_chats])
    dashboard = build_dashboard_payload(
        normalized,
        lang,
        get_inbox_read_at=get_inbox_read_at,
        get_chat_messages=get_chat_messages,
    )
    current_context = _display_context(chat, lang, copy)
    selected_source_key = normalize_source(chat.get("source"), chat.get("phone"))
    selected_source_label = _source_label(selected_source_key, copy)

    message_cache: Dict[Any, List[Dict[str, Any]]] = {}
    queue_scope = normalized[:50]
    queue_cards = [
        _queue_card_model(
            chat=item,
            lang=lang,
            copy=copy,
            p=p,
            href=f"/inbox/{escape_html(str(item.get('phone') or ''))}?p={safe_qs_value(p)}&lang={lang}",
            get_inbox_read_at=get_inbox_read_at,
            get_chat_messages=get_chat_messages,
            message_cache=message_cache,
            active=str(item.get("phone") or "") == chat_key,
        )
        for item in queue_scope
    ]
    queue_tab_counts = _tab_counts(queue_scope, get_inbox_read_at, get_chat_messages)
    source_tab_counts = _source_counts(normalized)
    source_tab_counts["unread"] = sum(1 for item in normalized if is_unread(item, get_inbox_read_at))
    source_tab_counts["action_required"] = sum(
        1 for item in normalized
        if compute_chat_radar_flags(item, get_inbox_read_at, get_chat_messages)["action_required"]
    )
    source_tab_counts["human_mode"] = sum(1 for item in normalized if (item.get("mode_raw") or item.get("mode") or "").strip().lower() == "human")
    source_tabs_model = _source_tabs(
        copy=copy,
        base_href="/inbox",
        p=p,
        lang=lang,
        selected_source=chat.get("source") or "",
        counts=source_tab_counts,
    )

    message_items = []
    for row in messages:
        message = dict(row)
        direction = (message.get("direction") or "").strip().lower()
        sender_type = (message.get("sender_type") or "").strip().lower()
        class_name = "cc-message"
        if direction == "outbound":
            class_name += " is-outbound"
        if sender_type == "system":
            class_name += " is-system"
        is_bot = sender_type in {"bot", "system"}
        if is_bot:
            class_name += " is-bot"
        media = _message_kind_and_label(message, copy)
        media_href = (message.get("media_url") or "").strip()
        filename = _media_filename(media_href or message.get("text") or "")
        media_label = media["label"]
        if filename and media["kind"] in {"pdf", "document"}:
            media_label = f"{media_label} · {filename}"
        message_items.append(
            {
                "class": class_name,
                "meta_left": f'{message.get("sender_type") or ""} · {message.get("direction") or ""}',
                "meta_right": format_dt_short(message.get("created_at")),
                "body": message.get("text") or "",
                "message_kind": media["kind"] if sender_type != "system" else "system",
                "is_bot": is_bot,
                "media_label": media_label,
                "media_href": media_href,
                "sender_label": copy["badge_bot"] if is_bot else (copy["badge_human"] if direction == "outbound" else txt["client"]),
            }
        )

    header_badges = [
        _source_chip(chat.get("source"), copy),
        {"label": _mode_label(chat.get("mode") or "bot", copy), "class_name": build_badge_class("neutral")},
        {"label": render_status_label(chat.get("status"), lang), "class_name": build_badge_class("neutral")},
        {"label": current_context["lead_temperature"], "class_name": build_badge_class("neutral")},
    ]

    return {
        "shell": _shell_model(
            lang=lang,
            p=p,
            nav="inbox",
            title=current_context["company_name"],
            subtitle=copy["page_inbox_subtitle"],
            page_title=f'{txt["title"]} — {current_context["company_name"]}',
            lang_path=f"/inbox/{chat_key}",
            asset_version=asset_version,
            page_data={
                "lang": lang,
                "p": p or "",
                "chat_key": chat_key,
                "client_name": current_context["customer_name"],
                "chat_name": current_context["company_name"],
                "source_key": selected_source_key,
                "source_label": selected_source_label,
                "source_tabs": source_tabs_model,
            },
        ),
        "copy": copy,
        "kpis": [
            {"label": copy["kpi_pipeline"], "value": format_money_value(dashboard["pipeline_total"], lang), "foot": copy["kpi_pipeline_scope_all"]},
            {"label": copy["kpi_active"], "value": str(dashboard["active_deals"]), "foot": copy["kpi_active_analytics_foot"]},
            {
                "label": copy["kpi_avg_response"],
                "value": str(dashboard["avg_response"] if dashboard["avg_response"] is not None else "—"),
                "foot": copy["kpi_minutes"],
            },
            {"label": copy["kpi_hot"], "value": str(dashboard["hot_count"]), "foot": f'{dashboard["unread_count"]} {copy["kpi_hot_unread_now"]}'},
            {
                "label": copy["kpi_overdue"],
                "value": str(dashboard["stuck_count"] + dashboard["overdue_count"]),
                "foot": copy["kpi_overdue_foot"],
            },
        ],
        "queue_panel": {
            "title": copy["queue_chat_title"],
            "subtitle": copy["queue_chat_subtitle"],
            "cards": queue_cards,
            "source_tabs": source_tabs_model,
            "tabs": _queue_tabs(
                copy=copy,
                base_href=f"/inbox/{chat_key}",
                p=p,
                lang=lang,
                filter_suffix="",
                counts=queue_tab_counts,
            ),
            "default_tab": _default_tab(queue_tab_counts),
        },
        "conversation": {
            "title": current_context["company_name"],
            "subtitle": _conversation_subtitle(chat, current_context, chat_key, copy),
            "source_key": selected_source_key,
            "source_label": selected_source_label,
            "badges": header_badges,
            "summary": [
                {"label": copy["field_client_type"], "value": current_context["client_type"]},
                {"label": copy["field_city"], "value": current_context["city"]},
                {"label": copy["field_product"], "value": current_context["interest_product"]},
                {"label": copy["field_deal_amount"], "value": current_context["deal_value"]},
            ],
            "spotlight": [
                {"label": copy["field_stage"], "value": current_context["pipeline_stage"]},
                {"label": copy["field_assigned_manager"], "value": current_context["assigned_manager"]},
                {"label": copy["field_next_action"], "value": current_context["next_action"]},
                {"label": copy["field_next_action_at"], "value": current_context["next_action_at"]},
            ],
            "messages": message_items,
            "messages_empty": {"title": copy["empty_messages_title"], "text": copy["empty_messages_text"]},
            "quick_replies": quick_reply_items(lang),
            "current_mode": _mode_label(chat.get("mode") or "bot", copy),
            "status_options": _status_options(lang, chat.get("status"), allowed_statuses),
            "send_label": txt["send"],
        },
        "deal_form": {
            "insight": {
                "label": copy["label_qualification_insight"],
                "value": current_context["qualification_summary"],
            },
            "action_rows": [
                {"label": copy["field_next_action"], "value": current_context["next_action"]},
                {"label": copy["field_next_action_at"], "value": current_context["next_action_at"]},
                {"label": copy["field_lead_temperature"], "value": current_context["lead_temperature"]},
                {"label": copy["field_assigned_manager"], "value": current_context["assigned_manager"]},
            ],
            "details_title": copy["section_additional_details"],
            "detail_rows": [
                {"label": copy["field_city"], "value": current_context["city"]},
                {"label": copy["field_client_type"], "value": current_context["client_type"]},
                {"label": copy["field_source"], "value": chat.get("source") or copy["fallback_unknown_source"]},
                {"label": copy["field_product"], "value": current_context["interest_product"]},
                {"label": copy["field_deal_amount"], "value": current_context["deal_value"]},
            ],
            "fields": [
                {"label": copy["field_company"], "name": "company_name", "value": current_context["company_name"]},
                {"label": copy["field_contact"], "name": "customer_name", "value": current_context["customer_name"]},
                {"label": copy["field_client_type"], "name": "client_type", "value": current_context["client_type"]},
                {"label": copy["field_city"], "name": "city", "value": current_context["city"]},
                {"label": copy["field_product"], "name": "interest_product", "value": current_context["interest_product"]},
                {"label": copy["field_deal_amount"], "name": "deal_value", "value": current_context["deal_value"]},
                {"label": copy["field_pipeline_stage"], "name": "pipeline_stage", "value": current_context["pipeline_stage"]},
                {"label": copy["field_bot_state"], "name": "bot_state", "value": current_context["bot_state"]},
                {"label": copy["field_lead_temperature"], "name": "lead_temperature", "value": current_context["lead_temperature"]},
                {"label": copy["field_assigned_manager"], "name": "assigned_manager", "value": current_context["assigned_manager"]},
                {"label": copy["field_next_action"], "name": "next_action", "value": current_context["next_action"]},
                {"label": copy["field_next_action_at"], "name": "next_action_at", "value": current_context["next_action_at"]},
            ],
            "qualification_summary": current_context["qualification_summary"],
            "notes": chat.get("notes") or "",
        },
    }
