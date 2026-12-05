"""method_parse.ParseMixin birim testleri: LLM eylem + HTTP ayrıştırma.

Bu metotlar saf (self durumuna dokunmaz), bu yüzden boş bir alt sınıf örneğiyle
doğrudan çağrılır. Evrim kapısı değişince test_method_parse.py'yi koşar."""
from agent.method_parse import ParseMixin


class P(ParseMixin):
    pass


p = P()


def test_parse_action_json_cesitleri():
    assert p._parse_action('{"kind":"shell","cmd":"ls"}')["cmd"] == "ls"
    # kod bloğu içinde JSON
    assert p._parse_action('bak:\n```json\n{"kind":"http","url":"x"}\n```')["url"] == "x"
    # cümle içine gömülü {}
    assert p._parse_action('işte: {"kind":"none"} tamam')["kind"] == "none"
    # boş / parse edilemez -> kind none (çökmeden)
    assert p._parse_action("")["kind"] == "none"
    assert p._parse_action("hiç json yok")["kind"] == "none"


def test_parse_http_action_method_url_header_body():
    url, method, params, data, headers = p._parse_http_action(
        'POST http://x.com/login -H "X-Token: abc" {"u":"a"}')
    assert method == "POST"
    assert url == "http://x.com/login"
    assert headers.get("X-Token") == "abc"
    assert data == '{"u":"a"}'


def test_parse_http_action_protokolsuz_ve_noktalama():
    # protokolsüz domain -> http:// eklenir
    assert p._parse_http_action("site.org/path")[0] == "http://site.org/path"
    # URL sonundaki noktalama temizlenir
    assert p._parse_http_action("bak http://a.com/b.")[0] == "http://a.com/b"
    # varsayılan method GET
    assert p._parse_http_action("http://a.com")[1] == "GET"


def test_parse_http_action_form_body():
    data = p._parse_http_action("POST http://x.com u=a&p=b")[3]
    assert data == "u=a&p=b"
