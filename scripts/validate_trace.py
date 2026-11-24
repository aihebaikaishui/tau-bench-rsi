#!/usr/bin/env python
"""`validate_trace` 入口（DESIGN §5.9）：`python scripts/validate_trace.py trace.jsonl [--frozen frozen.json]`。

薄包装，逻辑在 `retail_lab.trace`：这样测试能直接 import，脚本只管退出码。
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from retail_lab.trace import main  # noqa: E402

if __name__ == "__main__":
    raise SystemExit(main())
