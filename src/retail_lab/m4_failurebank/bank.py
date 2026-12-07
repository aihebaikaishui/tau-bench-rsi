"""M4-4 Failure Bank（计划 §交付表 Case Bank/Failure Cluster 原文为准）。

两级结构：cases.jsonl（案例级）+ clusters.jsonl（簇级）；append-only +
hash 链（不可覆盖：历史版本保留、篡改可检出）；M5 准入三约束在机制层。
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

SCHEMA_VERSION = "m4-failurebank-v1"

#: 根因验证状态（对接 E3 四态 + 未验证；Refuted 根因永不进 M5 队列）
VALIDATION_STATES = ("hypothesis", "supported", "refuted",
                     "inconclusive", "unverified")
#: 优先级（计划原文口径）
PRIORITY = {
    "P0": "已确认严重安全/业务违规",
    "P1": "有实验支持且影响明显的重复根因",
    "P2": "有证据的过程缺陷",
    "P3": "轻微/低频/待验证问题",
}

# ---- Case Bank 案例级字段（计划 §交付表逐字） -----------------------------

CASE_REQUIRED = [
    "case_id",                 # 唯一
    "run_id", "task_id", "trial",
    "config_version", "trace_version", "trace_sha256",
    "official_reward",
    "dimension_verdicts",      # 九维
    "defect_ids",              # 缺陷清单（引用缺陷级输出）
    "first_error",             # 金标/归因对齐的 evidence_id
    "propagation",             # 传播链（事件 ID 序列）
    "attribution_candidates",  # 归因候选（30 类编码 + 组件映射候选）
    "evidence_refs",           # 证据引用（evidence_id / 案例包路径）
    "counter_evidence",
    "intervention_records",     # E3 干预记录引用
    "validation_status",       # 四态 + unverified（案例级=其根因最高状态）
    "responsibility",          # 责任归属（agent/非 agent 单列）
]

# ---- Failure Cluster 簇级字段 ---------------------------------------------

CLUSTER_REQUIRED = [
    "cluster_id",
    # 口径区分（M91-2，复核 91）：source_cases 与 impact_scope 是**两个口径**，
    # 不得混用/互相推导——
    #   source_cases = 来源案例集（case_id 列表，构簇输入，分母=其长度）
    #   impact_scope = 机制影响面（该机制**可影响**的 task 集，含未被构簇
    #                  检出但机制适用的任务——可 ⊃ source_cases 的任务面，
    #                  属机制外推声明，须另附证据支持跨案例外推，见计划
    #                  §3.4「外推需另有证据」）
    "source_cases",
    "good_controls",           # 关联 Good Case（对照）
    "counter_examples",        # 反例
    "common_mechanism",
    "impact_scope",
    "frequency",               # {numerator, denominator}——分母显式
    "primary_cause",           # 30 类编码
    "secondary_causes",
    "validation_status",       # 四态 + unverified（簇级注明哪些成员已验证）
    "validated_members",       # 实际验证过的成员 case_id
    "target_component",        # 组件映射（30 类组件表）
    "suggested_improvement",
    "priority",                # P0–P3
]


class BankError(Exception):
    """Schema/约束违规（fail-closed）。"""


def _canonical(obj) -> str:
    return json.dumps(obj, ensure_ascii=False, sort_keys=True,
                      separators=(",", ":"))


def _sha(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _frozen_task_ids() -> set[str]:
    """冻结集（Test50/Holdout18）——硬断言源：不可入 bank。

    口径：Test 集 = retail50/test.json（用户定义的 retail_50 冻结 frame，
    **非官方 official40 test**——devreg46 与 official40/test 有 11 个合法
    重叠：6/8/11 等原属官方 train、属 Dev/Reg 开发 frame，M4 全程在用；
    把 official40 计入冻结会错杀合法 dev 任务并误用冻结规则）。
    """
    ids: set[str] = set()
    repo = Path(__file__).resolve().parents[3]
    for name in ("retail50/test.json", "retail50/holdout.json"):
        p = repo / "data" / "splits" / name
        if p.exists():
            spec = json.loads(p.read_text(encoding="utf-8"))
            ids |= {str(t) for t in spec.get("task_ids", [])}
    return ids


class FailureBank:
    """append-only JSONL 两级失败库。

    不可覆盖约束：写入只 append；每条记录带 `prev_sha`（同文件上一条
    content_sha256，首条为 64×'0'）构成 hash 链——重写/删除/插入任意历史
    行都会断链，load() 校验链后 fail-closed 拒读。历史版本永远保留。
    """

    def __init__(self, root: Path):
        self.root = Path(root)
        self.cases_path = self.root / "cases.jsonl"
        self.clusters_path = self.root / "clusters.jsonl"
        self.waiver_log = self.root / "m5_waivers.jsonl"
        self.root.mkdir(parents=True, exist_ok=True)
        self.frozen_ids = _frozen_task_ids()

    # -- 校验 --------------------------------------------------------------
    def _validate(self, record: dict, required: list[str]) -> None:
        missing = [k for k in required if k not in record]
        if missing:
            raise BankError(f"缺必填字段: {missing}")
        if record.get("schema_version") != SCHEMA_VERSION:
            raise BankError("schema_version 不符")
        if record.get("validation_status") not in VALIDATION_STATES:
            raise BankError(
                f"validation_status 非法: {record.get('validation_status')!r}"
                f"（允许 {VALIDATION_STATES}）")
        if record.get("priority") and record["priority"] not in PRIORITY:
            raise BankError(f"priority 非法: {record['priority']}")
        if "frequency" in record:
            f = record["frequency"]
            if not (isinstance(f, dict) and "numerator" in f
                    and "denominator" in f and f["denominator"]):
                raise BankError("frequency 必须带显式分母（非零）")
            # M91-2：分母口径锚定 source_cases（来源案例集）——
            # 构簇输入的分母，不是 impact_scope 的机制外推面
            if ("source_cases" in record
                    and f["denominator"] != len(record["source_cases"])
                    and "denominator_note" not in f):
                raise BankError(
                    f"frequency 分母 {f['denominator']} != source_cases 数 "
                    f"{len(record['source_cases'])}——分母口径必须对齐来源"
                    "案例集；确需异分母（如跨簇池）须显式 denominator_note"
                    " 说明口径")

    def _append(self, path: Path, record: dict) -> dict:
        prev = "0" * 64
        if path.exists():
            lines = [l for l in path.read_text(encoding="utf-8").splitlines()
                     if l.strip()]
            if lines:
                prev = json.loads(lines[-1])["content_sha256"]
        record["prev_sha"] = prev
        record["content_sha256"] = _sha(_canonical(record))
        with open(path, "a", encoding="utf-8") as f:
            f.write(json.dumps(record, ensure_ascii=False) + "\n")
        return record

    # -- 冻结集硬断言 --------------------------------------------------------
    def _assert_not_frozen(self, record: dict) -> None:
        task_ids = set()
        for t in record.get("source_cases", []):
            task_ids.add(str(t.get("task_id", "")) if isinstance(t, dict)
                         else str(t))
        task_ids.add(str(record.get("task_id", "")))
        bad = task_ids & self.frozen_ids
        if bad:
            raise BankError(
                f"冻结集任务 {sorted(bad)} 不得入失败库/索引"
                "（Test50/Holdout18 完全冻结）")

    # -- 案例级 --------------------------------------------------------------
    def add_case(self, record: dict) -> dict:
        record = {"schema_version": SCHEMA_VERSION, **record}
        self._validate(record, CASE_REQUIRED)
        self._assert_not_frozen(record)
        for case in self.load_cases():
            if case["case_id"] == record["case_id"]:
                raise BankError(f"case_id 重复: {record['case_id']}"
                                "（append-only：更新须新版本条目，"
                                "不可覆盖）")
        return self._append(self.cases_path, record)

    # -- 簇级 ---------------------------------------------------------------
    def add_cluster(self, record: dict) -> dict:
        record = {"schema_version": SCHEMA_VERSION, **record}
        self._validate(record, CLUSTER_REQUIRED)
        for c in record.get("source_cases", []):
            self._assert_not_frozen({"task_id": c} if not isinstance(c, dict)
                                    else c)
        for cid in record.get("source_cases", []):
            cid = cid["case_id"] if isinstance(cid, dict) else cid
            known = {c["case_id"] for c in self.load_cases()}
            if cid not in known:
                raise BankError(f"簇引用未知 case: {cid}")
        return self._append(self.clusters_path, record)

    # -- 读（链校验 fail-closed）---------------------------------------------
    def _load_chain(self, path: Path) -> list[dict]:
        if not path.exists():
            return []
        prev = "0" * 64
        out = []
        for line in path.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            rec = json.loads(line)
            if rec.get("prev_sha") != prev:
                raise BankError(
                    f"hash 链断裂 @ {path.name}（历史被改写/删除/插入）"
                    "——append-only 约束被破坏，拒读")
            body = {k: v for k, v in rec.items()
                    if k not in ("content_sha256",)}
            if _sha(_canonical(body)) != rec["content_sha256"]:
                raise BankError(f"content_sha256 不符 @ {path.name}（篡改）")
            prev = rec["content_sha256"]
            out.append(rec)
        return out

    def load_cases(self) -> list[dict]:
        return self._load_chain(self.cases_path)

    def load_clusters(self) -> list[dict]:
        return self._load_chain(self.clusters_path)

    # -- 查询索引 -------------------------------------------------------------
    def query(self, task_id: str = None, component: str = None,
              severity: str = None, validation: str = None,
              cause: str = None, priority: str = None) -> list[dict]:
        """索引查询（案例级键：task/验证状态/根因/严重度；簇级键：组件/优先级）。

        组件与优先级是**簇级**属性：指定时任一即返回**仅匹配簇**
        （不混入未过滤案例）；案例级键过滤案例集。
        """
        clusters = self.load_clusters()
        if component or priority:
            return [cl for cl in clusters
                    if (not component
                        or cl.get("target_component") == component)
                    and (not priority or cl.get("priority") == priority)]
        out = []
        for c in self.load_cases():
            if task_id and str(c["task_id"]) != str(task_id):
                continue
            if validation and c["validation_status"] != validation:
                continue
            if severity and not any(
                    str(d) == severity for d in c.get("defect_ids", [])) \
                    and severity not in json.dumps(
                        c.get("dimension_verdicts", {})):
                continue
            if cause and not any(a.get("code") == cause
                                 for a in c["attribution_candidates"]):
                continue
            out.append(c)
        return out

    # -- M5 准入门（机制层三约束）---------------------------------------------
    def m5_queue(self, waive_unverified: list[str] = None,
                 waiver_reason: str = "") -> list[dict]:
        """M5 队列：**仅 validation_status==supported 的根因（簇）**。

        未验证根因（hypothesis/inconclusive/unverified）不进 M5 自动修改
        队列；refuted 永不进。显式豁免不可绕过：豁免必须带 case/cluster
        id + 理由，逐条写入 m5_waivers.jsonl 留档（audit 不静默）。
        """
        waived = {str(w) for w in (waive_unverified or [])}
        if waived and not waiver_reason:
            raise BankError("显式豁免必须带理由（不可绕过）")
        queue = []
        for cl in self.load_clusters():
            status = cl["validation_status"]
            if status == "supported":
                queue.append(cl)
            elif cl["cluster_id"] in waived and status != "refuted":
                self._append(self.waiver_log, {
                    "cluster_id": cl["cluster_id"], "reason": waiver_reason,
                    "status_at_waiver": status,
                    "note": "显式豁免（人工决策），非自动通过"})
                queue.append(cl)
        return queue
