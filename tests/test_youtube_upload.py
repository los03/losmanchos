import json
import pytest

from tools import youtube_upload as yt

INFO = (
    "I told my AI to open a browser and search by itself #Shorts\n\n"
    "Watch the message travel through the agent's real modules.\n\n"
    "Animated visualization of how an AI agent works.\n\n"
    "#AIagent #browserautomation #python #Shorts\n"
)


class R:
    def __init__(self, code=200, js=None, headers=None, text=""):
        self.status_code, self._js, self.headers, self.text = code, js or {}, headers or {}, text

    def json(self):
        return self._js

    def raise_for_status(self):
        if self.status_code >= 400:
            raise RuntimeError(self.status_code)


@pytest.fixture
def env(tmp_path, monkeypatch):
    st = tmp_path / "state"
    st.mkdir()
    (st / "yt_client.json").write_text(json.dumps({"client_id": "c", "client_secret": "s"}))
    (st / "yt_token.json").write_text(json.dumps({"refresh_token": "r"}))
    for n, v in (("STATE", st), ("CLIENT_F", st / "yt_client.json"),
                 ("TOKEN_F", st / "yt_token.json"), ("LOG_F", st / "yt_uploaded.jsonl")):
        monkeypatch.setattr(yt, n, v)
    mp4 = tmp_path / "v.mp4"
    mp4.write_bytes(b"x" * 10)
    (tmp_path / "v.txt").write_text(INFO)
    return tmp_path


def test_parse_meta():
    m = yt.parse_meta(INFO)
    assert m["title"].endswith("#Shorts") and len(m["title"]) <= 100
    assert m["tags"] == ["AIagent", "browserautomation", "python", "Shorts"]
    assert "Watch the message" in m["description"]


def test_upload_flow_ve_kayit(env, monkeypatch):
    calls = []

    def post(url, **kw):
        calls.append(url)
        if url == yt.TOKEN_URL:
            return R(js={"access_token": "AT"})
        assert kw["headers"]["Authorization"] == "Bearer AT"
        body = json.loads(kw["data"])
        assert body["status"]["privacyStatus"] == "private"
        assert body["status"]["selfDeclaredMadeForKids"] is False
        return R(headers={"Location": "https://up/session"})

    monkeypatch.setattr(yt.requests, "post", post)
    monkeypatch.setattr(yt.requests, "put", lambda u, **kw: R(js={"id": "VID1"}))
    assert yt.upload_file(str(env / "v.mp4")) == "VID1"
    assert yt.upload_file(str(env / "v.mp4")) is None  # cift yukleme yok
    assert yt.pending(str(env)) == []


def test_kota_dolunca_durur(env, monkeypatch):
    def post(url, **kw):
        if url == yt.TOKEN_URL:
            return R(js={"access_token": "AT"})
        return R(403, text='{"error":{"errors":[{"reason":"quotaExceeded"}]}}')

    monkeypatch.setattr(yt.requests, "post", post)
    with pytest.raises(yt.QuotaExceeded):
        yt.upload_file(str(env / "v.mp4"))
    assert yt.main(["upload", str(env / "v.mp4")]) == 3


def test_ag_kopunca_tekrar_dener(env, monkeypatch):
    def post(url, **kw):
        if url == yt.TOKEN_URL:
            return R(js={"access_token": "AT"})
        return R(headers={"Location": "https://up/s"})

    n = {"i": 0}

    def put(u, **kw):
        n["i"] += 1
        if n["i"] < 3:
            raise yt.requests.ConnectionError("kopti")
        return R(js={"id": "V2"})

    monkeypatch.setattr(yt.requests, "post", post)
    monkeypatch.setattr(yt.requests, "put", put)
    assert yt.upload(str(env / "v.mp4"), yt.parse_meta(INFO), _sleep=lambda s: None) == "V2"


def test_ask_client_sorar_ve_yazar(tmp_path, monkeypatch):
    st = tmp_path / "state"
    monkeypatch.setattr(yt, "STATE", st)
    monkeypatch.setattr(yt, "CLIENT_F", st / "yt_client.json")
    answers = iter([" CID.apps.googleusercontent.com ", " SEC "])
    yt.ask_client(_input=lambda p: next(answers))
    assert json.loads((st / "yt_client.json").read_text()) == {
        "client_id": "CID.apps.googleusercontent.com", "client_secret": "SEC"}
    yt.ask_client(_input=lambda p: pytest.fail("dosya varken sormamali"))
    with pytest.raises(SystemExit):
        yt.ask_client(yeni=True, _input=lambda p: "")
