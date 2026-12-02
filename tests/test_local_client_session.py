"""LocalClient DeepSeekClient yuzeyi (session)."""
from agent.local_client import LocalClient


def test_local_client_session_surface():
    lc = LocalClient(base_url="http://127.0.0.1:9")
    assert lc.session_id == "local"
    assert lc.create_session() == "local"
