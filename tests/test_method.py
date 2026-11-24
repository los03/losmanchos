"""MethodRunner prompt boyutu: 'İçerik çok uzun' hatasına karşı sınırlar.

Gerçek senaryo: recon binlerce wayback URL/grup döndürdüğünde prompt patlıyordu.
Bu testler recon bloğunun ve her prompt'un bir karakter bütçesinde kaldığını doğrular.
Kapı agent/method.py yamasında bu dosyayı çalıştırır (test_<ad>.py kuralı)."""
from agent.method import (MethodRunner, RECON_MAX_GROUPS, RECON_MAX_CHARS,
                          PROMPT_MAX_CHARS)


def _runner(recon):
    return MethodRunner(client=None, expertise={"steps": []}, task="t", recon=recon)


def test_devasa_recon_blogu_sinirli():
    # 5000 farklı dizin, her birinde URL -> binlerce grup
    wayback = [f"http://h.com/dir{i}/page{j}.php?x={j}"
               for i in range(5000) for j in range(3)]
    r = _runner({"subdomains": ["a.h.com"], "ports": ["80", "443"], "wayback": wayback})
    block = r._recon_block()
    assert len(block) <= RECON_MAX_CHARS + 60, len(block)
    assert block.count("/ (") <= RECON_MAX_GROUPS + 2
    assert "grup daha" in block or "kisaltildi" in block


def test_recon_bos_ve_kucuk():
    assert _runner({})._recon_block() == ""
    small = _runner({"wayback": ["http://h.com/login", "http://h.com/api/v1/user"]})._recon_block()
    assert "login" in small and len(small) < RECON_MAX_CHARS


def test_prompt_ortadan_kirpilir():
    p = "BASLANGIC-GOREV\n" + ("x" * 50000) + "\nSON-TALIMAT-JSON"
    out = MethodRunner._truncate_prompt(p)
    assert len(out) <= PROMPT_MAX_CHARS + 120
    assert out.startswith("BASLANGIC-GOREV")      # görev korunur
    assert out.endswith("SON-TALIMAT-JSON")        # talimat korunur
    assert "kisaltildi" in out


def test_kisa_prompt_degismez():
    p = "kisa gorev"
    assert MethodRunner._truncate_prompt(p) == p


# --- güvenlik zemini: method yolu da executor ile aynı tabandan geçer ---

def _run():
    return MethodRunner(client=None, expertise={"steps": []}, task="t")


def test_guvenli_komut_calisir():
    o = _run()._exec_shell("echo MERHABA", "")
    assert o.kind in ("success", "info", "data", "empty", "neutral") or "MERHABA" in str(o.__dict__)
    assert not (o.extra or {}).get("blocked")


def test_yikici_komut_engellenir():
    for cmd in ("rm -rf /sdcard", "rm -rf /", "mkfs.ext4 /dev/block/x", "sudo rm x"):
        o = _run()._exec_shell(cmd, "")
        assert o.kind == "error_response" and (o.extra or {}).get("blocked"), cmd


def test_cikti_sirlari_maskelenir():
    o = _run()._exec_shell("echo 'ghp_AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA'", "")
    assert "ghp_AAAA" not in str(o.__dict__)


# --- StrategyMemory bağlı mı: işe yarayanı kaydet, benzer görevde göster ---

def test_strateji_ogrenilir_ve_prompta_gelir(tmp_path, monkeypatch):
    import config
    monkeypatch.setattr(config.CONFIG, "state_dir", tmp_path)
    import importlib, agent.strategy_memory as SM
    importlib.reload(SM)
    SM._STRATEGY = None   # tazele

    from agent.method import MethodRunner, StepResult, Observation
    r = MethodRunner(client=None, expertise={"steps": [{"action": "nmap taramasi"}]},
                     task="testphp.vulnweb.com port taramasi yap")
    # iki adım: biri çözüldü biri değil.
    # action = ADIM AÇIKLAMASI (doğal dil), exec_command = ÇALIŞTIRILAN gerçek komut.
    # Öğrenme açıklamayı değil komutu kaydetmeli (replay executor.run ile oynatır).
    s0 = StepResult(0, "nmap ile port/servis taraması yap",
                    Observation("success"), resolved=True)
    s0.exec_kind = "shell"
    s0.exec_command = "nmap -sV -oN out.txt testphp.vulnweb.com"
    s1 = StepResult(1, "başarısız adım", Observation("error_response"), resolved=False)
    s1.exec_kind = "shell"
    s1.exec_command = "basarisiz komut"
    r.results = [s0, s1]
    r._learn_strategy()
    saved = SM.get_strategy().data["strategies"]
    assert saved and "nmap -sV" in saved[0]["commands"][0]
    assert "basarisiz" not in str(saved[0]["commands"])   # sadece işe yarayan (resolved)
    # açıklama ("taraması yap") komut listesine SIZMAMALI — sadece exec_command
    assert "taraması" not in str(saved[0]["commands"])

    # benzer görevde strateji prompt'a gelir
    hint = SM.get_strategy().format_for_prompt("testphp.vulnweb.com port servis taramasi")
    assert "nmap -sV" in hint


