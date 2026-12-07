"""M4-4 Failure Bank 包。bank=两级 JSONL + Schema 校验 + 索引 + M5 准入门。"""
from retail_lab.m4_failurebank.bank import (  # noqa: F401
    BankError,
    FailureBank,
    PRIORITY,
    SCHEMA_VERSION,
    VALIDATION_STATES,
)
