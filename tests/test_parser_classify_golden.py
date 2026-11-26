"""P10: parser.classify altın kayıt kilidi (tests/golden/parser_classify.json, bölmeden ÖNCE eski kodda üretildi).
Sıra duyarlı öncelik zinciri: bölme/yeniden sıralama bu tabloyu bozmamalı."""
import json
from pathlib import Path

import pytest

from agent.parser import classify

GOLDEN = json.loads((Path(__file__).parent / "golden" / "parser_classify.json").read_text(encoding="utf-8"))


@pytest.mark.parametrize("case", GOLDEN, ids=[f"{i:03d}" for i in range(len(GOLDEN))])
def test_classify_altin_kayit(case):
    p = classify(case["in"])
    assert (p.kind.value, p.content, p.raw is not None) == (case["kind"], case["content"], case["raw_set"]), case["in"]


def test_derlem_tum_turleri_kapsar():
    kinds = {c["kind"] for c in GOLDEN}
    assert {"command", "chat", "done", "memory", "tool", "empty", "self_edit", "self_read", "self_test", "read_range"} <= kinds
