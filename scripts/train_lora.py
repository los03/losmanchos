"""LoRA ince ayar: damitma verisi (tools.distill export) -> kucuk acik model. COLAB/KAGGLE GPU'DA CALISIR,
telefonda DEGIL. Sandbox'ta SADECE veri dogrulama kismi test edildi; egitim kismi GERCEK GPU'DA DENENMEDI
(TRL/PEFT surumleri hizli degisir: hata alirsan once surumlere bak).

Hazirlik (Colab hucresi):
    !pip install -q "transformers>=4.45" "trl>=0.12" "peft>=0.13" datasets accelerate
Kullanim:
    python scripts/train_lora.py --data sft.jsonl --out out --base Qwen/Qwen2.5-1.5B-Instruct
Sonra GGUF'a cevir (llama.cpp deposunda):
    python convert_hf_to_gguf.py out/merged --outfile los-f16.gguf
    ./llama-quantize los-f16.gguf los-q4_k_m.gguf Q4_K_M
ve los-q4_k_m.gguf'u telefona indir (scripts/local_model.sh).
"""
import argparse
import json
import sys

ROLES = ("system", "user", "assistant")


def validate_row(d, lineno=0):
    """messages: [system?, user, assistant], hepsi bos olmayan metin. Hata -> ValueError."""
    m = d.get("messages") if isinstance(d, dict) else None
    if not isinstance(m, list) or len(m) not in (2, 3):
        raise ValueError(f"satir {lineno}: messages 2 ya da 3 elemanli liste olmali")
    roles = [x.get("role") for x in m]
    want = ["user", "assistant"] if len(m) == 2 else ["system", "user", "assistant"]
    if roles != want:
        raise ValueError(f"satir {lineno}: roller {want} olmali, bulundu {roles}")
    for x in m:
        if not isinstance(x.get("content"), str) or not x["content"].strip():
            raise ValueError(f"satir {lineno}: bos icerik ({x.get('role')})")


def load_rows(path):
    rows = []
    with open(path, encoding="utf-8") as f:
        for i, line in enumerate(f, 1):
            line = line.strip()
            if not line:
                continue
            d = json.loads(line)
            validate_row(d, i)
            rows.append({"messages": d["messages"]})
    return rows


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--data", required=True, help="python -m tools.distill export ile uretilen jsonl")
    ap.add_argument("--out", default="out")
    ap.add_argument("--base", default="Qwen/Qwen2.5-1.5B-Instruct")
    ap.add_argument("--epochs", type=float, default=2.0)
    ap.add_argument("--lr", type=float, default=2e-4)
    ap.add_argument("--batch", type=int, default=4)
    ap.add_argument("--accum", type=int, default=4)
    ap.add_argument("--max-len", type=int, default=2048)
    ap.add_argument("--rank", type=int, default=16)
    ap.add_argument("--min-rows", type=int, default=200,
                    help="bundan az ornekle egitme (asiri uyum; dogrulama icin --min-rows 1)")
    ap.add_argument("--check-only", action="store_true", help="sadece veriyi dogrula, egitme")
    a = ap.parse_args(argv)

    rows = load_rows(a.data)
    print(f"{len(rows)} ornek gecerli")
    if a.check_only:
        return 0
    if len(rows) < a.min_rows:
        print(f"HATA: {len(rows)} < --min-rows {a.min_rows}. Daha cok 'good' veri biriktir "
              f"(python -m tools.distill stats).", file=sys.stderr)
        return 2

    import torch
    from datasets import Dataset
    from peft import AutoPeftModelForCausalLM, LoraConfig
    from transformers import AutoTokenizer
    from trl import SFTConfig, SFTTrainer

    tok = AutoTokenizer.from_pretrained(a.base)
    ds = Dataset.from_list(rows)
    bf16 = torch.cuda.is_available() and torch.cuda.is_bf16_supported()
    kw = dict(output_dir=f"{a.out}/run", num_train_epochs=a.epochs, learning_rate=a.lr,
              per_device_train_batch_size=a.batch, gradient_accumulation_steps=a.accum,
              logging_steps=10, save_strategy="no", bf16=bf16, fp16=not bf16 and torch.cuda.is_available(),
              report_to=[])
    try:
        cfg = SFTConfig(max_length=a.max_len, **kw)           # yeni TRL
    except TypeError:
        cfg = SFTConfig(max_seq_length=a.max_len, **kw)       # eski TRL
    lora = LoraConfig(r=a.rank, lora_alpha=2 * a.rank, lora_dropout=0.05,
                      target_modules="all-linear", task_type="CAUSAL_LM")
    trainer = SFTTrainer(model=a.base, train_dataset=ds, args=cfg, peft_config=lora,
                         processing_class=tok)
    trainer.train()
    trainer.save_model(f"{a.out}/adapter")

    # CPU'da float16 merge bazen sorun cikarir; CUDA yoksa float32 kullan.
    _dtype = torch.bfloat16 if bf16 else (torch.float16 if torch.cuda.is_available() else torch.float32)
    m = AutoPeftModelForCausalLM.from_pretrained(f"{a.out}/adapter", torch_dtype=_dtype)
    m = m.merge_and_unload()
    m.save_pretrained(f"{a.out}/merged")
    tok.save_pretrained(f"{a.out}/merged")
    print(f"\nHazir: {a.out}/merged . Simdi GGUF'a cevir (dosya basindaki yonerge).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
