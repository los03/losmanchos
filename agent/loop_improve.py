"""AgentLoop mixin: _self_critique, _iterative_improve (loop.py'den ayrıldı)."""
from config import CONFIG
from agent import executor


class ImproveMixin:
    def _self_critique(self, task_summary: str, findings: str = "", task_type: str = "genel") -> str:
        """Gorev sonrasi oz elestiri: kalite, kapsam, aksiyon, sonraki adimlar."""
        has_findings = bool(findings and findings.strip() and findings.strip() != "(bulgu yok)")
        grounding_rule = (
            "KATI KURAL: Sadece yukaridaki YAPILANLAR ve BULGULAR metninde YAZILI olan seye dayan. "
            "Genel guvenlik tavsiyesi, 'egitim/test hedefi olabilir', 'temiz sonuc guvenli demek degildir', "
            "'dar wordlist/kelime listesi olabilir' gibi EZBERLENMIS KALIP cumleler YAZMA. "
            "Boyle bir cumle yazmadan once kendine sor: bu bilgi yukaridaki metinde var mi? Yoksa yazma.\n"
        )
        if not has_findings:
            grounding_rule += (
                "BULGU YOK: Bu durumda spekulasyon yapma. Sadece 'Bulgu bulunamadi, X taranmis olabilir "
                "ama veri bunu dogrulamiyor' tarzinda NOTR bir cumle yaz, genel tavsiye EKLEME.\n"
            )
        prompt = (
            "Bir gorevi bitirdin. Simdi KENDINI DURUSTCE ELESTIR.\n\n"
            "GOREV TURU: " + task_type + "\n"
            "YAPILANLAR:\n" + (task_summary or "(ozet yok)")[:1500] + "\n\n"
            "BULGULAR:\n" + (findings or "(bulgu yok)")[:1000] + "\n\n"
            + grounding_rule + "\n"
            "Su 2 bolumu yanitla (Turkce, kisa):\n\n"
            "1. KALITE_KAPSAM (en fazla 2 cumle): Isi yeterince iyi yaptim mi? Neyi atladim? "
            "SADECE yukaridaki veriye dayanarak cevap ver.\n\n"
            "2. AKSIYONLAR: Simdi uygulanabilir, SOMUT, TEK SATIRLIK aksiyonlari listele. "
            "Her aksiyon YAPILANLAR/BULGULAR icindeki somut bir seye (parametre adi, yol, Finding) atif yapmali. "
            "Genel/soyut aksiyon yazma ('daha fazla test et' GECERSIZ). "
            "Her satir '- ' ile baslasin ve bir FIIL icersin (test et, dene, kontrol et, incele, calistir, dogrula). "
            "En fazla 3 madde. Ornek:\n"
            "- Ayni parametrede farkli XSS payload varyantlarini dene\n"
            "- Stored XSS icin yorum formunu test et\n"
            "- DOM XSS icin innerHTML sink'lerini incele\n\n"
            "Eger daha fazla aksiyon yoksa veya is yeterince iyiyse sadece 'AKSIYON YOK' yaz.\n"
            "DURUST ol, ovgu yazma."
        )
        try:
            raw = self._ask(prompt, task_type="chat")
            return raw.strip() if raw else ""
        except Exception as e:
            return "Oz elestiri alinamadi: " + str(e)

    def _iterative_improve(self, task_summary: str, findings: str, task_type: str = "genel",
                            max_iter: int = 10, target: str = "", extra_context: str = "") -> str:
        """LLM kararli iterasyon: her turda 'devam mi dur mu' LLM soyler. Akilli durma."""
        import re as _re
        seen = []
        log_lines = []
        current_findings = findings
        current_summary = task_summary
        consecutive_no_new = 0
        hard_cap = 10  # LLM ne derse desin bu kadar turdan fazla donmez

        for i in range(1, max(1, min(max_iter, hard_cap)) + 1):   # max_iter eskiden yok sayiliyordu
            self.on_info(f"🪞 Oz elestiri {i} (dinamik)...")
            crit = self._self_critique(current_summary, current_findings, task_type)
            if not crit:
                log_lines.append(f"Tur {i}: elestiri alinamadi -> durdu")
                break

            crit_low = crit.lower()
            # LLM "aksiyon yok" dedi mi?
            if "aksiyon yok" in crit_low or "aksiyon_yok" in crit_low or "eylem yok" in crit_low:
                log_lines.append(f"Tur {i}: 'aksiyon yok' -> durdu")
                break

            # Aksiyon cikar
            actions = []
            for line in crit.split("\n"):
                ln = line.strip()
                if not (ln.startswith("- ") or ln.startswith("* ") or
                        (len(ln) > 2 and ln[0].isdigit() and ln[1] in ".)")):
                    continue
                ln = ln.lstrip("-*–—0123456789. )(").strip().rstrip("*: ").strip()
                if 25 <= len(ln) <= 300:
                    actions.append(ln)

            # Fiil filtresi (gevsek)
            bad_starts = ("kalite", "kapsam", "aksiyon", "sonraki", "ozet", "özet",
                          "genel not", "not:", "bulgu", "tur ", "test sonucu")
            actions = [a for a in actions if not any(a.lower().startswith(b) for b in bad_starts)][:5]

            if not actions:
                log_lines.append(f"Tur {i}: somut aksiyon yok -> durdu")
                break

            # Ayni aksiyon tekrar kontrolu
            new_actions = []
            for a in actions:
                key = a[:50].lower()
                if key not in [x[:50].lower() for x in seen]:
                    new_actions.append(a)
                    seen.append(a)
            if not new_actions:
                consecutive_no_new += 1
                log_lines.append(f"Tur {i}: yeni aksiyon yok (ardisik {consecutive_no_new})")
                if consecutive_no_new >= 2:
                    log_lines.append(f"Tur {i}: 2 turdur yeni aksiyon yok -> durdu")
                    break
                continue
            consecutive_no_new = 0

            log_lines.append(f"Tur {i}: {len(new_actions)} aksiyon -> uygulaniyor")

            # Aksiyonlari uygula
            applied_summary = []
            for act in new_actions[:3]:
                self.on_info(f"   🔧 {act[:55]}...")
                try:
                    from agent.executor import _is_destructive
                    if _is_destructive(act):
                        applied_summary.append("(riskli, atlandi)")
                        continue
                except Exception:
                    pass

                ctx_lines = []
                if target:
                    ctx_lines.append("Hedef URL: " + target)
                if extra_context:
                    ctx_lines.append("Ek baglam: " + extra_context[:300])
                ctx_block = "\n".join(ctx_lines) + "\n\n" if ctx_lines else ""

                act_prompt = (
                    ctx_block
                    + "Su somut guvenlik testi aksiyonunu UYGULA (yikici komut YASAK):\n"
                    + act + "\n\n"
                    f"Termux: /tmp YOK. Gecici dosya icin once 'mkdir -p {CONFIG.work_dir}' "
                    "ve oraya yaz.\n"
                    "Sadece su formatta cevap ver:\n"
                    "```bash\n<komut>\n```\n"
                    "Komut yoksa 'KOMUT_YOK: <kisa neden>' yaz."
                )
                try:
                    raw = self._ask(act_prompt, task_type="command")
                    m = _re.search(r"```(?:bash|sh)?\s*\n(.*?)```", raw or "", _re.DOTALL)
                    if m:
                        cmd = m.group(1).strip()
                        if cmd and not _is_destructive(cmd):
                            from agent.errfix import run_with_recovery
                            res, _trace = run_with_recovery(
                                act, cmd, executor.run,
                                lambda _p: self._ask(_p, task_type="command"),
                                _is_destructive, self.on_info, str(CONFIG.work_dir))
                            out = (res.output or "").strip()
                            if not out and not res.ok:
                                out = "(cikti yok, kod " + str(res.exit_code) + ")"
                            applied_summary.append(f"{act[:30]}: [{_trace}] {out[:150]}")
                            current_findings = (current_findings + "\n" + out)[:2000]
                        else:
                            applied_summary.append(f"{act[:30]}: riskli atlandi")
                    else:
                        km = _re.search(r"KOMUT_YOK:\s*(.+)", raw or "")
                        applied_summary.append(f"{act[:30]}: atlandi ({(km.group(1)[:60] if km else 'komut yok')})")
                except Exception as e:
                    applied_summary.append(f"{act[:30]}: hata {str(e)[:60]}")

            log_lines.append(f"Tur {i} sonuc: " + " | ".join(applied_summary)[:400])
            current_summary = current_summary + "\n" + " ".join(applied_summary)[:500]

            # --- LLM'e sor: devam mi dur mu? ---
            if i >= 1:  # en az 1 tur sonra sor
                decide_prompt = (
                    "Bir guvenlik testi iterasyonundasin.\n\n"
                    "OZET: " + current_summary[:800] + "\n\n"
                    "SON BULGULAR: " + (current_findings or "")[:600] + "\n\n"
                    "SU AN: " + str(i) + ". turdayiz (max " + str(hard_cap) + ").\n\n"
                    "KATI KURAL: 'tum kategoriler tamamlandi' veya buna benzer bir "
                    "tamamlanma iddiasi yazma, EGER o kategoriye ait somut bir sonuc "
                    "(Finding, HTTP yaniti, 'bulgu yok' notu) OZET veya SON BULGULAR "
                    "icinde GECMIYORSA. Metinde hic adi gecmeyen bir test kategorisini "
                    "'tamamlandi/yapildi' sayma - boyle bir kategori icin 'bu kategoriye "
                    "ait veri yok, henuz calistirilmamis olabilir' de, ve bunu DUR degil "
                    "DEVAM gerekcesi olarak kullan.\n\n"
                    "Karar ver: daha fazla iterasyon gerekli mi?\n"
                    "SADECE su iki formattan biriyle cevap ver:\n"
                    "DEVAM: <1-5 arasi sayi> <kisa neden>\n"
                    "veya\n"
                    "DUR: <kisa neden>\n\n"
                    "DUR diyorsan neden yeterli oldugunu yaz, VE yukaridaki OZET/SON "
                    "BULGULAR icinde bu nedeni destekleyen somut bir referans ver. "
                    "DEVAM diyorsan kac tur daha gerektigini yaz."
                )
                try:
                    decision = self._ask(decide_prompt, task_type="chat") or ""
                    decision_stripped = decision.strip()
                    self.on_info(f"   🤔 LLM karari: {decision_stripped[:100]}")
                    log_lines.append(f"Tur {i} LLM karari: {decision_stripped[:120]}")

                    # DUR karari
                    if decision_stripped.upper().startswith("DUR"):
                        log_lines.append(f"Tur {i}: LLM 'DUR' dedi -> durdu")
                        break

                    # DEVAM: <sayi>
                    m_cont = _re.search(r"DEVAM[:\s]+(\d+)", decision_stripped, _re.IGNORECASE)
                    if m_cont:
                        remaining = int(m_cont.group(1))
                        if remaining <= 0:
                            log_lines.append(f"Tur {i}: LLM 'DEVAM: 0' -> durdu")
                            break
                        if i >= remaining + i - 1:  # guvenlik: toplam hard_cap'i gecmesin
                            pass
                        # Kalan tur sayisini logla
                        log_lines.append(f"Tur {i}: LLM {remaining} tur daha dedi")
                except Exception as e:
                    log_lines.append(f"Tur {i}: LLM karar hatasi {e}")

            # Token butcesi
            try:
                if self.stats and self.stats.get("tokens", 0) > getattr(CONFIG, "token_budget", 100000) * 0.85:
                    log_lines.append(f"Tur {i}: token %85 -> durdu")
                    break
            except Exception:
                pass

            # Kullanici durdurma
            if getattr(self, "stop_requested", False):
                log_lines.append(f"Tur {i}: kullanici durdurdu")
                break

        return "\n".join(log_lines)