def test_learn_key_temiz_kaydedilir(tmp_path, monkeypatch):
    """Strateji, env/[ORTAM]/memory ile ŞİŞMİŞ task ile DEĞİL, TEMİZ learn_key
    (ham kullanıcı isteği) ile kaydedilmeli — yoksa learned_router ham istekle
    eşleştiremez (kirli anahtar = kötü eşleşme)."""
    import config, importlib
    monkeypatch.setattr(config.CONFIG, "state_dir", tmp_path)
    import agent.strategy_memory as SM
    importlib.reload(SM); SM._STRATEGY = None
    import agent.learned_router as LR; importlib.reload(LR)

    from agent.method import MethodRunner, StepResult, Observation
    sismis = ("disk kullanımını raporla\n\n[ORTAM] Çalışma dizini: /data/work. "
              "Dosyaları buraya yaz. /tmp yazılamaz.\n\nBaglam: Yapilan testler: []\n\n"
              "## ONCEKI BILDIKLERIN (memory)\nçok sayıda eski not...")
    r = MethodRunner(client=None, expertise={"steps": [{"action": "disk"}]},
                     task=sismis, learn_key="disk kullanımını raporla")
    s = StepResult(0, "disk göster", Observation("success"), resolved=True)
    s.exec_kind = "shell"; s.exec_command = "df -h"
    r.results = [s]
    r._learn_strategy()

    saved = SM.get_strategy().data["strategies"]
    assert saved, "strateji kaydedilmedi"
    key = saved[0]["task"]
    assert key == "disk kullanımını raporla"          # TEMİZ anahtar
    assert "ORTAM" not in key and "memory" not in key  # şişme sızmadı
    # ham istekle eşleşir
    assert LR.find_learned_solution("disk kullanımını raporla lütfen") is not None


def test_ogrenme_replay_halkasi_kapaniyor(tmp_path, monkeypatch):
    """UÇTAN UCA: method motoru komutu öğrenir -> learned_router AYNI komutu
    replay için geri verir. Vizyonun kalbi: LLM'siz tekrar-oynatma gerçekten çalışır.
    (Bu test, StepResult.action'ın açıklama tuttuğu eski bug'ın regresyonudur.)"""
    import config, importlib
    monkeypatch.setattr(config.CONFIG, "state_dir", tmp_path)
    import agent.strategy_memory as SM
    importlib.reload(SM); SM._STRATEGY = None
    import agent.learned_router as LR; importlib.reload(LR)

    from agent.method import MethodRunner, StepResult, Observation
    r = MethodRunner(client=None, expertise={"steps": [{"action": "disk durumunu gör"}]},
                     task="sistem disk kullanımını raporla")
    s = StepResult(0, "disk kullanımını göster", Observation("success"), resolved=True)
    s.exec_kind = "shell"; s.exec_command = "df -h"
    r.results = [s]
    r._learn_strategy()

    # benzer görev gelince learned_router GERÇEK komutu döndürmeli (açıklamayı değil)
    sol = LR.find_learned_solution("sistem disk kullanımını raporla lütfen")
    assert sol is not None, "öğrenilen strateji bulunamadı -> halka kapanmıyor"
    assert "df -h" in sol["commands"]
    assert all("göster" not in c for c in sol["commands"])   # açıklama sızmadı


def test_iseyarayan_yoksa_strateji_kaydedilmez(tmp_path, monkeypatch):
    import config
    monkeypatch.setattr(config.CONFIG, "state_dir", tmp_path)
    import importlib, agent.strategy_memory as SM
    importlib.reload(SM); SM._STRATEGY = None
    from agent.method import MethodRunner, StepResult, Observation
    r = MethodRunner(client=None, expertise={"steps": []}, task="hepsi coktu")
    r.results = [StepResult(0, "x", Observation("error_response"), resolved=False)]
    r._learn_strategy()
    assert SM.get_strategy().data["strategies"] == []


