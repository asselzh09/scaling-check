import json
from typing import Any, Dict, List, Optional

from inbox_copy import get_inbox_copy
from inbox_utils import escape_html, safe_qs_value



def render_lang_switcher(
    p: Optional[str],
    current_lang: str,
    title: str,
    chat_id: Optional[str] = None,
    current_path: Optional[str] = None,
    query_suffix: str = "",
) -> str:
    p_safe = safe_qs_value(p)
    base = current_path or (f"/inbox/{escape_html(chat_id)}" if chat_id else "/inbox")
    base = f"{base}?p={p_safe}"
    return (
        f'<div class="cc-lang-switch" aria-label="{escape_html(title)}">'
        f'<span class="cc-lang-label">{escape_html(title)}</span>'
        f'<a class="{"is-active" if current_lang == "ru" else ""}" href="{base}&lang=ru{escape_html(query_suffix)}">RU</a>'
        f'<a class="{"is-active" if current_lang == "kz" else ""}" href="{base}&lang=kz{escape_html(query_suffix)}">KZ</a>'
        f'<a class="{"is-active" if current_lang == "en" else ""}" href="{base}&lang=en{escape_html(query_suffix)}">EN</a>'
        "</div>"
    )

def _render_sidebar(shell: Dict[str, Any]) -> str:
    links = ""
    for item in shell["nav_items"]:
        links += (
            f'<a class="{escape_html(item["class_name"])}" href="{escape_html(item["href"])}">'
            f'<span class="cc-nav-icon">{escape_html(item["icon"])}</span>'
            f'<span>{escape_html(item["label"])}</span>'
            "</a>"
        )
    copy = shell["copy"]
    return f"""
    <aside class="cc-sidebar">
      <div class="cc-brand">
        <div class="cc-brand-mark">{escape_html(copy["brand_mark"])}</div>
        <div class="cc-brand-name">{escape_html(copy["brand_name"])}</div>
        <div class="cc-brand-sub">{escape_html(copy["brand_sub"])}</div>
      </div>
      <nav class="cc-nav">{links}</nav>
      <section class="cc-sidebar-meta">
        <div class="cc-sidebar-meta-label">{escape_html(copy["kicker"])}</div>
        <strong>{escape_html(shell["heading_title"])}</strong>
        <span>{escape_html(shell["heading_subtitle"])}</span>
      </section>
    </aside>
    """


def render_shell(*, shell: Dict[str, Any], body: str) -> str:
    title = shell["title"]
    lang = shell["lang"]
    p_safe = safe_qs_value(shell.get("p"))
    copy = shell["copy"]
    query_suffix = escape_html(shell.get("query_suffix", ""))
    chat_key_attr = escape_html(shell.get("page_data", {}).get("chat_key", ""))
    asset_version = escape_html(str(shell.get("asset_version", "1")))
    page_payload_json = shell["page_payload_json"]
    chart_script = (
        '<script defer src="https://cdn.jsdelivr.net/npm/chart.js@4.4.1/dist/chart.umd.min.js"></script>'
        if shell.get("include_charts")
        else ""
    )
    return f"""<!DOCTYPE html>
<html lang="{lang}">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>{escape_html(title)}</title>
  <link rel="preconnect" href="https://fonts.googleapis.com">
  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
  <link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&display=swap" rel="stylesheet">
  <link rel="preload" href="/static/app.css?v={asset_version}" as="style">
  <link rel="stylesheet" href="/static/app.css?v={asset_version}">
</head>
<body>
  <div class="cc-app" data-nav="{escape_html(shell['nav'])}" data-chat-key="{chat_key_attr}">
    {_render_sidebar(shell)}
    <main class="cc-main">
      <header class="cc-topbar">
        <div class="cc-heading">
          <div class="cc-heading-kicker">{escape_html(copy["kicker"])}</div>
          <h1>{escape_html(shell["heading_title"])}</h1>
          <p>{escape_html(shell["heading_subtitle"])}</p>
        </div>
        <div class="cc-top-actions">
          <div class="cc-top-pulse">
            <span class="cc-top-pulse-dot"></span>
            <span>{escape_html(copy["brand_name"])}</span>
          </div>
          {render_lang_switcher(shell.get("p"), lang, copy["lang_label"], shell.get("page_data", {}).get("chat_key"), shell.get("lang_path"), shell.get("query_suffix", ""))}
        </div>
      </header>
      <div class="cc-mobile-bar">
        <strong>{escape_html(copy["mobile_title"])}</strong>
        <a href="/inbox?p={p_safe}&lang={lang}{query_suffix}">{escape_html(copy["nav_inbox"])}</a>
      </div>
      {body}
    </main>
  </div>
  <script id="cc-page-data" type="application/json">{page_payload_json}</script>
  {chart_script}
  <script defer src="/static/app.js?v={asset_version}"></script>
</body>
</html>"""


def render_kpis(items: List[Dict[str, Any]]) -> str:
    cards = []
    for item in items:
        cards.append(
            f"""
            <article class="cc-kpi">
              <div class="cc-kpi-label">{escape_html(item["label"])}</div>
              <div class="cc-kpi-value">{escape_html(item["value"])}</div>
              <div class="cc-kpi-foot">{escape_html(item["foot"])}</div>
            </article>
            """
        )
    return f'<section class="cc-kpis">{"".join(cards)}</section>'


def render_badge(item: Dict[str, str]) -> str:
    tone = item.get("tone", "neutral")
    class_name = "cc-badge"
    badge_class = item.get("class", "")
    if tone == "unread":
        class_name += " is-unread"
    elif tone == "warning":
        class_name += " is-warning"
    elif tone == "danger":
        class_name += " is-danger"
    elif tone == "success":
        class_name += " is-success"
    if badge_class:
        class_name += f" {badge_class}"
    return f'<span class="{class_name}">{escape_html(item["label"])}</span>'


def render_option_items(options: List[Dict[str, Any]]) -> str:
    return "".join(
        f'<option value="{escape_html(item["value"])}"{" selected" if item.get("selected") else ""}>{escape_html(item["label"])}</option>'
        for item in options
    )


