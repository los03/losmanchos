"""method_exec.ExecMixin saf yardımcıları (MethodRunner üzerinden çağrılır): HTML
temizleme, form çıkarımı, yansıma/SQL-hata tespiti, bağlantı hatası sınıflama. I/O yok.
Bu fonksiyonlar bug-bounty gözleminin çekirdeği; evrim kapısı değişince koşar."""
from agent.method import MethodRunner as M


def test_clean_body_script_style_siler_input_action_cikarir():
    html = ('<style>x{}</style><script>bad()</script>'
            '<form action="/login"><input name="user"><input name="pass"></form>Merhaba')
    clean, inputs, actions = M._clean_body(html)
    assert "bad()" not in clean and "x{}" not in clean and "Merhaba" in clean
    assert inputs == ["user", "pass"]
    assert actions == ["/login"]


def test_body_excerpt_form_onekleri():
    ex = M._body_excerpt('<form action="/a"><input name="u"></form>gövde')[0]
    assert "[FORM ACTION: /a]" in ex and "[FORM INPUTLARI: u]" in ex and "gövde" in ex


def test_detect_reflection_duz_ve_urlencoded():
    assert M._detect_reflection("öncesi <xss123> sonrası", "<xss123>")[0] is True
    # url-encoded gönderildi, response'ta decode hali var
    assert M._detect_reflection("resp <script> var", "%3Cscript%3E")[0] is True
    # 6 karakterden kısa -> yansıma sayılmaz (gürültü)
    assert M._detect_reflection("abc", "abc")[0] is False
    assert M._detect_reflection("x", "")[0] is False


def test_detect_sql_error_imza():
    assert M._detect_sql_error("Warning: You have an error in your SQL syntax; near")[0] is True
    assert M._detect_sql_error("normal sayfa, hata yok")[0] is False


def test_classify_connection_error():
    assert M._classify_connection_error(Exception("Name or service not known")) == "dns"
    assert M._classify_connection_error(Exception("SSL: CERTIFICATE_VERIFY_FAILED")) == "ssl"
    assert M._classify_connection_error(Exception("connection reset by peer")) == "reset"
