from agent.router import pick_model


def test_router_chat():
    assert pick_model("chat") == "deepseek-chat"


def test_router_plan():
    assert pick_model("plan") == "deepseek-reasoner"
