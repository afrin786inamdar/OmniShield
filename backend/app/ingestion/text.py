import unicodedata


def normalize(text: str) -> str:
    """Unicode NFC + uniform newlines (FR-5). All offsets refer to this output."""
    return unicodedata.normalize("NFC", text.replace("\r\n", "\n").replace("\r", "\n"))
