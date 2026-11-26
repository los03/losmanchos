"""P8 davranış kilidi: _legacy_task_loop'un her dalı (bölmeden ÖNCE eski kodda yazıldı).

Sahte _ask (senaryolu yanıt kuyruğu) + sahte executor. Ağ/LLM yok.
Her senaryo: dönen metin + döngünün LLM'e verdiği SONRAKİ prompt'lar.
"""
import pytest

from agent.parser import Kind, Parsed
from agent.loop_prompts import TaskState


class _FakeClient:
    session_id = "fake"
    def create_session(self): return "fake"
    def get_last_message_id(self): return 0
    def complete(self, *a, **k): yield ""


class _Res:
    def __init__(self, output="", ok=True, skipped="", exit_code=0):
        self.output, self.ok, self.skipped, self.exit_code = output, ok, skipped, exit_code
        self.backups, self.new_files = [], []
    def truncated(self, n): return self.output


@pytest.fixture
def lp(tmp_path, monkeypatch):
    import config
    monkeypatch.setattr(config.CONFIG, "state_dir", tmp_path / "state")
    monkeypatch.setattr(config.CONFIG, "work_dir", tmp_path / "work")
    monkeypatch.setattr(config.CONFIG, "base_dir", tmp_path / "base")
    for d in ("state", "work", "base"):
        (tmp_path / d).mkdir()
    monkeypatch.setattr(config.CONFIG, "prompt_refine", False)
    from agent.loop import AgentLoop
    l = AgentLoop(_FakeClient())
    l.compactor.threshold = 9999
    l.infos, l.prompts, l.calls = [], [], {"distill_good": 0, "distill_end": []}
    l.on_info = lambda m="", *a, **k: l.infos.append(str(m))
    monkeypatch.setattr(l, "_iterative_improve", lambda **k: "")
    monkeypatch.setattr(l, "_distill_good", lambda: l.calls.__setitem__("distill_good", l.calls["distill_good"] + 1))
    monkeypatch.setattr(l, "_distill_end", lambda failed=False: l.calls["distill_end"].append(failed))
    return l


def drive(lp, monkeypatch, replies, plan=("adim bir", "adim iki"), classify=None, exec_results=None, msg="gorev"):
    """replies: sırayla _ask yanıtları (str | Exception). Dönüş: loop çıktısı."""
    q = list(replies)

    def fake_ask(prompt, task_type="chat", **k):
        lp.prompts.append((task_type, prompt))
        r = q.pop(0) if q else ""
        if isinstance(r, Exception):
            raise r
        return r
    monkeypatch.setattr(lp, "_ask", fake_ask)
    monkeypatch.setattr(lp, "_legacy_setup", lambda m, rep: (TaskState(request=m), None, None))
    # plan'ı _legacy_setup'tan sonra state'e koy
    orig = lp._legacy_setup
    def setup(m, rep):
        st, p, t = orig(m, rep)
        st.plan = list(plan)
        return st, p, t
    monkeypatch.setattr(lp, "_legacy_setup", setup)
    if classify:
        import agent.parser as P
        monkeypatch.setattr(P, "classify", classify)
    if exec_results is not None:
        import agent.executor as E
        it = iter(exec_results)
        monkeypatch.setattr(E, "run", lambda cmd, **k: next(it))
    from agent.report import TaskReport
    return lp._legacy_task_loop(msg, TaskReport(msg) if _needs_arg(TaskReport) else TaskReport())


def _needs_arg(cls):
    import inspect
    return any(p.default is p.empty and n != "self" for n, p in inspect.signature(cls.__init__).parameters.items())


def next_prompts(lp):
    return [p for t, p in lp.prompts if t == "command"]


def test_api_hatasi_dongu_keser(lp, monkeypatch):
    from agent.client import DeepSeekError
    out = drive(lp, monkeypatch, [DeepSeekError("kota")])
    assert out.startswith("⚠") and "Tamamlanamadı" in out
    assert any("API: kota" in i for i in lp.infos)
    assert lp.calls["distill_end"] == [True]


def test_iki_bos_yanit_durdurur(lp, monkeypatch):
    out = drive(lp, monkeypatch, ["", "  "])
    assert out.startswith("⚠")
    assert any("boş yanıt 1/2" in i for i in lp.infos) and any("boş yanıt, durdurdum" in i for i in lp.infos)
    assert next_prompts(lp)[1] == "Önceki yanıt boştu. Komut veya DONE yaz."


def test_ayni_yanit_durgunluk_durdurur(lp, monkeypatch):
    import config
    monkeypatch.setattr(config.CONFIG, "stall_limit", 2)
    drive(lp, monkeypatch, ["blabla"] * 6,
          classify=lambda raw: Parsed(Kind.MEMORY, "x"))
    assert any("ilerleme yok" in i for i in lp.infos)