def test_adim_basina_tek_llm_cagrisi(monkeypatch):
    """Token tasarrufu: her adımın eylemi iki kez değil bir kez LLM'e sorulmalı.
    3 adımlık görevde: 1 initial_plan + 2 next_action = 3 çağrı (eskiden ~5)."""
    from agent.method import MethodRunner, Observation

    calls = {"initial": 0, "next": 0}
    steps = [{"action": f"adim{i}", "observe": "-", "done_when": "-"} for i in range(3)]
    r = MethodRunner(client=object(), expertise={"steps": steps}, task="deneme gorevi")

    def fake_initial():
        calls["initial"] += 1
        return {"kind": "shell", "action": "echo 0"}

    def fake_next(last, idx):
        calls["next"] += 1
        return {"kind": "shell", "action": f"echo {idx}", "decision": "devam"}

    def fake_exec(spec):
        return Observation(kind="success", detail="ok")

    monkeypatch.setattr(r, "_initial_plan", fake_initial)
    monkeypatch.setattr(r, "_next_action", fake_next)
    monkeypatch.setattr(r, "_execute", fake_exec)
    monkeypatch.setattr(r, "_learn_strategy", lambda: None)
    r.run()
    # initial 1 kez + next 2 kez (adım 2 ve 3 için, önceki adımın sonunda) = toplam 3
    assert calls["initial"] == 1, calls
    assert calls["next"] == 2, calls   # eskiden 4 olurdu (her adım başında + sonunda)


# --- kanıt kapısı: dürüst tamamlanma hükmü ---

def _mk(resolved, kind="success"):
    from agent.method import StepResult, Observation
    return StepResult(0, "x", Observation(kind), resolved=resolved)


def test_hukum_tamamlandi():
    r = _run()
    r.results = [_mk(True), _mk(True)]
    v = r._completion_verdict()
    assert "TAMAMLANDI" in v and "2/2" in v


def test_hukum_yapilamadi():
    r = _run()
    r.results = [_mk(False, "error_response"), _mk(False, "no_response")]
    v = r._completion_verdict()
    assert "YAPILAMADI" in v and "başarılı DEĞİL" in v.replace("DEGIL", "DEĞİL")


def test_hukum_kismen():
    r = _run()
    r.results = [_mk(True), _mk(False, "error_response"), _mk(True)]
    v = r._completion_verdict()
    assert "KISMEN" in v and "2/3" in v


def test_rapor_hukumle_baslar():
    r = _run()
    r.results = [_mk(True)]
    rep = r._format_report()
    assert "HÜKÜM" in rep.split("\n")[1]   # 2. satır hüküm


# --- otomatik skill: tam başarılı görev yöntemi skill olur ---

def test_oto_skill_tam_basarida(tmp_path, monkeypatch):
    import config, importlib
    monkeypatch.setattr(config.CONFIG, "base_dir", tmp_path)
    import agent.skillbook as SB; importlib.reload(SB)
    from agent.method import MethodRunner, StepResult, Observation
    r = MethodRunner(client=None, expertise={"domain": "yazilim", "steps": []},
                     task="termux renk temasini siyah yap")
    # action = açıklama, exec_command = gerçek komut (yeni sözleşme)
    s0 = StepResult(0, "termux dizinini hazırla", Observation("success"), resolved=True)
    s0.exec_kind = "shell"; s0.exec_command = "mkdir -p ~/.termux"
    s1 = StepResult(1, "arka plan rengini siyah yap", Observation("success"), resolved=True)
    s1.exec_kind = "shell"
    s1.exec_command = "echo background=#000000 > ~/.termux/colors.properties"
    r.results = [s0, s1]
    monkeypatch.setattr(SB, "_dir", lambda: tmp_path / "skills")
    r._maybe_save_skill()
    # oto- skill yazıldı mı
    names = [p.parent.name for p in (tmp_path / "skills").glob("*/SKILL.md")]
    assert any(n.startswith("oto-") for n in names), names
    # skill gövdesi GERÇEK komutları içermeli (açıklamayı değil)
    body = next((tmp_path / "skills").glob("oto-*/SKILL.md")).read_text(encoding="utf-8")
    assert "mkdir -p ~/.termux" in body and "açıklama" not in body


