from typing import Any, Dict

from inbox_utils import escape_html


def build_badge_class(tone: str, extra: str = "") -> str:
    class_name = "cc-badge"
    normalized = str(tone or "neutral").strip().lower()
    if normalized == "unread":
        class_name += " is-unread"
    elif normalized == "warning":
        class_name += " is-warning"
    elif normalized == "danger":
        class_name += " is-danger"
    elif normalized == "success":
        class_name += " is-success"
    extra_class = str(extra or "").strip()
    if extra_class:
        class_name += f" {extra_class}"
    return class_name


def build_chat_card(item: Dict[str, Any]) -> Dict[str, Any]:
    card = dict(item)
    card["class_name"] = (
        f"{card.get('temperature_class', 'cc-chat-card--normal')}"
        f"{' is-active' if card.get('active') else ''}"
        f"{' cc-chat-card--urgent' if card.get('is_urgent') else ''}"
        f"{' cc-chat-card--priority' if card.get('is_top_priority') else ''}"
        f"{' cc-chat-card--money' if card.get('has_high_value') else ''}"
    ).strip()
    card["chips_html"] = "".join(
        f'<span class="{escape_html(chip["class_name"])}">{escape_html(chip["label"])}</span>'
        for chip in card.get("chips", [])
    )
    card["due_html"] = (
        f'<span class="cc-chat-due">{escape_html(card.get("due_label") or "")}</span>'
        if card.get("next_action_due")
        else ""
    )
    card["money_html"] = (
        f'<span class="cc-chat-money">{escape_html(card.get("deal_value") or "")}</span>'
        if card.get("has_money_signal")
        else ""
    )
    card["reason_html"] = (
        f'<div class="cc-chat-reason">{escape_html(card["reason_label"])}</div>'
        if card.get("reason_label")
        else ""
    )
    card["unread_html"] = '<span class="cc-unread-dot" aria-label="Unread"></span>' if card.get("unread") else ""
    return card
