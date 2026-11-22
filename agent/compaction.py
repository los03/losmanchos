# -*- coding: utf-8 -*-
"""Oturum özetleme (compaction): uzun konuşmalarda bağlamı sıkıştır.

Neden: DeepSeek oturum geçmişi tur başına büyür -> her çağrı daha çok token yer,
ve geçmişteki ham metodoloji/JSON sonraki yanıtları kirletir (sohbete sızar).
Çözüm: her N turda bir, geçmişi TEK çağrıyla kısa bir özete indir, özeti kalıcı
belleğe yaz, yeni (temiz) bir DeepSeek oturumu aç. Böylece token düşer, kirlilik
kökten biter, uzun oturumlar stabilleşir.

Sadece client.complete + memory arayüzü; test edilebilir (sahte client/memory).
"""
import logging

log = logging.getLogger("los.compaction")

DEFAULT_THRESHOLD = 12   # bu kadar turdan sonra otomatik özetle

_SUM_PROMPT = (
    "Aşağıdaki konuşmayı KISA özetle (5-8 madde). Şunları koru: kullanıcı ne istedi, "
    "ne yapıldı, önemli bulgular/kararlar, hedef adresler, öğrenilenler. "
    "Yorum/süsleme yok, SADECE özet maddeleri. JSON veya kod bloğu DÖNDÜRME.\n\n"
    "KONUŞMA:\n"
)


def summarize_history(client, history_text: str) -> str:
    """Geçmişi tek LLM çağrısıyla özetle. Hata/boşsa '' döner."""
    if not history_text or not history_text.strip():
        return ""
    try:
        chunks = []
        for c in client.complete(_SUM_PROMPT + history_text[:6000], task_type="chat"):
            chunks.append(c)
        return "".join(chunks).strip()
    except Exception as e:
        log.warning("özetleme atlandi: %s", e)
        return ""


class Compactor:
    """Tur sayar; eşiğe gelince özetle + yeni oturum aç."""

    def __init__(self, threshold: int = DEFAULT_THRESHOLD, char_budget: int = 14000):
        self.threshold = max(3, int(threshold))
        self.char_budget = char_budget   # geçmiş bu kadar karakteri geçerse de sıkıştır
        self.turns = 0

    def tick(self) -> bool:
        """Yeni bir tur geldi. True dönerse (tur eşiği) özetleme zamanı."""
        self.turns += 1
        return self.turns >= self.threshold

    def should_compact(self, history_text: str = "") -> bool:
        """Tur eşiği VEYA bağlam bütçesi (geçmiş çok büyüdü) aşıldıysa True.
        Böylece uzun tek turlar da bağlamı şişirmeden sıkıştırılır."""
        self.turns += 1
        if self.turns >= self.threshold:
            return True
        if history_text and len(history_text) > self.char_budget:
            return True
        return False

    def compact(self, client, memory, history_text: str, on_info=None) -> str:
        """Geçmişi özetle, belleğe yaz, yeni oturum aç. Özeti döndürür."""
        self.turns = 0
        summary = summarize_history(client, history_text)
        if not summary:
            return ""
        # Özet ham JSON gibi döndüyse kullanma (yine kirlilik)
        if summary.lstrip().startswith("{") and ('"domain"' in summary or '"steps"' in summary):
            return ""
        try:
            memory.add_fact("OTURUM ÖZETİ: " + summary[:600])
        except Exception:
            pass
        # Yeni (temiz) DeepSeek oturumu: server tarafı geçmiş kirliliği sıfırlanır
        try:
            client.session_id = None
            client.create_session()
        except Exception as e:
            log.warning("yeni oturum acilamadi: %s", e)
        if on_info:
            on_info("🗜 Bağlam sıkıştırıldı (oturum özetlendi, token tasarrufu)")
        return summary
