# 上游补丁留档（当前一条都不 apply）

`0001-judge-glm5.patch`（sha256 `9838658deaa4670307a9f714b35c72a315021712e15497dadd088b8b9219e48f`）

**不采用**。judge 换模型改走运行时覆盖：`src/retail_lab/judge.py`（ADR-0008，`docs/DESIGN.md` §6）。
保留它只为两件事：① 记录「曾经打算 patch `src/tau2/config.py:49-50`」以及当时的 diff；
② 万一将来运行时覆盖被上游重构打断，可照着它回退到文件 patch（届时必须先走 PLAN_CHANGES 并放宽
`ensure_locked()` 的门禁，不能两者并存）。
