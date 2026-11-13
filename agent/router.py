CHAT_MODEL = "deepseek-chat"
REASONER_MODEL = "deepseek-reasoner"


def pick_model(task_type: str) -> str:
    return {
        "chat": CHAT_MODEL,
        "plan": REASONER_MODEL,
        "command": CHAT_MODEL,
        "debug": REASONER_MODEL,
        "reflect": REASONER_MODEL,
    }.get(task_type, CHAT_MODEL)