def test_done_plan_bitmemis_kod_ister(lp, monkeypatch):
    drive(lp, monkeypatch, ["DONE", ""], plan=("a", "b", "c"))
    p = next_prompts(lp)[1]
    assert "Kod devreye giriyor" in "\n".join(lp.infos)
    assert "Şu anki adım: 'b'" in p and "KODU yazmanı" in p and "1. a" in p


def test_done_plan_bitince_ozet_doner(lp, monkeypatch):
    out = drive(lp, monkeypatch, ["DONE", "ozet metni"], plan=("a",))
    assert out == "ozet metni"
    assert lp.calls["distill_good"] == 1 and lp.calls["distill_end"] == [False]
    assert any(t == "chat" and "'şunu şunu yaptım'" in p for t, p in lp.prompts)


def test_done_ozet_basarisizsa_tamamlandi(lp, monkeypatch):
    out = drive(lp, monkeypatch, ["DONE", ""], plan=("a",))
    assert out == "Tamamlandı."


def test_done_ozet_hata_atarsa_yutulur(lp, monkeypatch):
    out = drive(lp, monkeypatch, ["DONE", RuntimeError("x")], plan=("a",))
    assert out == "Tamamlandı."


def test_chat_halusinasyon_bir_kez_tekrar(lp, monkeypatch):
    out = drive(lp, monkeypatch, ["Dosyayı düzenledim ve kaydettim.", "Dosyayı düzenledim ve kaydettim."], plan=("a",))
    assert "Yalan söyleme." in next_prompts(lp)[1]
    assert any("halüsinasyon olabilir" in i for i in lp.infos)
    # ikinci kez: tekrar denenmez, CHAT kabul edilir (plan bitmiş: current_step 2 > len 1)
    assert "Dosyayı düzenledim" in out


def test_chat_yapamam_kod_zorlar(lp, monkeypatch):
    drive(lp, monkeypatch, ["Bunu yapamam maalesef.", ""], plan=("a", "b", "c"))
    p = next_prompts(lp)[1]
    assert "'Yapamam' deme" in p and "SADECE kod yaz" in p and "Şu anki adım: 'b'" in p


def test_chat_plan_bitmemis_komut_ister(lp, monkeypatch):
    drive(lp, monkeypatch, ["Sadece sohbet ediyorum.", ""], plan=("a", "b", "c"))
    assert "PLAN BITMEDI!" in next_prompts(lp)[1] and "Sohbet/aciklama YASAK" in next_prompts(lp)[1]


def test_chat_plan_bitmis_rapor_doner(lp, monkeypatch):
    # 1. adımda current_step(1) <= len(plan)(1): plan bitmedi sayılır -> komut ister; 2. adımda biter
    out = drive(lp, monkeypatch, ["Sadece sohbet.", "ikinci", "ucuncu"], plan=("a",))
    assert "PLAN BITMEDI!" in next_prompts(lp)[1]
    assert "ikinci" in out and "Sadece sohbet." not in out
    assert lp.calls["distill_good"] == 1 and lp.calls["distill_end"] == [False]


def test_memory_dali(lp, monkeypatch):
    drive(lp, monkeypatch, ["MEMORY: kullanici cay sever", ""])
    assert "Belleğe kaydedildi. Devam et." in next_prompts(lp)[1]
    assert any("Belleğe kaydedildi" in i for i in lp.infos)


def test_satir_ici_arac_cagrisi(lp, monkeypatch):
    import agent.loop as L
    monkeypatch.setattr(L, "execute_tool", lambda n, kw: f"sonuc:{n}:{kw}")
    drive(lp, monkeypatch, ['TOOL: foo({"a": 1})', ""])
    p = next_prompts(lp)[1]
    assert "Az önce şu aracı çalıştırdın" in p and "sonuc:foo:{'a': 1}" in p
    assert lp.context.data["last_tool"] == "foo"


def test_satir_ici_arac_hatasi_prompta_girer(lp, monkeypatch):
    import agent.loop as L
    def boom(n, kw): raise RuntimeError("patladi")
    monkeypatch.setattr(L, "execute_tool", boom)
    drive(lp, monkeypatch, ['TOOL: foo({"a": 1})', ""])
    assert "HATA: patladi" in next_prompts(lp)[1]


def test_tool_dali_bilinmeyen_arac(lp, monkeypatch):
    drive(lp, monkeypatch, ["metin", ""],
          classify=lambda raw: Parsed(Kind.TOOL, 'TOOL: yok_boyle_arac({"x": 1})'))
    p = next_prompts(lp)[1]
    assert "Araç hatası:" in p and "Bilinmeyen araç: yok_boyle_arac" in p



