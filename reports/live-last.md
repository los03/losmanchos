### live sonuç (2026-11-27T03:43:34Z, sha baeb8f0)
**pytest**
```
........................................................................ [  4%]
........................................................................ [  9%]
........................................................................ [ 13%]
........................................................................ [ 18%]
........................................................................ [ 22%]
........................................................................ [ 27%]
........................................................................ [ 31%]
........................................................................ [ 36%]
........................................................................ [ 40%]
........................................................................ [ 45%]
........................................................................ [ 49%]
........................................................................ [ 54%]
........................................................................ [ 58%]
........................................................................ [ 63%]
........................................................................ [ 67%]
........................................................................ [ 72%]
........................................................................ [ 76%]
........................................................................ [ 81%]
........................................................................ [ 85%]
........................................................................ [ 90%]
........................................................................ [ 94%]
........................................................................ [ 99%]
........                                                                 [100%]
1592 passed in 50.47s
```
**offline**
```
   | HTTP Error 403: Forbidden
[deneme 1] exit=1 yeni=[]
   | SONUC: t3d.html uretildi
[deneme 2] exit=0 yeni=['t3d.html']
  İNCELEME: t3d.html: 1/1 yama uygulandı (geri alma: git checkout -- t3d.html)
[deneme 1] LLM boş yanıt döndü
[deneme 2] LLM boş yanıt döndü
  ⛔ DeepSeek: Sunucu meşgul
✓ derleme
✓ yama: selfheal review
✓ yama: selfheal llm_safe
✓ yama: client kota
✓ yama: method heredoc
✓ yama: method User-Agent
✓ yama: method dosya yolu
✓ yama: method selfheal kancası
✓ selfheal: hata -> ipucu -> düzeltme -> inceleme yaması
✓ selfheal: boş LLM yanıtı çökmez
✓ client: kota mesajı QuotaExceeded fırlatır
✓ client: normal akış birleşir, boş parça atlanır
✓ method: dosya yazma (yol + içerik)
✓ method: heredoc içindeki tırnak engellenmez
✓ method: dengesiz tırnak (heredoc yok) hâlâ engellenir

15/15 geçti
```
**caps**
```
## YETENEK ÖZ-DENETİMİ
✓ skill_kalitesi: çöp skill yok
✓ skill_dizini: 9 skill
✓ skill_eslesme: hepsi kendi etiketiyle bulunur
✓ araclar_kayitli: load/save/list_skills + search_memory
✓ baglam_paketi: 2161 karakter; skill+yetenek bloğu var
✓ sessiz_hata_yok: 0
✓ gozlem_gidis_donus: 1 isabet
✓ kod_grafi: 594 karakter özet
✓ method_kablolu: MethodRunner bağlam paketini yüklüyor
✓ loop_kablolu: sistem promptu skill indeksi + damıtma kapanışı

## YETENEKLERİM (canlı)
- skill (9): ag-bypass, dosya-ara, kaggle-is, paket-yonet, recon-pasif, sistem-bilgi, termux-api, termux-tema, web-vuln — ilgili görevde otomatik yüklenir; elle: load_skill(ad)
- kod haritası hazır (CODEMAP.md): dosyaları kör okuma, önce haritaya bak
- geçmiş gözlem: 26 kayıt (search_memory) · strateji: 0 yöntem
```
**llm**
```
Traceback (most recent call last):
  File "<string>", line 1, in <module>
  File "/home/runner/work/losmanchos/losmanchos/agent/client.py", line 279, in complete
    for chunk in self._complete_raw(prompt, eff_system, parent_id, task_type):
                 ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  File "/home/runner/work/losmanchos/losmanchos/agent/client.py", line 366, in _complete_raw
    raise QuotaExceeded(_m)
agent.client.QuotaExceeded: Sunucu meşgul. Kullanım sınırına ulaşıldı. Sınırınız 2026-11-27 20:00 tarihinde sıfırlanacak.
  ℹ  Yeni oturum açılacak...
  ✅ Yeni oturum kaydedildi: 1466ea30...
  ⛔ DeepSeek: Sunucu meşgul. Kullanım sınırına ulaşıldı. Sınırınız 2026-11-27 20:00 tarihinde sıfırlanacak.
```
**kaggle**
```
kaggle ok: ahmetgndoan
```
**kapk**
```
