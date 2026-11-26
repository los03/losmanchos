# -*- coding: utf-8 -*-
"""Komut referansı (/komutlar): tüm slash komutları tek bakışta."""

_CMDS = [
    ("/hakkinda", "Bu nedir, nasıl çalışır (sade anlatım)"),
    ("/durum", "Anlık: versiyon·nesil·fitness·LLM'siz oran·skill·edinilen"),
    ("/doktor", "Kurulum/sağlık tanısı (token, git, bellek, cron, araçlar; --net ile ağ)"),
    ("/evrimles N", "Kendini N nesil geliştir (mutasyon→test→tut/geri-al)"),
    ("/evrimgecmis", "Evrim soyağacı (nesil·versiyon·fitness trendi)"),
    ("/edin <repo>", "Başka (izinli-lisans) repodan özellik edin (yatay gen)"),
    ("/geridon", "Bilinen-iyi sürüme (los-good) dön (evrim işe yaramadıysa)"),
    ("/compact", "Konuşma bağlamını özetle (token tasarrufu)"),
    ("/hatirla", "Belleğe not ekle"),
    ("/upgrade", "Preflight + otomatik iyileştirme"),
    ("/model", "LLM sağlayıcı/model bilgisi"),
    ("/clear | /new", "Ekranı/oturumu temizle"),
    ("/help", "Yetenekler panosu"),
    ("/exit", "Çık (oturum günlüğe yazılır)"),
]


def commands_text() -> str:
    lines = ["## KOMUTLAR", ""]
    for c, d in _CMDS:
        lines.append(f"  {c:16} {d}")
    lines.append("")
    lines.append("Komut değilse doğal dilde yaz. '!' ile ham geç (prompt mühendisi atlanır).")
    return "\n".join(lines)
