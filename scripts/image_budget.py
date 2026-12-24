"""画像の予算（2026-12-21 から vertex_meter.py に一本化。このファイルは古い呼び名の入口だけ）。

使い方：python3 scripts/image_budget.py [YYYY-MM]   → vertex_meter.py と同じ表示
計算・記録・上限の判定は、すべて scripts/vertex_meter.py（社則7-2）。ここでは数えない（二重に数えない）。
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from vertex_meter import budget, check, spend, estimate_yen  # noqa: F401

if __name__ == "__main__":
    import runpy
    runpy.run_module("vertex_meter", run_name="__main__")