def render_filter_form(
    *,
    action: str,
    p: Optional[str],
    lang: str,
    q: str,
    status_options_html: str,
    source_options_html: str,
    risk_options_html: str,
    unread_selected: str,
    date_from: str,
    date_to: str,
    labels: Dict[str, str],
    reset_href: str,
) -> str:
    selected_unread = "selected" if unread_selected == "1" else ""
    return f"""
    <form method="get" action="{escape_html(action)}" class="cc-filter-form">
      <input type="hidden" name="p" value="{safe_qs_value(p)}">
      <input type="hidden" name="lang" value="{escape_html(lang)}">
      <div class="cc-filter-grid">
        <div class="cc-field cc-field-span-2">
          <label>{escape_html(labels["search"])}</label>
          <input class="cc-input" type="text" name="q" value="{escape_html(q)}">
        </div>
        <div class="cc-field">
          <label>{escape_html(labels["status"])}</label>
          <select class="cc-select" name="status">{status_options_html}</select>
        </div>
        <div class="cc-field">
          <label>{escape_html(labels["source"])}</label>
          <select class="cc-select" name="source">{source_options_html}</select>
        </div>
        <div class="cc-field">
          <label>{escape_html(labels["risk"])}</label>
          <select class="cc-select" name="risk">{risk_options_html}</select>
        </div>
        <div class="cc-field">
          <label>{escape_html(labels["unread"])}</label>
          <select class="cc-select" name="unread">
            <option value="">{escape_html(labels["all"])}</option>
            <option value="1" {selected_unread}>{escape_html(labels["unread"])}</option>
          </select>
        </div>
        <div class="cc-field">
          <label>{escape_html(labels["date_from"])}</label>
          <input class="cc-input" type="date" name="date_from" value="{escape_html(date_from)}">
        </div>
        <div class="cc-field">
          <label>{escape_html(labels["date_to"])}</label>
          <input class="cc-input" type="date" name="date_to" value="{escape_html(date_to)}">
        </div>
      </div>
      <div class="cc-form-actions">
        <button class="cc-btn cc-btn-primary" type="submit">{escape_html(labels["apply"])}</button>
        <a class="cc-btn cc-btn-secondary" href="{escape_html(reset_href)}">{escape_html(labels["reset"])}</a>
      </div>
    </form>
    """


def render_inbox_search_form(*, action: str, p: Optional[str], lang: str, q: str, labels: Dict[str, str]) -> str:
    return f"""
    <form method="get" action="{escape_html(action)}" class="cc-inbox-search">
      <input type="hidden" name="p" value="{safe_qs_value(p)}">
      <input type="hidden" name="lang" value="{escape_html(lang)}">
      <input class="cc-input" type="search" name="q" value="{escape_html(q)}" placeholder="{escape_html(labels['search'])}">
    </form>
    """


def render_chat_card(item: Dict[str, Any]) -> str:
    active_class = " is-active" if item.get("active") else ""
    urgent_class = " cc-chat-card--urgent" if item.get("is_urgent") else ""
    priority_class = " cc-chat-card--priority" if item.get("is_top_priority") else ""
    money_priority_class = " cc-chat-card--money" if item.get("has_high_value") else ""
    badge = item.get("status_badge") or {"label": "", "tone": "neutral"}
    badges_html = ""
    for chip in item.get("chips", []):
        badge_class = f"cc-badge {chip.get('class', '')}".strip()
        if chip.get("tone") == "unread":
            badge_class += " is-unread"
        elif chip.get("tone") == "warning":
            badge_class += " is-warning"
        elif chip.get("tone") == "danger":
            badge_class += " is-danger"
        elif chip.get("tone") == "success":
            badge_class += " is-success"
        badges_html += f'''
<span class="{badge_class}">
  {escape_html(chip["label"])}
</span>
'''
    due_html = ""
    if item.get("next_action_due"):
        due_html = f'<span class="cc-chat-due">{escape_html(item.get("due_label") or "")}</span>'
    money_html = ""
    if item.get("has_money_signal"):
        money_html = f'<span class="cc-chat-money">{escape_html(item.get("deal_value") or "")}</span>'
    reason_html = ""
    if item.get("reason_label"):
        reason_html = f'<div class="cc-chat-reason">{escape_html(item["reason_label"])}</div>'
    unread_dot = '<span class="cc-unread-dot" aria-label="Unread"></span>' if item.get("unread") else ""
    return f"""
    <a class="cc-chat-card {escape_html(item.get('temperature_class', 'cc-chat-card--normal'))}{active_class}{urgent_class}{priority_class}{money_priority_class}" data-risk="{escape_html(item.get('risk', 'normal'))}" data-source="{escape_html(item.get('source_key', 'unknown'))}" data-tab-keys="{escape_html(item.get('tab_keys', 'all'))}" href="{escape_html(item['href'])}">
      <span class="cc-chat-accent" aria-hidden="true"></span>
      <div class="cc-chat-card-main">
        <div class="cc-chat-avatar">{escape_html(item.get("avatar_initials", "?"))}</div>
        <div class="cc-chat-body">
          <div class="cc-chat-headline">
            <div class="cc-chat-title">{escape_html(item["title"])}</div>
            {money_html}
          </div>
          <div class="cc-chat-sub">{escape_html(item["subtitle"])}</div>
          {reason_html}
          <div class="cc-chat-preview">{item.get("preview_html", "")}</div>
          <div class="cc-chat-row">{badges_html}{due_html}</div>
          <div class="cc-chat-mini-meta">{escape_html(item.get("meta_line", ""))}</div>
        </div>
        <div class="cc-chat-side">
          {unread_dot}
          <span class="cc-chat-status-badge is-{escape_html(badge.get('tone', 'neutral'))}">{escape_html(badge.get("label", ""))}</span>
          <div class="cc-chat-time">{escape_html(item.get("relative_time", ""))}</div>
        </div>
      </div>
    </a>
    """


def render_queue_tabs(tabs: List[Dict[str, Any]]) -> str:
    if not tabs:
        return ""
    return '<div class="cc-queue-tabs">' + "".join(
        f'<a class="cc-queue-tab{" is-active" if item.get("is_active") else ""}" href="{escape_html(item["href"])}"><span>{escape_html(item["label"])}</span><span class="cc-queue-tab-count">{escape_html(str(item["count"]))}</span></a>'
        for item in tabs
    ) + "</div>"


