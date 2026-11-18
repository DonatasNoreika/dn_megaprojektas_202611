from django import template

register = template.Library()


@register.filter
def filesize_lt(num):
    """Baitai -> „12,3 MB“."""
    num = float(num or 0)
    for unit in ("B", "KB", "MB", "GB"):
        if num < 1024 or unit == "GB":
            text = f"{num:.0f}" if unit == "B" else f"{num:.1f}"
            return f"{text.replace('.', ',')} {unit}"
        num /= 1024
