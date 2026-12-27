"""HTML de la cabecera, el perfil y la selección. Todo dato externo se escapa."""
from html import escape
from urllib.parse import quote

from .api import MAX_IMAGES, SITE
from .i18n import t


def _badge(text, kind=""):
    return f'<span class="cp-badge {kind}">{escape(str(text))}</span>'


def _number(value, partial=False):
    if value is None:
        return "—"
    for limit, suffix in ((1_000_000, "M"), (1_000, "k")):
        if value >= limit:
            text = f"{value / limit:.1f}".rstrip("0").rstrip(".") + suffix
            break
    else:
        text = str(value)
    return text + ("+" if partial else "")


def profile_message(message, kind=""):
    """Tarjeta sin datos: cargando, sin API Key o error."""
    return (f'<div class="cp-profile cp-empty {kind}"><div class="cp-avatar">C</div>'
            f'<div class="cp-who">{escape(message)}</div></div>')


def profile_card(profile):
    username = str(profile["username"])
    initial = escape(username[:1].upper() or "?")
    avatar = profile.get("avatar")
    picture = f'<img src="{escape(avatar)}" alt="" referrerpolicy="no-referrer">' if avatar else ""
    tier = profile.get("tier") or "free"
    badges = [_badge(tier.capitalize(), "cp-tier" if tier != "free" else "")]
    status = profile.get("status") or "active"
    badges.append(_badge(t(f"status_{status}"), "cp-ok" if status == "active" else "cp-bad"))
    warnings = []
    if profile.get("onboarded") is False:
        warnings.append(t("not_onboarded"))
    if status == "muted":
        warnings.append(t("muted"))
    stats = "".join(
        f'<div class="cp-stat"><b>{_number(profile.get(key), profile.get("partial"))}</b>'
        f'<span>{escape(t("stat_" + key))}</span></div>'
        for key in ("models", "downloads", "likes"))
    note = "".join(f'<div class="cp-warning">{escape(text)}</div>' for text in warnings)
    return (
        f'<div class="cp-profile"><div class="cp-avatar">{initial}{picture}</div>'
        f'<div class="cp-who"><div class="cp-name">{escape(username)} {"".join(badges)}</div>'
        f'<a href="{SITE}/user/{quote(username)}" target="_blank" rel="noopener noreferrer">'
        f'{escape(t("view_profile"))} ↗</a><span class="cp-id">ID {escape(str(profile["id"]))}</span>'
        f'{note}</div><div class="cp-stats">{stats}</div></div>')


def step_title(number, key):
    return f'<div class="cp-step"><i>{number}</i>{escape(t(key))}</div>'


def selection_summary(names):
    """names: lista de (nombre de archivo, tiene metadatos)."""
    count = f'<b>{len(names)}/{MAX_IMAGES}</b>'
    if not names:
        return f'<div class="cp-selection">{count} {escape(t("none_selected"))}</div>'
    chips = "".join(
        f'<li class="{"" if has_data else "cp-nodata"}">{escape(name)}'
        f'{"" if has_data else escape(t("no_metadata"))}</li>'
        for name, has_data in names)
    over = " cp-over" if len(names) > MAX_IMAGES else ""
    return (f'<div class="cp-selection{over}">{count} {escape(t("selected_count"))}'
            f'<ol>{chips}</ol></div>')