def render_source_tabs(tabs: List[Dict[str, Any]]) -> str:
    if not tabs:
        return ""
    items = []
    for item in tabs:
        items.append(
            f'<a class="cc-source-tab{" is-active" if item.get("is_active") else ""}" data-source-tab="{escape_html(item["key"])}" href="{escape_html(item["href"])}"><span>{escape_html(item["label"])}</span><span class="cc-source-tab-count">{escape_html(str(item["count"]))}</span></a>'
        )
    return '<div class="cc-source-tabs">' + "".join(items) + "</div>"


def render_chat_list_panel(*, title: str, subtitle: str, cards_html: str, filters_html: str = "", tabs_html: str = "", source_tabs_html: str = "", default_tab: str = "all", empty_html: str = "", radar: bool = True) -> str:
    radar_attrs = f' data-radar-tabs="1" data-default-tab="{escape_html(default_tab)}"' if radar else ""
    return f"""
    <aside class="cc-panel cc-queue-panel"{radar_attrs}>
      <div class="cc-panel-head">
        <div class="cc-panel-title">
          <h2>{escape_html(title)}</h2>
          <span>{escape_html(subtitle)}</span>
        </div>
      </div>
      {source_tabs_html}
      {filters_html}
      {tabs_html}
      <div class="cc-chat-list">{cards_html}</div>
      <div class="cc-tab-empty" style="display:none;">{empty_html}</div>
    </aside>
    """


def render_inbox_control_bar(*, source_tabs_html: str, chips_html: str = "", search_html: str = "") -> str:
    chips = f'<div class="cc-inbox-chip-row">{chips_html}</div>' if chips_html else ""
    return f"""
      <div class="cc-inbox-nav-row">
        {source_tabs_html}
        {search_html}
      </div>
      {chips}
    """


def render_empty_panel(title: str, text: str, extra_class: str = "") -> str:
    class_name = f"cc-panel cc-empty-panel {extra_class}".strip()
    return (
        f'<section class="{class_name}"><div class="cc-empty-state">'
        f'<div><h3>{escape_html(title)}</h3><p>{escape_html(text)}</p></div></div></section>'
    )


def render_side_rows(rows: List[Dict[str, str]], empty_title: str = "—") -> str:
    if not rows:
        return f'<div class="cc-side-row"><span>{escape_html(empty_title)}</span><strong>—</strong></div>'
    return "".join(
        f'<div class="cc-side-row"><span>{escape_html(row["label"])}</span><strong>{escape_html(row["value"])}</strong></div>'
        for row in rows
    )


def render_side_card(title: str, body_html: str, subtitle: str = "") -> str:
    subtitle_html = f"<span>{escape_html(subtitle)}</span>" if subtitle else ""
    return (
        f'<section class="cc-panel"><div class="cc-panel-head"><div class="cc-panel-title"><h2>{escape_html(title)}</h2>{subtitle_html}</div></div>'
        f"{body_html}</section>"
    )


def render_deal_summary_panel(title: str, subtitle: str, cards_html: str) -> str:
    return f"""
    <aside class="cc-panel cc-intel-panel">
      <div class="cc-panel-head">
        <div class="cc-panel-title">
          <h2>{escape_html(title)}</h2>
          <span>{escape_html(subtitle)}</span>
        </div>
      </div>
      <div class="cc-side-scroll">{cards_html}</div>
    </aside>
    """


def render_qualification_insight_card(label: str, value: str) -> str:
    return (
        '<section class="cc-insight-card">'
        f'<small>{escape_html(label)}</small>'
        f'<strong>{escape_html(value)}</strong>'
        "</section>"
    )


def render_conversation_header(header: Dict[str, Any]) -> str:
    badges = "".join(render_badge(badge) for badge in header.get("badges", []))
    summary = "".join(
        f"""
        <div class="cc-summary-card">
          <small>{escape_html(item["label"])}</small>
          <strong>{escape_html(item["value"])}</strong>
        </div>
        """
        for item in header.get("summary", [])
    )
    spotlight = "".join(
        f'<div class="cc-side-row"><span>{escape_html(item["label"])}</span><strong>{escape_html(item["value"])}</strong></div>'
        for item in header.get("spotlight", [])
    )
    return f"""
    <div class="cc-conversation-head">
      <div class="cc-conversation-head-top">
        <div class="cc-conversation-identity">
          <button class="cc-mobile-back" type="button" onclick="showMobilePanel('list')">Back to chats</button>
          <div class="cc-panel-title">
            <h2 id="clientNameText">{escape_html(header["title"])}</h2>
            <span>{escape_html(header["subtitle"])}</span>
          </div>
        </div>
        <div class="cc-badges">{badges}</div>
      </div>
      <div class="cc-conversation-summary">{summary}</div>
      <div class="cc-deal-spotlight">{spotlight}</div>
    </div>
    """


def render_message_article(message: Dict[str, str]) -> str:
    pill_html = ""
    if message.get("is_bot"):
        pill_html = f'<span class="cc-message-pill is-bot">{escape_html(message.get("sender_label", ""))}</span>'
    elif message.get("sender_label"):
        pill_html = f'<span class="cc-message-pill">{escape_html(message.get("sender_label", ""))}</span>'

    media_html = ""
    if message.get("message_kind") and message.get("message_kind") != "text":
        label = escape_html(message.get("media_label", ""))
        href = escape_html(message.get("media_href", ""))
        if href:
            media_html = f'<div class="cc-message-media"><a class="cc-message-link" href="{href}" target="_blank" rel="noopener noreferrer">{label}</a></div>'
        else:
            media_html = f'<div class="cc-message-media"><span class="cc-message-file">{label}</span></div>'

    return f"""
    <article class="{escape_html(message['class'])}">
      <div class="cc-message-meta">
        <span class="cc-message-meta-left">{pill_html}<span>{escape_html(message['meta_left'])}</span></span>
        <span>{escape_html(message['meta_right'])}</span>
      </div>
      <div class="cc-message-body">{escape_html(message['body'])}</div>
      {media_html}
    </article>
    """


