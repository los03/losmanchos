---
name: kod-inceleme
description: Değişen diff'i HATA için incele (kod-kalite yazarken; bu gözden geçirirken) — correctness, kenar durum, regresyon
tags: review, inceleme, diff, hata, bug, correctness, regresyon, test, guvenli
---

# Kod İnceleme (diff gözden geçirme)

Amaç: değişikliğin SOKTUĞU/kötüleştirdiği hatayı bulmak. (Yazım kuralları için: kod-kalite.)

## Önce bağlam
- `git diff` / `agent.hizli fark` ile değişeni gör; `codegraph impact <dosya>` ile etkilenenleri çıkar.
- Değişikliğin amacı ne? Kod o amacı yapıyor mu, fazlası/eksiği var mı?

## Avla (önem sırası)
1. **Correctness:** yanlış koşul, off-by-one, None/boş, tür karışması, yanlış değişken, sessiz yutulan hata.
2. **Kenar durum:** boş liste, çok büyük girdi, eşzamanlılık, ağ/dosya hatası, Unicode/Türkçe.
3. **Regresyon:** eski davranışı bozan değişiklik — golden/karakterizasyon testi var mı?
4. **Güvenlik:** enjeksiyon, sır sızması, SSRF, yetki.
5. **Basitlik/ölü kod:** tekrar, kullanılmayan dal (ayrı not; önce hatalar).

## Her bulgu
- Dosya:satır + somut senaryo (hangi girdi → hangi yanlış çıktı). Tahmin değil, gösterilebilir.
- Düzeltme öner; mümkünse kırmızı bir test yaz.

## Bitiş
Önemli bulgu yoksa açıkça "temiz" de. Hakem dosyalarını DEĞİŞTİRME; yalnız işaret et.