def test_tool_dali_gecerli_arac_recent_tools(lp, monkeypatch):
    from tools.registry import ToolRegistry
    # registry tekeli import sırasına bağlı (TOOLS_DIR import anında hesaplanır) -> sabitle
    monkeypatch.setattr(ToolRegistry, "list_tools", lambda self, respect_toolsets=True: [{"name": "list_skills"}])
    monkeypatch.setattr(ToolRegistry, "call", lambda self, _tool, **kw: "liste!")
    drive(lp, monkeypatch, ["metin", ""],
          classify=lambda raw: Parsed(Kind.TOOL, "TOOL: list_skills({})"))
    p = next_prompts(lp)[1]
    assert "Araç 'list_skills' sonucu:\nliste!" in p


def test_komut_basarili_sonraki_adim(lp, monkeypatch):
    drive(lp, monkeypatch, ["```bash\necho merhaba\n```", ""],
          plan=("a", "b", "c"), exec_results=[_Res("merhaba", True)])
    assert "Son komut basarili. Simdi planin sonraki adimini yap: 'b'" in next_prompts(lp)[1]


def test_komut_basarili_plan_bitti_done_ister(lp, monkeypatch):
    drive(lp, monkeypatch, ["```bash\necho merhaba\n```", ""],
          plan=("a",), exec_results=[_Res("merhaba", True)])
    assert "SADECE DONE yaz" in next_prompts(lp)[1]


def test_komut_python_scripti_yorumlatir(lp, monkeypatch):
    drive(lp, monkeypatch, ["```bash\npython3 x.py\n```", ""],
          plan=("a", "b"), exec_results=[_Res("cikti", True)])
    assert "Python test scripti çalıştırıldı" in next_prompts(lp)[1]


def test_komut_hata_ipucu_ve_rapor(lp, monkeypatch):
    drive(lp, monkeypatch, ["```bash\ncat /x\n```", ""],
          plan=("a", "b"), exec_results=[_Res("cat: /x: Permission denied", False, exit_code=1)])
    p = next_prompts(lp)[1]
    assert "Komut HATA verdi. TAM hata:" in p and "IPUCU: Permission denied" in p
    assert "Basarili olursa DONE yaz." in p


@pytest.mark.parametrize("hata,ipucu", [
    ("foo: command not found", "IPUCU: Komut yok"),
    ("ls: no such file or directory", "IPUCU: Dosya/dizin yok"),
])
def test_komut_hata_diger_ipuclari(lp, monkeypatch, hata, ipucu):
    drive(lp, monkeypatch, ["```bash\nfoo\n```", ""], plan=("a", "b"),
          exec_results=[_Res(hata, False, exit_code=1)])
    assert ipucu in next_prompts(lp)[1]


def test_komut_atlandi(lp, monkeypatch):
    drive(lp, monkeypatch, ["```bash\nrm -rf x\n```", ""], plan=("a", "b"),
          exec_results=[_Res("", True, skipped="tehlikeli")])
    assert "Komut atlandı: tehlikeli" in next_prompts(lp)[1]


def test_ayni_komut_uc_kez_durdurur(lp, monkeypatch):
    out = drive(lp, monkeypatch, ["```bash\necho x\n```"] * 4, plan=("a", "b", "c", "d", "e"),
                exec_results=[_Res("x", True)] * 4)
    assert any("Aynı komut 3 kez" in i for i in lp.infos)
    assert out.startswith("⚠")


def test_apktool_d_f_eklenir(lp, monkeypatch):
    seen = []
    import agent.executor as E
    monkeypatch.setattr(E, "run", lambda cmd, **k: (seen.append(cmd), _Res("ok", True))[1])
    drive(lp, monkeypatch, ["```bash\napktool d a.apk\n```", ""], plan=("a", "b"))
    assert seen == ["apktool d -f a.apk"]


def test_adim_limiti_asilirsa_tamamlanamadi(lp, monkeypatch):
    import config
    monkeypatch.setattr(config.CONFIG, "task_base_steps", 2)
    out = drive(lp, monkeypatch, ["MEMORY: bir", "MEMORY: iki", "MEMORY: uc"])
    assert out.startswith("⚠") and "Tamamlanamadı" in out
    assert lp.calls["distill_end"] == [True]


def test_komuttan_sonra_iddia_halusinasyon_sayilmaz(lp, monkeypatch):
    """Son 3 adımda run_command varsa 'yaptım' iddiası geri çevrilmez (recent_tools kaydı)."""
    drive(lp, monkeypatch, ["```bash\necho a\n```", "Dosyayı düzenledim.", ""],
          plan=("a", "b", "c"), exec_results=[_Res("a", True)])
    assert not any("Yalan söyleme." in p for p in next_prompts(lp))
    assert not any("halüsinasyon olabilir" in i for i in lp.infos)