def render_quick_reply_buttons(items: List[Dict[str, str]]) -> str:
    return "".join(
        f"""<button type="button" class="cc-dropdown-item"
        data-template='{item["template_json"]}'
        data-attachments='{item["attachments_json"]}'>{escape_html(item["title"])}</button>"""
        for item in items
    )


def render_conversation_panel(
    *,
    header_html: str,
    messages_html: str,
    quick_reply_button_label: str,
    quick_reply_buttons_html: str,
    chat_key: str,
    p: Optional[str],
    lang: str,
    current_mode: str,
    status_options_html: str,
    send_label: str,
    mode_prefix: str,
    composer_placeholder: str,
    upload_label: str,
    upload_hint: str,
    upload_hint_small: str,
    upload_button_label: str,
) -> str:
    return f"""
    <section class="cc-panel cc-conversation">
      {header_html}
      <div class="cc-message-stream">{messages_html}</div>
      <div class="cc-composer-shell">
        <div class="cc-toolbar">
          <div class="cc-quick-wrap">
            <button type="button" class="cc-btn cc-btn-secondary" onclick="toggleQuickReplies()">{escape_html(quick_reply_button_label)}</button>
            <div id="quickRepliesMenu" class="cc-dropdown">{quick_reply_buttons_html}</div>
          </div>
          <div class="cc-toolbar-actions">
            <form method="post" action="/inbox/{escape_html(chat_key)}/mode?p={safe_qs_value(p)}&lang={escape_html(lang)}">
              <button class="cc-btn cc-btn-secondary" type="submit">{escape_html(mode_prefix)}: {escape_html(current_mode)}</button>
            </form>
            <form method="post" action="/inbox/{escape_html(chat_key)}/status">
              <input type="hidden" name="p" value="{safe_qs_value(p)}">
              <input type="hidden" name="lang" value="{escape_html(lang)}">
              <select class="cc-select" name="status">{status_options_html}</select>
              <button class="cc-btn cc-btn-secondary" type="submit">OK</button>
            </form>
          </div>
        </div>
        <form method="post" action="/inbox/{escape_html(chat_key)}/send" class="cc-compose-form">
          <input type="hidden" name="p" value="{safe_qs_value(p)}">
          <input type="hidden" name="lang" value="{escape_html(lang)}">
          <div id="attachmentActions" class="cc-attachment-bar"></div>
          <div class="cc-composer-grid">
            <textarea class="cc-textarea" id="replyText" name="text" placeholder="{escape_html(composer_placeholder)}"></textarea>
            <button class="cc-btn cc-btn-primary" type="submit">{escape_html(send_label)}</button>
          </div>
        </form>
        <section class="cc-upload" id="uploadCard">
          <div class="cc-field">
            <label>{escape_html(upload_label)}</label>
            <div class="cc-upload-drop" id="dropZone">
              <input id="fileInput" type="file" hidden>
              <div class="cc-upload-copy">
                <strong>{escape_html(upload_hint)}</strong>
                <small>{escape_html(upload_hint_small)}</small>
              </div>
            </div>
          </div>
          <div class="cc-upload-progress" id="uploadProgress"><span id="uploadProgressBar"></span></div>
          <div class="cc-upload-status" id="uploadStatus"></div>
          <button class="cc-btn cc-btn-secondary" id="uploadSendBtn" type="button" disabled>{escape_html(upload_button_label)}</button>
        </section>
      </div>
    </section>
    """


def render_deal_form_panel(
    *,
    chat_key: str,
    p: Optional[str],
    lang: str,
    fields: List[Dict[str, str]],
    qualification_summary: str,
    notes: str,
    panel_title: str,
    panel_subtitle: str,
    section_title: str,
    qualification_label: str,
    notes_label: str,
    save_label: str,
    open_analytics_label: str,
    insight_html: str = "",
    action_rows_html: str = "",
    details_title: str = "",
    detail_rows_html: str = "",
) -> str:
    next_actions_html = """
      <div class="cc-subsection">
        <div class="cc-subsection-head">Next action</div>
        <div class="cc-next-actions">
          <button class="cc-btn cc-btn-secondary" type="button" onclick="document.getElementById('replyText') && (document.getElementById('replyText').value='Send pricing details', document.getElementById('replyText').focus())">Send pricing</button>
          <button class="cc-btn cc-btn-secondary" type="button" onclick="document.getElementById('replyText') && (document.getElementById('replyText').value='Let us book a call', document.getElementById('replyText').focus())">Book call</button>
          <button class="cc-btn cc-btn-secondary" type="button" onclick="document.getElementById('replyText') && (document.getElementById('replyText').value='Following up on this', document.getElementById('replyText').focus())">Follow up</button>
        </div>
      </div>
    """
    field_html = "".join(
        f"""
        <div class="cc-field">
          <label>{escape_html(field["label"])}</label>
          <input class="cc-input" type="text" name="{escape_html(field["name"])}" value="{escape_html(field["value"])}">
        </div>
        """
        for field in fields
    )
    return f"""
    <aside class="cc-panel cc-dossier-panel">
      <div class="cc-panel-head">
        <div class="cc-panel-title">
          <h2>{escape_html(panel_title)}</h2>
          <span>{escape_html(panel_subtitle)}</span>
        </div>
      </div>
      <div class="cc-side-scroll">
        <form class="cc-dossier-form" method="post" action="/inbox/{escape_html(chat_key)}/context">
          <input type="hidden" name="p" value="{safe_qs_value(p)}">
          <input type="hidden" name="lang" value="{escape_html(lang)}">
          {insight_html}
          {next_actions_html}
          <div class="cc-subsection">
            <div class="cc-subsection-head">{escape_html(section_title)}</div>
            <div class="cc-side-grid">{action_rows_html}</div>
          </div>
          <div class="cc-subsection">
            <div class="cc-subsection-head">{escape_html(details_title)}</div>
            <div class="cc-side-grid">{detail_rows_html}</div>
          </div>
          <div class="cc-panel-title"><h2>{escape_html(section_title)}</h2></div>
          <div class="cc-form-grid">{field_html}</div>
          <div class="cc-field">
            <label>{escape_html(qualification_label)}</label>
            <textarea class="cc-textarea" name="qualification_summary">{escape_html(qualification_summary)}</textarea>
          </div>
          <div class="cc-field">
            <label>{escape_html(notes_label)}</label>
            <textarea class="cc-textarea" name="notes">{escape_html(notes)}</textarea>
          </div>
          <div class="cc-side-actions">
            <button class="cc-btn cc-btn-primary" type="submit">{escape_html(save_label)}</button>
            <a class="cc-btn cc-btn-secondary" href="/inbox/analytics?p={safe_qs_value(p)}&lang={escape_html(lang)}">{escape_html(open_analytics_label)}</a>
          </div>
        </form>
      </div>
    </aside>
    """


