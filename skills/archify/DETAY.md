# archify — ayrıntı (yalnız gerekince oku)

## 3. Stil önayarı (üçünden biri; yoksa Classic)
- Classic: nötr, açık zemin, ince çizgi — rapor/doküman.
- Blueprint: koyu mavi zemin, ızgara, teknik çizim hissi — mimari/altyapı.
- Signal Flow: akış vurgusu, yönlü hareket/ok animasyonu — pipeline/istek yolu.
- Renk CSS değişkeniyle (satıriçi renk yok); koyu/açık tema `prefers-color-scheme` + düğme; ok renkleri anlama göre (dış, ön yüz, mesaj kuyruğu, güvenlik, arka yüz, bulut).

## Losmanchos'ta
- Resmî araç (Node gerekir, opsiyonel): `npx skills add tt-a1i/archify -g`; Termux'ta `pkg install nodejs`. Yoksa yukarıdaki kuralla HTML+SVG'yi kendin yaz.
- Beyin/görev grafı için ayrı araç var: `tools/beyin_graph.py`, `tools/board_graph.py` — onları bununla değiştirme.
