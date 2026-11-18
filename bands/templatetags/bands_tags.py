from django import template

register = template.Library()


@register.filter
def mmss(seconds):
    """245 -> '4:05', 3725 -> '1:02:05', None -> ''"""
    if seconds in (None, ""):
        return ""
    seconds = int(seconds)
    h, rest = divmod(seconds, 3600)
    m, s = divmod(rest, 60)
    return f"{h}:{m:02d}:{s:02d}" if h else f"{m}:{s:02d}"