def render_clients_grid(cards_html: str) -> str:
    return f'<section class="cc-clients-registry">{cards_html}</section>'


def render_pipeline_board(columns: List[Dict[str, Any]], open_label: str) -> str:
    column_html = []
    for column in columns:
        cards = "".join(render_client_card(card, open_label) for card in column.get("cards", []))
        if not cards:
            cards = '<div class="cc-chat-sub">No leads</div>'
        column_html.append(
            f"""
            <section class="cc-pipeline-column">
              <div class="cc-pipeline-head">
                <span>{escape_html(column["label"])}</span>
                <strong>{escape_html(str(len(column.get("cards", []))))}</strong>
              </div>
              {cards}
            </section>
            """
        )
    return f'<section class="cc-pipeline-board">{"".join(column_html)}</section>'


def render_client_card(item: Dict[str, Any], open_label: str) -> str:
    rows = "".join(
        f'<div class="cc-side-row"><span>{escape_html(row["label"])}</span><strong>{escape_html(row["value"])}</strong></div>'
        for row in item.get("rows", [])
    )
    return f"""
    <article class="cc-client-card">
      <div class="cc-client-card-head">
        <div>
          <div class="cc-chat-title">{escape_html(item["title"])}</div>
          <div class="cc-chat-sub">{escape_html(item["subtitle"])}</div>
          <div class="cc-chat-row"><span class="cc-badge is-source">{escape_html(item.get("source_label", ""))}</span><span class="cc-badge">{escape_html(item.get("status_label", ""))}</span><span class="cc-chat-time">{escape_html(item.get("relative_time", ""))}</span></div>
        </div>
        <a class="cc-btn cc-btn-secondary" href="{escape_html(item['href'])}">{escape_html(open_label)}</a>
      </div>
      <div class="cc-client-grid">{rows}</div>
    </article>
    """


def render_chart_panel(title: str, subtitle: str, body_html: str) -> str:
    return (
        f'<section class="cc-chart-panel"><div class="cc-panel-title"><h2>{escape_html(title)}</h2>'
        f'<span>{escape_html(subtitle)}</span></div>{body_html}</section>'
    )


def render_attachment_error_page(
    *,
    chat_key: str,
    p: Optional[str],
    lang: str,
    user_message: str,
    raw_error: str,
) -> str:
    copy = get_inbox_copy(lang)
    shell = {
        "title": copy["error_send_title"],
        "lang": lang,
        "p": p,
        "nav": "inbox",
        "heading_title": copy["error_send_title"],
        "heading_subtitle": user_message,
        "include_charts": False,
        "page_data": {"lang": lang, "p": p or "", "chat_key": chat_key},
        "copy": copy,
        "nav_items": [
            {"key": "inbox", "href": "/inbox", "label": copy["nav_inbox"], "icon": "◻"},
            {"key": "analytics", "href": "/inbox/analytics", "label": copy["nav_analytics"], "icon": "◫"},
            {"key": "clients", "href": "/inbox/clients", "label": copy["nav_clients"], "icon": "◎"},
            {"key": "forecast", "href": "/inbox/forecast", "label": copy["nav_forecast"], "icon": "◬"},
        ],
    }
    back_url = f"/inbox/{escape_html(chat_key)}?p={safe_qs_value(p)}&lang={escape_html(lang)}"
    body = f"""
    <section class="cc-workspace cc-workspace-single">
      <section class="cc-panel cc-error-panel">
        <div class="cc-panel-head">
          <div class="cc-panel-title">
            <h2>{escape_html(copy["error_send_title"])}</h2>
            <span>{escape_html(user_message)}</span>
          </div>
        </div>
        <div class="cc-error-grid">
          {render_side_card(copy["error_common_fixes"], '<div class="cc-side-grid">' + render_side_rows([
              {"label": "1", "value": copy["error_fix_1"]},
              {"label": "2", "value": copy["error_fix_2"]},
              {"label": "3", "value": copy["error_fix_3"]},
              {"label": "4", "value": copy["error_fix_4"]},
          ]) + '</div>')}
          {render_side_card(copy["error_tech_details"], f'<div class="cc-message is-system cc-error-message"><div class="cc-message-body">{escape_html(raw_error)}</div></div><div class="cc-side-actions"><a class="cc-btn cc-btn-primary" href="{back_url}">{escape_html(copy["error_back"])}</a></div>')}
        </div>
      </section>
    </section>
    """
    return render_shell(shell=shell, body=body)


def render_missing_chat_page(*, p: Optional[str], lang: str) -> str:
    copy = get_inbox_copy(lang)
    shell = {
        "title": copy["error_chat_not_found_title"],
        "lang": lang,
        "p": p,
        "nav": "inbox",
        "heading_title": copy["error_chat_not_found_title"],
        "heading_subtitle": copy["error_chat_not_found_text"],
        "include_charts": False,
        "page_data": {"lang": lang, "p": p or ""},
        "copy": copy,
        "nav_items": [
            {"key": "inbox", "href": "/inbox", "label": copy["nav_inbox"], "icon": "◻"},
            {"key": "analytics", "href": "/inbox/analytics", "label": copy["nav_analytics"], "icon": "◫"},
            {"key": "clients", "href": "/inbox/clients", "label": copy["nav_clients"], "icon": "◎"},
            {"key": "forecast", "href": "/inbox/forecast", "label": copy["nav_forecast"], "icon": "◬"},
        ],
    }
    body = f"""
    <section class="cc-workspace cc-workspace-single">
      <section class="cc-panel cc-error-panel">
        <div class="cc-empty-state">
          <div>
            <h3>{escape_html(copy["error_chat_not_found_title"])}</h3>
            <p>{escape_html(copy["error_chat_not_found_text"])}</p>
            <div class="cc-side-actions cc-side-actions-center">
              <a class="cc-btn cc-btn-primary" href="/inbox?p={safe_qs_value(p)}&lang={escape_html(lang)}">{escape_html(copy["error_back_inbox"])}</a>
            </div>
          </div>
        </div>
      </section>
    </section>
    """
    return render_shell(shell=shell, body=body)


