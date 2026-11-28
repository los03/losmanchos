---
name: kod-kalite
description: Kod yazarken/düzeltirken LLM tuzaklarından kaçınma kuralları — varsayımı doğrula, küçük odaklı değişiklik, her değişime test, sessiz sahte başarı yok
tags: kod, kalite, review, test, refactor, hata, basitlik, dogrulama, guvenli degisiklik, evrim, karpathy
---

# Kod Kalitesi — LLM tuzaklarından kaçın

Özellikle öz-evrim (kendi kodunu değiştirme) sırasında uy. Amaç: yeşil testleri kırmadan, küçük ve geri-alınabilir ilerlemek.

## Dört kural
1. **Varsayma, doğrula.** Bir dosyanın/fonksiyonun var olduğunu, imzasını, çağıranı tahmin etme — `codegraph find|show|impact` ya da oku. Hayali API çağırma.
2. **Küçük ve odaklı.** Tek turda tek amaç. Geniş refactor + yeni özellik aynı commit'te olmaz. Değişen satırı minimumda tut.
3. **Her değişime test.** `tests/test_<modul>.py` yaz/güncelle; önce hedefli, push öncesi tam suite. Test yoksa değişiklik "bitti" sayılmaz.
4. **Sessiz sahte başarı yok.** "Yaptım" deyip hiçbir şey değiştirmemek başarısızlıktır. Bitiremezsen NEDENİNİ yaz; uydurma.

## Değiştirmeden önce
- Hakem dosyalarına DOKUNMA (guard.py, selfheal.py, agent/handoff.py, self_test.py, test_runner.py, evolution_gate.py, self_tools.py).
- Sır (token/anahtar) yazma/loglama. `.bak` üretme — geri alma git ile.

## Değiştirdikten sonra
- `python -m agent.hizli test` (değişenin testleri) → kırmızıysa düzelt ya da geri al.
- Davranış değiştiyse golden/karakterizasyon testini güncelle; değişmediyse elleme.
- Commit mesajı: ne + neden, kısa. Push öncesi bir kez tam suite.

## Kokular
- Aynı mantığın kopyası → tek yere al. Ölü kod (`codegraph orphans`) → sil. 150+ satır metot → küçük `_yardımcı`lara böl (registry'ye sızmasın diye `_` öneki).