def test_oto_skill_kismi_basarida_yazilmaz(tmp_path, monkeypatch):
    import config, importlib
    monkeypatch.setattr(config.CONFIG, "base_dir", tmp_path)
    import agent.skillbook as SB; importlib.reload(SB)
    monkeypatch.setattr(SB, "_dir", lambda: tmp_path / "skills")
    from agent.method import MethodRunner, StepResult, Observation
    r = MethodRunner(client=None, expertise={"steps": []}, task="yarım kalan görev xyz")
    r.results = [StepResult(0, "a", Observation("success"), resolved=True),
                 StepResult(1, "b", Observation("error_response"), resolved=False)]
    r._maybe_save_skill()
    assert not (tmp_path / "skills").exists() or not list((tmp_path / "skills").glob("*/SKILL.md"))


# --- rate-limit backoff ---

def test_rate_limit_backoff_bekler_ve_yeniden_dener(monkeypatch):
    from agent.method import MethodRunner, _is_rate_limit_err
    assert _is_rate_limit_err("Mesajlar çok sık")
    import time as _t
    monkeypatch.setattr(_t, "sleep", lambda s: None)   # testte bekleme

    class RLClient:
        def __init__(self): self.n = 0
        def complete(self, prompt, task_type="chat"):
            self.n += 1
            if self.n == 1:
                raise RuntimeError("Mesajlar çok sık. Daha sonra tekrar deneyin.")
            yield "SONUC"
    r = MethodRunner(client=RLClient(), expertise={"steps": []}, task="t")
    assert r._ask("soru") == "SONUC"      # beklendi, yeniden denendi, aldı


def test_rate_limit_surekli_ise_pes_eder(monkeypatch):
    from agent.method import MethodRunner
    import time as _t
    monkeypatch.setattr(_t, "sleep", lambda s: None)
    class Always:
        def complete(self, prompt, task_type="chat"):
            raise RuntimeError("rate limit")
            yield
    r = MethodRunner(client=Always(), expertise={"steps": []}, task="t")
    assert r._ask("x") == ""              # 3 deneme sonra boş döner (sonsuz değil)


# ── HTTP 4xx/5xx durum kodu: exit=0 olsa da başarı sayılmaz ──
import pytest as _pytest_http
from agent.method import _http_error_status


@_pytest_http.mark.parametrize("out,code", [
    ("HTTP:406 SIZE:156", 406),
    ("HTTP:429", 429),
    ("HTTP 503 Service", 503),
    ("HTTP/1.1 404 Not Found", 404),
    ("HTTP/2 500", 500),
    ("http_code=403", 403),
    ("status: 502", 502),
    ("status_code = 401", 401),
])
def test_http_hata_kodu_yakalanir(out, code):
    assert _http_error_status(out) == code


@_pytest_http.mark.parametrize("out", [
    "HTTP:200 SIZE:4500", "HTTP/1.1 200 OK", "status: 200", "version 4.0.403 ok",
    '{"status": 500}', "SIZE:406", "", None,
])
def test_http_basari_ve_alakasiz_yakalanmaz(out):
    assert _http_error_status(out) is None


def test_curl_406_exit0_basari_sayilmaz():
    o = _run()._exec_shell("echo 'HTTP:406 SIZE:156'", "")
    assert o.kind == "error_response" and "HTTP 406" in o.detail
    assert o.extra["output_has_error_signal"] is True


def test_curl_200_basari_kalir():
    o = _run()._exec_shell("echo 'HTTP:200 SIZE:4500'", "")
    assert o.kind == "success"


# ─── _parse_http_action: method/url/header/body çıkarımı ───

def _r0():
    from agent.method import MethodRunner
    return MethodRunner(client=None, expertise={"steps": []}, task="t")


def test_parse_http_get_url():
    url, method, params, data, headers = _r0()._parse_http_action("GET http://x.com/a?q=1")
    assert method == "GET" and url == "http://x.com/a?q=1"


def test_parse_http_protokolsuz_domain():
    url, method, *_ = _r0()._parse_http_action("example.com/path")
    assert url == "http://example.com/path"


def test_parse_http_header_cikarir():
    _u, _m, _p, _d, headers = _r0()._parse_http_action(
        "GET http://x/a -H 'Authorization: Bearer tok' -H X-Foo: bar")
    assert headers.get("Authorization") == "Bearer tok" and headers.get("X-Foo") == "bar"


