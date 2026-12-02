# Canlı LLM testi: sandbox'tan DEĞİL, GitHub Actions'tan

Claude sandbox'ının ağı DeepSeek'e kapalı (`chat.deepseek.com` / `api.deepseek.com`
çözülmez). Bu bir yetki sorunu değil ağ izin listesi sorunudur; "erişemiyorum" deyip
durma. Gerçek DeepSeek testi `.github/workflows/run-agent.yml` ile yapılır
(`DEEPSEEK_TOKEN` repo secret'ı; `state/token` run içinde yazılıp silinir).
Doğrulandı: 2026-11-24, run 45485564606, exit=0, gerçek DeepSeek yanıtı.

Yöntem (token'ı dosyaya/commit'e/loga yazma, çıktıda maskele):
1. Tetikle: `POST /repos/los03/losmanchos/actions/workflows/run-agent.yml/dispatches`
   gövde `{"ref":"main","inputs":{"task":"<görev>"}}` (başarı kodu 204).
2. Bekle: `GET .../actions/workflows/run-agent.yml/runs?per_page=1&event=workflow_dispatch`
   ile `status=completed` olana dek. Tek komutta 300 sn sınırı var; uzun döngüyü
   KISA çağrılara böl (tek bash çağrısında bekleme döngüsü çıktıyı kaybettirir).
3. Log'u oku: `agent-logs` dalındaki `out.txt`. Dal HER koşuda force-push ile
   yeniden yazılır, bu yüzden `git fetch ... +agent-logs:refs/remotes/origin/agent-logs`
   (başında `+`). `+` olmadan fetch sessizce ESKİ log'u gösterir. Log'un koşuna
   ait olduğunu `git log -1` mesajındaki run id ile doğrula.
4. Basit duman testi görevi: "merhaba, sadece tamam yaz" (workflow varsayılanı).
5. Hazır araç: `GH_TOKEN=... scripts/ci_live.sh dispatch "<görev>"` (run id basar) →
   `status <id>` (kısa, döngüde sor) → `log <id>` (doğru koşunun logunu `+` fetch ile çeker,
   başka koşunun logunuysa uyarır). Her alt komut <30 sn: 300 sn sınırına takılmaz.
   Doğrulandı: `/evrimles 1`, run 45486817390, ~2.5 dk, fitness 8437→8447, v0.1.1, exit=0.
6. **Kalıcılık:** workflow artık değişiklikleri KAYBETMEZ. Koşu `agent-work` dalından devam eder
   (yoksa main'den açar, main'i temiz birleşirse alır), sonunda `git add -A` + `evrim: CI run <id>`
   commit'i, **tam test takımı geçerse** normal push (force YOK, main'e dokunmaz). Testler kalırsa
   push edilmez. `state/` ve `work/` .gitignore'da: token/oturum/hafıza commit'e girmez.
   Doğrulandı: run 45488376383 (agent-work'e commit) → run 45488978777 fitness 8447/822 test'ten
   başladı (önceki koşular hep 8437/821). agent-work'ü main'e almak = PR (kullanıcı kararı).
   Dal belirtmek için `LOS_REF=<dal>` ile dispatch: workflow dosyası o daldaki sürümle çalışır.