def render_inbox_dashboard_page(model: Dict[str, Any]) -> str:
    copy = model["copy"]
    filters = model["filters"]
    cards_html = "".join(render_chat_card(card) for card in model["queue_panel"]["cards"])
    empty = model["queue_panel"]["empty"]
    empty_html = f'<div class="cc-empty-state"><div><h3>{escape_html(empty["title"])}</h3><p>{escape_html(empty["text"])}</p></div></div>'
    if not cards_html:
        cards_html = empty_html
    source_tabs_html = render_source_tabs(model["queue_panel"].get("source_tabs", []))
    chips_html = render_queue_tabs(model["queue_panel"].get("tabs", []))
    search_html = render_inbox_search_form(
        action="/inbox",
        p=model["shell"]["p"],
        lang=model["shell"]["lang"],
        q=filters["q"],
        labels=filters["labels"],
    )
    body = (
        render_kpis(model["kpis"])
        + f'<section class="cc-inbox-cockpit" data-radar-tabs="1" data-default-tab="{escape_html(model["queue_panel"].get("default_tab", "all"))}">'
        + render_inbox_control_bar(source_tabs_html=source_tabs_html, chips_html=chips_html, search_html=search_html)
        + '<section class="cc-workspace">'
        + render_chat_list_panel(
            title=model["queue_panel"]["title"],
            subtitle=model["queue_panel"]["subtitle"],
            filters_html="",
            source_tabs_html="",
            tabs_html="",
            default_tab=model["queue_panel"].get("default_tab", "all"),
            empty_html=empty_html,
            cards_html=cards_html,
            radar=False,
        )
        + render_empty_panel(model["center_empty"]["title"], model["center_empty"]["text"], "cc-conversation")
        + render_deal_summary_panel(
            copy["deal_panel_title"],
            copy["deal_panel_subtitle"],
            render_qualification_insight_card(
                model["right_panel"]["insight"]["label"],
                model["right_panel"]["insight"]["value"],
            )
            + render_side_card(copy["section_deal"], f'<div class="cc-side-grid">{render_side_rows(model["right_panel"]["action_rows"])}</div>')
            + render_side_card(model["right_panel"]["details_title"], f'<div class="cc-side-grid">{render_side_rows(model["right_panel"]["detail_rows"])}</div>')
            + "".join(
                render_side_card(card["title"], f'<div class="cc-side-grid">{render_side_rows(card["rows"])}</div>')
                for card in model["right_panel"]["cards"]
            ),
        )
        + "</section></section>"
    )
    return render_shell(shell=model["shell"], body=body)


def render_analytics_page(model: Dict[str, Any]) -> str:
    copy = model["copy"]
    filters = model["filters"]
    funnel_html = "".join(
        f'<div class="cc-funnel-step"><div>{escape_html(item["label"])}</div><strong>{escape_html(item["value"])}</strong></div>'
        for item in model["funnel"]
    )
    top_cities_html = f'<div class="cc-side-grid">{render_side_rows(model["top_cities"])}</div>'
    top_products_html = f'<div class="cc-side-grid">{render_side_rows(model.get("top_products", []))}</div>'
    body = (
        render_filter_form(
            action="/inbox/analytics",
            p=model["shell"]["p"],
            lang=model["shell"]["lang"],
            q=filters["q"],
            status_options_html=render_option_items(filters["status_options"]),
            source_options_html=render_option_items(filters["source_options"]),
            risk_options_html=render_option_items(filters["risk_options"]),
            unread_selected=filters["unread_selected"],
            date_from=filters["date_from"],
            date_to=filters["date_to"],
            labels=filters["labels"],
            reset_href=f'/inbox/analytics?p={safe_qs_value(model["shell"]["p"])}&lang={escape_html(model["shell"]["lang"])}',
        )
        + render_kpis(model["kpis"])
        + '<section class="cc-analytics-grid cc-analytics-grid-primary">'
        + render_chart_panel(copy["panel_pipeline_stages"], copy["panel_pipeline_stages_sub"], '<canvas id="statusChart" height="220"></canvas>')
        + render_chart_panel(copy["panel_pipeline_funnel"], copy["panel_pipeline_funnel_sub"], f'<div class="cc-funnel">{funnel_html}</div>')
        + "</section>"
        + '<section class="cc-analytics-grid">'
        + render_chart_panel(copy["panel_sources_handoff"], copy["panel_sources_handoff_sub"], '<canvas id="sourceChart" height="220"></canvas>')
        + render_chart_panel(copy["panel_geo"], copy["panel_geo_sub"], top_cities_html)
        + render_chart_panel(copy["panel_top_products"], copy["panel_top_products_sub"], top_products_html)
        + "</section>"
        + render_chart_panel(copy["panel_demand"], copy["panel_demand_sub"], '<canvas id="dayChart" height="140"></canvas>')
    )
    return render_shell(shell=model["shell"], body=body)