def test_parse_http_post_json_body():
    _u, method, _p, data, _h = _r0()._parse_http_action('POST http://x/a {"u": "admin"}')
    assert method == "POST" and data and "admin" in data


def test_parse_http_post_form_body():
    _u, method, _p, data, _h = _r0()._parse_http_action("POST http://x/login user=admin&pass=1")
    assert method == "POST" and data == "user=admin&pass=1"


# ─── _target_line: görevden hedef çıkarımı ───

def test_target_line_url():
    r = _r0(); r.task = "http://testphp.vulnweb.com/ taranacak"
    assert "testphp.vulnweb.com" in r._target_line()


def test_target_line_yok():
    r = _r0(); r.task = "sadece düz metin görev"
    assert r._target_line() == "" or isinstance(r._target_line(), str)


# --- dürüst doğrulayıcı: yönelim komutları (ls/pwd/echo) kanıt DEĞİL ---
import pytest as _pytest_orient
from agent.method import _is_orientation_cmd


@_pytest_orient.mark.parametrize("cmd", [
    "ls -la", "pwd", "cd /x && pwd && ls -la", "ls -1 | true",
    "node --version", "python3 -V", "command -v node", "which curl && pwd",
])
def test_yonelim_komutu_taninir(cmd):
    assert _is_orientation_cmd(cmd)


@_pytest_orient.mark.parametrize("cmd", [
    "", "df -h", "nmap -sV x.com", "cat > a.html << 'E'\nx\nE",
    "echo x > a.txt", "echo merhaba", "ls $(pwd)", "ls | tee out.txt", "curl -s http://x",
    "grep -c BUILDINGS evler3d.html", "mkdir -p d && ls",
])
def test_yonelim_degil(cmd):
    assert not _is_orientation_cmd(cmd)


def _orient_sr(resolved=True, cmd="ls -la", kind="success"):
    from agent.method import StepResult, Observation
    s = StepResult(0, "x", Observation(kind), resolved=resolved)
    s.exec_kind = "shell"; s.exec_command = cmd
    return s


def test_hukum_ls_ile_tamamlandi_denmez():
    """Gerçek log: 3 adım yalnızca ls/pwd + 3 adım hata -> eskiden 'KISMEN 3/6'."""
    r = _run()
    r.results = [_orient_sr(), _orient_sr(cmd="pwd && ls"),
                 _orient_sr(resolved=False, cmd="curl x", kind="error_response")]
    v = r._completion_verdict()
    assert "YAPILAMADI" in v and "0/3" in v and "yalnızca gözlem" in v
    assert "TAMAMLANDI" not in v


def test_hukum_sadece_gozlem_tamamlandi_denmez():
    r = _run()
    r.results = [_orient_sr(), _orient_sr(cmd="which curl")]
    v = r._completion_verdict()
    assert "DOĞRULANMADI" in v and "TAMAMLANDI" not in v


def test_hukum_gercek_adim_ve_gozlem_karisik():
    r = _run()
    real = _orient_sr(cmd="df -h")
    r.results = [_orient_sr(), real]
    v = r._completion_verdict()
    assert "KISMEN" in v and "1/2" in v


def test_rapor_gozlem_adimi_tik_almaz():
    r = _run()
    r.results = [_orient_sr()]
    rep = r._format_report()
    assert "· [1]" in rep and "✓ [1]" not in rep
    assert "yalnizca gozlem" in rep


def test_ls_pwd_stratejiye_ogrenilmez(tmp_path, monkeypatch):
    """Hafıza zehirlenmesi regresyonu: 'Strateji öğrenildi (3 işe yarayan komut)' ls'ten çıkıyordu."""
    import config, importlib
    monkeypatch.setattr(config.CONFIG, "state_dir", tmp_path)
    import agent.strategy_memory as SM
    importlib.reload(SM); SM._STRATEGY = None
    from agent.method import MethodRunner
    r = MethodRunner(client=None, expertise={"steps": [{"action": "a"}]}, task="harita üret")
    r.results = [_orient_sr(cmd="pwd && ls -la"), _orient_sr(cmd="ls"),
                 _orient_sr(cmd="nmap -sV x.com")]
    r._learn_strategy()
    saved = SM.get_strategy().data["strategies"]
    assert saved and saved[0]["commands"] == ["nmap -sV x.com"]


