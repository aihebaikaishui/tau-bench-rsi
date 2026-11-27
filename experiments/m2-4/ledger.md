# M2-4 成本台账（Evaluator 维护，USD）

预算：M2-4 ≤$75；单组硬停 $18.6；M2 总盘硬停 $74.5（Chief m00383）。
运行前 M2 已花 $3.0852413（M0–M3 全部）。

| 项 | run_id | 状态 | 成本 | 备注 |
|---|---|---|---|---|
| B1 首次启动（cap ¥141.0） | 20261127T005121Z-m2-4-b1-294c2d5b | ABORTED（sig15，主动停） | $0.0706325 | 改用 $18.6 硬停重启；仅 1 条 scored，产物在 `experiments/m2-4-b1-aborted-sig15/` |
| B1 首跑 | 20261127T005243Z-m2-4-b1-0a83fd88 | ABORTED（59/150，`--max-errors 1` 致 7 条 too_many_errors） | $4.8178846 | 作废，见 EXPERIMENTS.md §20.1 |
| B1 重跑（主） | 20261127T014634Z-m2-4-b1-aba4fbea | 149/150（cap 触顶停，缺 task112 trial2；全部 user_stop，0 infra/error） | $13.7329190 | trace sha `1145d774…9884`；E-V11 完整性自校验失败 |
| B1 补充 run（task112×3） | 20261127T042025Z-m2-4-b1-task112-28d40386 | 3/3 scored，0 infra/error；cap ¥2.5 实际 ¥3.44（超 $0.129） | $0.4742269 | 长对话单价约均值 2 倍；trace sha `f76c300b…1f15` |
| B1 合并（最终） | 20261127T014634Z-m2-4-b1-aba4fbea | **150/150 scored**，0 infra/error/judge_error，validate OK | **$13.8181696**（记录口径，单价 $0.09212/cell） | 合并 trace sha `9deae77d…af1c`；见 `experiments/m2-4-b1-merged/MERGE.md`；复核 43 MAJOR 修正后 |
| B1 实花合计 | — | — | **$19.0956630** | = $4.8885 + $13.7329190 + $0.4742269；其中被丢弃的 task112 trial0/1 $0.3889763 不进合并 trace 汇总 |
| B2 首次启动（cap ¥134.85） | 20261127T042823Z-m2-4-b2-959b5b00 | ABORTED（sig15，改 cap 前主动停，0 格） | $0 | 归档 `experiments/m2-4-b2-aborted-cap186/`；改用 $18.4 重启（Chief m00709） |
| B2 | 20261127T042907Z-m2-4-b2-38ea008b | 149/150（cap 触顶，缺 task112 trial2；0 infra/error；全部 scored） | $18.5365817 | cap ¥133.4，实际 ¥134.39；单价 **$0.12440/cell**；mean reward 0.8389（n=149）；frozen `code.project_commit=d9482edb`；trace sha `0cd3f493…622b`（E-V11 缺 1 格） |
| B2 补格前中止（无 key） | — | ABORTED（`KARE_GATEWAY_KEY` 未注入，启动即退，0 格） | $0 | 空目录已删 |
| B2 补格中止（网关 401→400 级联） | 20261127T103223Z-m2-4-b2-task112-f81935cd | ABORTED（0 scored，2 records） | $0 | 旧口令 `DSH_SECRET_KARE_GATEWAY_KEY` 被网关拒（401），见 §20.3；归档 `experiments/m2-4-b2-task112-aborted-gw400*` |
| B2 补充 run（task112×3） | 20261127T103558Z-m2-4-b2-task112-7c1b4df1 | 3/3 scored，reward 全 1.0，0 infra/error，0 judge 调用 | $0.7665058 | cap ¥7.25（$1.0）内；trace sha `f144e76b…a4c1` |
| B2 合并（最终） | 20261127T042907Z-m2-4-b2-38ea008b | **150/150 scored**，0 infra/error/judge_error，validate OK | **$18.7468226**（记录口径，$0.12498/cell） | 合并 sha `26d1349e…a951`；mean reward 0.8467（n=150）；见 `experiments/m2-4-b2-merged/MERGE.md` |
| B2 实花合计 | — | — | **$19.3030875** | = $18.5365817 + $0.7665058；丢弃的 task112 t0/t1 $0.5563 只计实花 |
| B3 全量 | 20261127T104318Z-m2-4-b3-821538fc | **150/150 scored**，0 infra/error/judge_error，未触顶，validate OK | **$19.3955906**（记录口径 = 实花，$0.129304/cell） | cap ¥148.6（$20.5）；mean reward 0.8133（n=150）；sha `ecb8635d…75bd`；48 judge calls / 0 retry |
| B4 全量 | 20261127T133049Z-m2-4-b4-4f7c9ef5 | **150/150 scored**，0 infra/error/judge_error，未触顶，validate OK | **$19.1084579**（记录口径 = 实花，$0.12739/cell） | cap ¥148.6（$20.5）；mean 0.8133（n=150）；sha `8b9e6501…f658` |
| **M2-4 合计** | — | B1–B4 各 150/150 | **实花 $76.9028 / $81**；记录口径 $71.0690 | 四组 0 infra、0 触顶 |