def render_forecast_page(model: Dict[str, Any]) -> str:
    copy = model["copy"]
    filters = model["filters"]
    table = model["table"]
    recommendation = model["recommendation"]
    economics = model["economics"]

    source_options_html = "".join(
        f'<option value="{escape_html(item["value"])}"{" selected" if item.get("selected") else ""}>{escape_html(item["label"])}</option>'
        for item in filters["source_options"]
    )
    inputs_html = f"""
    <section class="cc-panel">
      <div class="cc-panel-head">
        <div class="cc-panel-title">
          <h2>{escape_html(copy["forecast_inputs_title"])}</h2>
          <span>{escape_html(copy["forecast_inputs_subtitle"])}</span>
        </div>
      </div>
      <form method="get" action="/inbox/forecast" class="cc-dossier-form">
        <input type="hidden" name="p" value="{safe_qs_value(model["shell"]["p"])}">
        <input type="hidden" name="lang" value="{escape_html(model["shell"]["lang"])}">
        <div class="cc-form-grid">
          <div class="cc-field">
            <label>{escape_html(copy["forecast_source"])}</label>
            <select class="cc-select" name="source">{source_options_html}</select>
          </div>
          <div class="cc-field">
            <label>{escape_html(copy["forecast_capacity_limit"])}</label>
            <input class="cc-input" type="number" step="0.01" min="0" name="daily_capacity_limit" value="{escape_html(filters['daily_capacity_limit'])}">
          </div>
          <div class="cc-field">
            <label>{escape_html(copy["forecast_current_budget"])}</label>
            <input class="cc-input" type="number" step="0.01" min="0" name="current_budget" value="{escape_html(filters['current_budget'])}">
          </div>
          <div class="cc-field">
            <label>{escape_html(copy["forecast_planned_budget"])}</label>
            <input class="cc-input" type="number" step="0.01" min="0" name="planned_budget" value="{escape_html(filters['planned_budget'])}">
          </div>
          <div class="cc-field">
            <label>{escape_html(copy["forecast_deterioration"])}</label>
            <input class="cc-input" type="number" step="0.01" min="0" name="deterioration_pct" value="{escape_html(filters['deterioration_pct'])}">
          </div>
        </div>
        <div class="cc-form-actions">
          <button class="cc-btn cc-btn-primary" type="submit">{escape_html(copy["forecast_apply"])}</button>
          <a class="cc-btn cc-btn-secondary" href="/inbox/forecast?p={safe_qs_value(model["shell"]["p"])}&lang={escape_html(model["shell"]["lang"])}">{escape_html(copy["forecast_reset"])}</a>
        </div>
      </form>
    </section>
    """

    table_head = "".join(f"<th>{escape_html(item)}</th>" for item in table["columns"])
    table_rows = "".join(
        f"""
        <tr>
          <td>{escape_html(row["weekday"])}</td>
          <td>{escape_html(row["baseline_chats"])}</td>
          <td>{escape_html(row["qual_rate"])}</td>
          <td>{escape_html(row["paid_rate"])}</td>
          <td>{escape_html(row["projected_chats"])}</td>
          <td>{escape_html(row["projected_qualified"])}</td>
          <td>{escape_html(row["projected_paid"])}</td>
          <td>{escape_html(row["projected_revenue"])}</td>
          <td>{render_badge({"label": row["capacity"], "tone": row["capacity_tone"]})}</td>
          <td>{render_badge({"label": row["confidence"], "tone": row["confidence_tone"]})}</td>
        </tr>
        """
        for row in table["rows"]
    )

    warning_items = recommendation["warnings"] or [copy["forecast_no_warnings"]]
    warning_html = "".join(
        f'<div class="cc-note{" is-warning" if recommendation["warnings"] else " is-success"}">{escape_html(item)}</div>'
        for item in warning_items
    )
    recommendation_points_html = "".join(f'<div class="cc-note">{escape_html(item)}</div>' for item in recommendation["points"])
    recommendation_meta = (
        '<div class="cc-mini-grid">'
        f'<div class="cc-mini-card"><small>{escape_html(recommendation["best_days_label"])}</small><strong>{escape_html(recommendation["best_days"])}</strong></div>'
        f'<div class="cc-mini-card"><small>{escape_html(recommendation["weak_days_label"])}</small><strong>{escape_html(recommendation["weak_days"])}</strong></div>'
        f'<div class="cc-mini-card"><small>{escape_html(recommendation["sparse_days_label"])}</small><strong>{escape_html(recommendation["sparse_days"])}</strong></div>'
        "</div>"
    )
    economics_html = f'<div class="cc-side-grid">{render_side_rows(economics["rows"], copy["forecast_none"])}</div>'

    chart_script = """
    <script>
    (function () {{
      const dataEl = document.getElementById("cc-page-data");
      if (!dataEl || !window.Chart) return;
      let pageData = {{}};
      try {{ pageData = JSON.parse(dataEl.textContent || "{{}}"); }} catch (_) {{ pageData = {{}}; }}
      const forecast = pageData.forecast || {{}};
      const labels = forecast.weekday_labels || [];
      const baseline = forecast.baseline_chats || [];
      const projected = forecast.projected_chats || [];
      const paid = forecast.projected_paid || [];
      const volumeNode = document.getElementById("forecastVolumeChart");
      if (volumeNode) {{
        new Chart(volumeNode, {{
          type: "bar",
          data: {{
            labels: labels,
            datasets: [
              {{ label: {baseline_label}, data: baseline, backgroundColor: "#cbd5e1", borderRadius: 8 }},
              {{ label: {projected_label}, data: projected, backgroundColor: "#0f172a", borderRadius: 8 }}
            ]
          }},
          options: {{ responsive: true, plugins: {{ legend: {{ position: "bottom" }} }}, scales: {{ y: {{ beginAtZero: true }} }} }}
        }});
      }}
      const paidNode = document.getElementById("forecastPaidChart");
      if (paidNode) {{
        new Chart(paidNode, {{
          type: "line",
          data: {{
            labels: labels,
            datasets: [{{
              label: {paid_label},
              data: paid,
              borderColor: "#1d4ed8",
              backgroundColor: "rgba(29,78,216,0.12)",
              fill: true,
              tension: 0.28
            }}]
          }},
          options: {{ responsive: true, plugins: {{ legend: {{ position: "bottom" }} }}, scales: {{ y: {{ beginAtZero: true }} }} }}
        }});
      }}
    }})();
    </script>
    """.format(
        baseline_label=json.dumps(copy["forecast_col_baseline_chats"]),
        projected_label=json.dumps(copy["forecast_col_projected_chats"]),
        paid_label=json.dumps(copy["forecast_col_projected_paid"]),
    )

    body = (
        render_kpis(model["kpis"])
        + '<section class="cc-forecast-grid">'
        + '<div class="cc-stack">'
        + inputs_html
        + render_chart_panel(
            table["title"],
            table["subtitle"],
            f'<div class="cc-table-wrap"><table class="cc-table"><thead><tr>{table_head}</tr></thead><tbody>{table_rows}</tbody></table></div>',
        )
        + render_chart_panel(
            model["charts"]["volume_title"],
            model["charts"]["volume_subtitle"],
            '<canvas id="forecastVolumeChart" height="200"></canvas>',
        )
        + "</div>"
        + '<div class="cc-stack">'
        + render_side_card(
            recommendation["title"],
            f'<h3 class="cc-forecast-headline">{escape_html(recommendation["headline"])}</h3><div class="cc-note-list">{recommendation_points_html}</div>{recommendation_meta}',
            recommendation["subtitle"],
        )
        + render_side_card(recommendation["warning_title"], f'<div class="cc-note-list">{warning_html}</div>')
        + render_side_card(economics["title"], economics_html, economics["subtitle"])
        + render_chart_panel(
            model["charts"]["paid_title"],
            model["charts"]["paid_subtitle"],
            '<canvas id="forecastPaidChart" height="200"></canvas>',
        )
        + "</div>"
        + "</section>"
        + chart_script
    )
    return render_shell(shell=model["shell"], body=body)


