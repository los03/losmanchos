### live sonuç (2026-11-26T02:26:31Z, sha 0d88db1)
**pytest**
```
........................................................................ [  6%]
........................................................................ [ 13%]
........................................................................ [ 20%]
........................................................................ [ 27%]
........................................................................ [ 34%]
........................................................................ [ 41%]
........................................................................ [ 48%]
........................................................................ [ 55%]
........................................................................ [ 62%]
........................................................................ [ 69%]
........................................................................ [ 76%]
........................................................................ [ 83%]
........................................................................ [ 90%]
........................................................................ [ 96%]
................................                                         [100%]
1040 passed in 42.75s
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
  ℹ  Yeni oturum açılacak...
  ✅ Yeni oturum kaydedildi: 0ad4b54a...
Merhaba! Size nasıl yardımcı olabilirim?
```
**kaggle**
```
kaggle ok: ahmetgndoan
```
**kapk**
```
