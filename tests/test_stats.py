"""tools/stats birim testleri: kullanım istatistikleri."""
import pytest
from tools.stats import Stats


@pytest.fixture
def st(tmp_path, monkeypatch):
    import config
    monkeypatch.setattr(config.CONFIG, "state_dir", tmp_path)
    return Stats()


def test_inc(st):
    st.inc("messages")
    st.inc("messages", 2)
    assert st.data["messages"] == 3


def test_record_command_ilk_token(st):
    st.record_command("nmap -sV hedef")
    st.record_command("nmap -p 80 x")
    st.record_command("ls -la")
    assert st.data["commands"] == 3
    assert st.data["commands_count"]["nmap"] == 2 and st.data["commands_count"]["ls"] == 1


def test_summary_basari_orani(st):
    st.inc("tasks", 4); st.inc("completed", 3)
    s = st.summary()
    assert s["tasks"] == 4 and s["completed"] == 3 and s["success_rate"] == 75.0
    assert s["uptime_sec"] >= 0


def test_summary_top_commands(st):
    for _ in range(3):
        st.record_command("git status")
    st.record_command("ls")
    top = dict(st.summary()["top_commands"])
    assert top["git"] == 3 and top["ls"] == 1


def test_kalicilik(st, tmp_path):
    st.inc("tokens", 500)
    s2 = Stats()
    assert s2.data["tokens"] == 500
