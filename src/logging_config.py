import logging

_LEVELS = {
    "silent": logging.CRITICAL,
    "warning": logging.WARNING,
    "info": logging.INFO,
    "debug": logging.DEBUG,
}


class NoteIdFilter(logging.Filter):
    """Injects a default note_id="-" on log records that don't carry one.

    This allows the formatter to always include [%(note_id)s] without
    requiring every log call site to supply the field.
    """

    def filter(self, record: logging.LogRecord) -> bool:
        if not hasattr(record, "note_id"):
            record.note_id = "-"
        return True


def configure_logging(level_name: str) -> None:
    """
    Configure application logging.

    Args:
        level_name: One of "silent", "warning", "info", "debug".

    Raises:
        ValueError: If level_name is not a recognised level.
    """
    level = _LEVELS.get(level_name.lower())
    if level is None:
        valid = ", ".join(_LEVELS)
        raise ValueError(f"Invalid log level '{level_name}'. Must be one of: {valid}")

    logging.basicConfig(
        level=level,
        format="%(asctime)s %(levelname)-8s [%(note_id)s] %(name)s: %(message)s",
        datefmt="%Y-%m-%dT%H:%M:%S",
    )
    logging.getLogger("joplin_note_creator").setLevel(level)
    note_id_filter = NoteIdFilter()
    for handler in logging.getLogger().handlers:
        handler.addFilter(note_id_filter)