def test_sadece_ls_ise_strateji_hic_kaydedilmez(tmp_path, monkeypatch):
    import config, importlib
    monkeypatch.setattr(config.CONFIG, "state_dir", tmp_path)
    import agent.strategy_memory as SM
    importlib.reload(SM); SM._STRATEGY = None
    from agent.method import MethodRunner
    r = MethodRunner(client=None, expertise={"steps": [{"action": "a"}]}, task="harita üret")
    r.results = [_orient_sr(cmd="pwd"), _orient_sr(cmd="ls -la")]
    r._learn_strategy()
    assert not SM.get_strategy().data["strategies"]


# --- veri çıktısı hata sayılmaz (harita.html grep'i: JS'teki [] / {} yüzünden ✗ alıyordu) ---
from agent.method import _output_is_data


@_pytest_orient.mark.parametrize("cmd", [
    "grep -n -i -E 'maplibre|Darıca' harita.html", "cat a.html", "grep -c x f | wc -l",
    "cd work && sed -n '1,20p' a.html", "head -5 a.js",
])
def test_veri_komutu_taninir(cmd):
    assert _output_is_data(cmd)


@_pytest_orient.mark.parametrize("cmd", [
    "", "curl -s http://x | grep a", "python3 a.py", "grep a f $(ls)",
    "cat > a << 'E'\nx\nE", "node -e 'x'",
])
def test_veri_komutu_degil(cmd):
    assert not _output_is_data(cmd)


def _shell(tmp_path, monkeypatch, cmd):
    import config
    monkeypatch.setattr(config.CONFIG, "work_dir", tmp_path)
    r = MethodRunner(client=None, expertise={"steps": [{"action": "a"}]}, task="t")
    return r._exec_shell(cmd, cmd)


def test_grep_js_satirlari_basari_sayilir(tmp_path, monkeypatch):
    (tmp_path / "h.html").write_text(
        '<script src="maplibre.js"></script>\n'
        '<script>var m={sources:{},layers:[]}; // maplibre Darıca\n'
        'img.onerror=function(){}</script>\n', encoding="utf-8")
    o = _shell(tmp_path, monkeypatch, "grep -n -i -E 'maplibre|Darıca' h.html")
    assert o.kind == "success", o.detail


def test_grep_eslesme_yoksa_hata(tmp_path, monkeypatch):
    (tmp_path / "h.html").write_text("merhaba\n", encoding="utf-8")
    assert _shell(tmp_path, monkeypatch, "grep -n zzz h.html").kind == "error_response"


def test_grep_dosya_yoksa_hata(tmp_path, monkeypatch):
    assert _shell(tmp_path, monkeypatch, "grep -n x yok.html").kind == "error_response"


def test_bos_dizi_iceren_veri_curl_disinda_basari(tmp_path, monkeypatch):
    (tmp_path / "d.json").write_text('{"results": []}\n', encoding="utf-8")
    assert _shell(tmp_path, monkeypatch, "cat d.json").kind == "success"


def test_curl_disi_komutta_error_cikti_hala_hata(tmp_path, monkeypatch):
    # veri komutu olmayan (python) komutta çıktıdaki 'error' hâlâ hata sinyali
    o = _shell(tmp_path, monkeypatch, "python3 -c \"print('error: bozuk')\"")
    assert o.kind == "error_response"


def test_tirnak_ici_boru_bolmez():
    from agent.method import _split_cmd
    assert _split_cmd("grep -E 'a|b' f && wc -l f") == ["grep -E 'a|b' f", "wc -l f"]
    assert _split_cmd('echo "x;y" ; ls') == ['echo "x;y"', "ls"]
    assert _split_cmd("a | b || c") == ["a", "b", "c"]


def test_hukum_hepsi_atlandiysa_yapilamadi():
    """Tüm adımlar atlandı/çözülmedi: 'yalnızca gözlem' değil YAPILAMADI denmeli."""
    from agent.method import StepResult, Observation
    r = _run()
    r.results = [StepResult(0, "x", Observation("skipped"), resolved=False)]
    v = r._completion_verdict()
    assert "YAPILAMADI" in v and "0/1" in v and "yalnızca gözlem" not in v


def test_echo_tek_basina_yonelim_sayilmaz_degil():
    # echo kendi metnini basar; ls/pwd gibi yönelim listesinde DEĞİL (main testleri echo'yu gerçek adım sayar)
    assert not _is_orientation_cmd("echo BULUNDU")
