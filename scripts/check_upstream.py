#!/usr/bin/env python3
"""自检：上游克隆是否存在、commit 是否等于锁定值、工作树是否干净。

退出码：0 = 通过；2 = 上游缺失或 commit 不符（锁定值见 pyproject.toml
`[tool.retail-lab.upstream]`）；1 = 其它错误。
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from retail_lab.upstream import (  # noqa: E402
    UPSTREAM_DIR,
    UpstreamLockError,
    ensure_locked,
    locked_commit,
)


def main() -> int:
    print(f"upstream: {UPSTREAM_DIR}")
    print(f"locked  : {locked_commit()}")
    try:
        actual = ensure_locked(UPSTREAM_DIR)
    except UpstreamLockError as exc:
        print(f"FAIL: {exc}", file=sys.stderr)
        return 2
    except Exception as exc:  # noqa: BLE001 - 自检脚本，任何异常都如实报出
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1
    print(f"actual  : {actual}")
    print("OK: 上游版本与工作树均符合锁定")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