def render_clients_page(model: Dict[str, Any]) -> str:
    copy = model.get("copy") or model["shell"]["copy"]
    if model.get("pipeline"):
        cards_html = render_pipeline_board(model["pipeline"], copy["btn_open_client"])
    else:
        cards_html = "".join(render_client_card(card, copy["btn_open_client"]) for card in model["cards"])
    if not model.get("cards"):
        cards_html = f'<div class="cc-empty-state"><div><h3>{escape_html(model["empty"]["title"])}</h3></div></div>'
    return render_shell(shell=model["shell"], body=render_clients_grid(cards_html))


def render_chat_page(model: Dict[str, Any]) -> str:
    conversation = model["conversation"]
    copy = model["copy"]
    messages_html = "".join(render_message_article(item) for item in conversation["messages"])
    if not messages_html:
        empty = conversation["messages_empty"]
        messages_html = f'<div class="cc-empty-state"><div><h3>{escape_html(empty["title"])}</h3><p>{escape_html(empty["text"])}</p></div></div>'
    queue_cards = "".join(render_chat_card(card) for card in model["queue_panel"]["cards"])
    empty_html = f'<div class="cc-empty-state"><div><h3>{escape_html(copy["empty_filtered_text"])}</h3></div></div>'
    conversation_header = render_conversation_header(
        {
            "title": conversation["title"],
            "subtitle": conversation["subtitle"],
            "badges": conversation["badges"],
            "summary": conversation["summary"],
            "spotlight": conversation["spotlight"],
        }
    )
    source_tabs_html = render_source_tabs(model["queue_panel"].get("source_tabs", []))
    chips_html = render_queue_tabs(model["queue_panel"].get("tabs", []))
    body = (
        render_kpis(model["kpis"])
        + f'<section class="cc-inbox-cockpit" data-radar-tabs="1" data-default-tab="{escape_html(model["queue_panel"].get("default_tab", "all"))}">'
        + render_inbox_control_bar(source_tabs_html=source_tabs_html, chips_html=chips_html)
        + """
        <div class="cc-mobile-panel-nav" id="mobilePanelNav">
          <button class="cc-mobile-panel-btn is-active" type="button" data-mobile-target="chat">Chat</button>
          <button class="cc-mobile-panel-btn" type="button" data-mobile-target="list">Chats</button>
          <button class="cc-mobile-panel-btn" type="button" data-mobile-target="dossier">Dossier</button>
        </div>
        """
        + '<section class="cc-workspace" data-mobile-panels="1" data-mobile-default="chat" id="mobileWorkspace">'
        + render_chat_list_panel(
            title=model["queue_panel"]["title"],
            subtitle=model["queue_panel"]["subtitle"],
            cards_html=queue_cards,
            source_tabs_html="",
            tabs_html="",
            default_tab=model["queue_panel"].get("default_tab", "all"),
            empty_html=empty_html,
            radar=False,
        )
        + render_conversation_panel(
            header_html=conversation_header,
            messages_html=messages_html,
            quick_reply_button_label=copy["quick_replies_label"],
            quick_reply_buttons_html=render_quick_reply_buttons(conversation["quick_replies"]),
            chat_key=model["shell"]["page_data"]["chat_key"],
            p=model["shell"]["p"],
            lang=model["shell"]["lang"],
            current_mode=conversation["current_mode"],
            status_options_html=render_option_items(conversation["status_options"]),
            send_label=conversation["send_label"],
            mode_prefix=copy["mode_prefix"],
            composer_placeholder=copy["composer_placeholder"],
            upload_label=copy["upload_label"],
            upload_hint=copy["upload_hint"],
            upload_hint_small=copy["upload_hint_small"],
            upload_button_label=copy["btn_send_to_whatsapp"],
        )
        + render_deal_form_panel(
            chat_key=model["shell"]["page_data"]["chat_key"],
            p=model["shell"]["p"],
            lang=model["shell"]["lang"],
            fields=model["deal_form"]["fields"],
            qualification_summary=model["deal_form"]["qualification_summary"],
            notes=model["deal_form"]["notes"],
            panel_title=copy["deal_panel_title"],
            panel_subtitle=copy["deal_panel_full_subtitle"],
            section_title=copy["section_deal"],
            qualification_label=copy["field_qualification_summary"],
            notes_label=copy["field_internal_notes"],
            save_label=copy["btn_save_deal"],
            open_analytics_label=copy["btn_open_analytics"],
            insight_html=render_qualification_insight_card(
                model["deal_form"]["insight"]["label"],
                model["deal_form"]["insight"]["value"],
            ),
            action_rows_html=render_side_rows(model["deal_form"]["action_rows"]),
            details_title=model["deal_form"]["details_title"],
            detail_rows_html=render_side_rows(model["deal_form"]["detail_rows"]),
        )
        + "</section></section>"
    )
    return render_shell(shell=model["shell"], body=body)
