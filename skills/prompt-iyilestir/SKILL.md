---
name: prompt-iyilestir
description: LLM istemini iyileştir — net görev, bağlam, kısıt, çıktı biçimi; ezber değil prensiple düşün
tags: prompt, istem, llm, deepseek, baglam, cikti bicimi, netlik
---

# Prompt İyileştir

Ajan kendi LLM çağrılarını (ve kullanıcı sorusunu) daha iyi sorsun.

## İlke
- **Net görev + bağlam + kısıt + çıktı biçimi.** Belirsiz "yap" yerine ne/nasıl/hangi formatta.
- İlgili bağlamı EKLE (dosya/gözlem/geçmiş özeti), alakasızı ÇIKAR (token).
- Ezber kalıp değil, konunun uzmanı gibi prensiple düşün (sistem kuralı).
- Çok-adımlıysa adımlara böl; her adımın çıktısını bir sonrakine besle.

## Losmanchos
- `prompt_engineer.refine` zincirdeki istemleri rafine eder; kapatma/ayar ona bağlı.
- Sohbet kısa ve Türkçe; araç gerekmedikçe araç çağırma. Kimlik: persona ile konuş.
