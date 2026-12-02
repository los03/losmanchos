"""LOS_PROVIDER=local DeepSeek'e düşmeden LocalClient kullanır."""
from unittest.mock import patch, MagicMock


def test_make_client_local_uses_local_client():
    from agent.client import make_client
    from agent.local_client import LocalClient

    fake = MagicMock(spec=LocalClient)
    fake.healthy.return_value = True
    with patch("agent.local_client.LocalClient", return_value=fake):
        c = make_client("local")
    assert c is fake
    fake.healthy.assert_called()


def test_make_client_local_unhealthy_raises():
    from agent.local_client import LocalModelError
    from agent.client import make_client
    from agent.local_client import LocalClient

    fake = MagicMock(spec=LocalClient)
    fake.healthy.return_value = False
    with patch("agent.local_client.LocalClient", return_value=fake):
        try:
            make_client("local")
            assert False, "expected LocalModelError"
        except LocalModelError:
            pass
