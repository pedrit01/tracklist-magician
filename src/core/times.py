"""
Cómo se escriben los minutos de una sesión.
"""


def format_time(seconds: int) -> str:
    """270 → "04:30"; a partir de una hora, 3720 → "1:02:00"."""
    minutes, rest = divmod(seconds, 60)
    hours, minutes = divmod(minutes, 60)
    return f"{hours}:{minutes:02}:{rest:02}" if hours else f"{minutes:02}:{rest:02}"
