# utils.py
class temp:
    U_NAME = None
    BANNED_USERS = set()
    BANNED_CHATS = set()


def get_size(size_bytes) -> str:
    size = float(max(0, int(size_bytes or 0)))
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if size < 1024.0 or unit == "TB":
            return f"{int(size)} {unit}" if unit == "B" else f"{size:.2f} {unit}"
        size /= 1024.0
    return "0 B"
