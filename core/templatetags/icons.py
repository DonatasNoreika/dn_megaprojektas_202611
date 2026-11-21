"""Ikonos: {% icon "vardas" %}

Klasikinėje temoje rodomas emoji, „Modernioje“ – Bootstrap Icons arba
mūsų pačių SVG (instrumentams, kurių Bootstrap Icons neturi).
Žymė registruota kaip builtin (config/settings.py), {% load %} nereikia.
"""
from django import template
from django.utils.html import format_html, mark_safe

register = template.Library()

# vardas: (emoji, Bootstrap Icons klasė arba "svg:<vardas>")
ICONS = {
    # bendri
    "brand": ("🧩", "bi-grid-1x2-fill"),
    "modules": ("⚙️", "bi-grid-3x3-gap-fill"),
    "database": ("💾", "bi-database-fill"),
    "palette": ("🎨", "bi-palette-fill"),
    "admin": ("🛠️", "bi-shield-lock-fill"),
    "logout": ("🚪", "bi-box-arrow-right"),
    "user": ("👤", "bi-person-circle"),
    "check": ("✓", "bi-check-lg"),
    "moon": ("🌙", "bi-moon-stars-fill"),
    "sun": ("☀️", "bi-sun-fill"),
    "plus": ("＋", "bi-plus-lg"),
    "edit": ("✏️", "bi-pencil-square"),
    "trash": ("🗑️", "bi-trash3"),
    "up": ("↑", "bi-arrow-up"),
    "down": ("↓", "bi-arrow-down"),
    "reorder": ("↕", "bi-arrow-down-up"),
    "grip": ("⠿", "bi-grip-vertical"),
    "arrow-right": ("→", "bi-arrow-right"),
    "download": ("⬇️", "bi-cloud-arrow-down-fill"),
    "upload": ("⬆️", "bi-cloud-arrow-up-fill"),
    "print": ("🖨️", "bi-printer"),
    "x": ("✕", "bi-x-lg"),
    "eye": ("👁️", "bi-eye"),
    "party": ("🎉", "bi-stars"),
    "empty": ("📭", "bi-inbox"),
    "calendar": ("📅", "bi-calendar-event"),
    "calendar-week": ("🗓️", "bi-calendar-week"),
    "list": ("📋", "bi-list-check"),
    "done": ("✔️", "bi-check2-circle"),
    "clock": ("⏱", "bi-stopwatch"),
    "history": ("🕘", "bi-clock-history"),
    "view-grid": ("▦", "bi-grid-3x2-gap-fill"),
    "view-list": ("☰", "bi-list-ul"),
    "chevron": ("›", "bi-chevron-right"),
    # moduliai
    "inventory": ("📦", "bi-box-seam-fill"),
    "todo": ("✅", "bi-check2-square"),
    "bands": ("🎸", "svg:guitar"),
    "storyteller": ("📖", "bi-book-half"),
    # inventorius
    "box": ("📦", "bi-box-seam"),
    "pin": ("📍", "bi-geo-alt-fill"),
    "inside": ("⤷", "bi-arrow-return-right"),
    "children": ("🗂️", "bi-diagram-3"),
    "transfer": ("🔁", "bi-arrow-left-right"),
    "incoming": ("📥", "bi-box-arrow-in-down"),
    "outgoing": ("📤", "bi-send"),
    # muzika
    "guitar": ("🎸", "svg:guitar"),
    "note": ("🎵", "bi-music-note-beamed"),
    "notes": ("🎶", "bi-music-note-list"),
    "disc": ("💿", "bi-disc-fill"),
    "mic": ("🎤", "bi-mic-fill"),
    "play": ("▶", "bi-play-fill"),
    "lyrics": ("📝", "bi-file-earmark-text"),
    "setlist": ("📋", "bi-music-note-list"),
    # kas pradeda dainą (Song.starts_with)
    "drums": ("🥁", "svg:drums"),
    "bass": ("🎸", "svg:bass"),
    "synth": ("🎹", "svg:synth"),
    "vocals": ("🎤", "bi-mic-fill"),
    "all": ("👥", "bi-people-fill"),
    "other": ("🎵", "bi-music-note-beamed"),
}

# Savos (originalios) linijinės SVG ikonos, 24×24, spalva = currentColor
_SVG = {
    "guitar": (
        '<path d="M13.2 10.8 20 4"/>'
        '<path d="m18.6 2.6 2.8 2.8"/>'
        '<path d="M10.6 10.2c-1.6-1.3-4-1.1-5.2.4-.8 1-.8 2.3-.1 3.2-1.4.7-2.1 2.4-1.4 3.9.8 1.8 3 2.6 4.8 1.7'
        ' 1.1-.5 1.8-1.5 2-2.6 1 .5 2.3.3 3.1-.6 1.3-1.4 1.1-3.6-.4-4.8l-2.8-1.2z"/>'
        '<circle cx="8.6" cy="15.4" r="1.3"/>'
        '<path d="m6.6 18.6 1.2-1.2"/>'
    ),
    "bass": (
        '<path d="M12.4 11.6 21 3"/>'
        '<path d="m19.4 1.6 3 3"/>'
        '<path d="M10.4 10.6c-1.4-1.2-3.6-1-4.7.5-.6.9-.7 2-.2 2.9-1.5.9-2 2.8-1.1 4.3 1 1.6 3.1 2.1 4.7 1.1'
        ' .9-.6 1.5-1.5 1.6-2.5 1 .3 2.1 0 2.8-.8 1.1-1.3.9-3.3-.5-4.4z"/>'
        '<path d="m7.2 15.9 1.7-1.7M8.4 17.1l1.7-1.7"/>'
    ),
    "drums": (
        '<ellipse cx="12" cy="10" rx="8" ry="3"/>'
        '<path d="M4 10v6c0 1.7 3.6 3 8 3s8-1.3 8-3v-6"/>'
        '<path d="M7 12.7v5.6M12 13v6M17 12.7v5.6"/>'
        '<path d="m9 2 3 6M18.5 3 13 8"/>'
    ),
    "synth": (
        '<rect x="2" y="5" width="20" height="14" rx="2.5"/>'
        '<path d="M2 11h20"/>'
        '<path d="M6.5 11v8M11 11v8M15.5 11v8"/>'
        '<path d="M5.5 8h.01M8.5 8h.01M13 8h5"/>'
    ),
}


def _svg(name):
    return mark_safe(
        '<svg class="app-svg-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" '
        'stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">'
        f"{_SVG[name]}</svg>"
    )


@register.simple_tag(takes_context=True)
def icon(context, name, css=""):
    emoji, modern = ICONS.get(name, ("", ""))
    if context.get("ui_style") != "modern":
        return emoji
    if modern.startswith("svg:"):
        return _svg(modern[4:])
    return format_html('<i class="bi {} {}" aria-hidden="true"></i>', modern, css)
