#!/bin/bash
# M2-6 拆模块 LOO 启动器
# 用法: bash experiments/m2-6-logs/run_loo.sh dc|sk
set -euo pipefail
cd /Users/ghhe/Projects/my_github/retail-agent-evolution-lab

GROUP="$1"
case "$GROUP" in
  dc) EXP=m2-6-loo-dc; ENH=B4_minus_dynamic_context; CAP=29.0 ;;
  sk) EXP=m2-6-loo-sk; ENH=B4_minus_skills;          CAP=32.4 ;;
  *) echo "usage: $0 dc|sk" >&2; exit 2 ;;
esac

KARE_GATEWAY_KEY=$(grep -m1 '^KARE_GATEWAY_KEY=' "$HOME/Projects/my_github/kare_harness/.env" | cut -d= -f2- | tr -d '"')
export KARE_GATEWAY_KEY

exec .venv/bin/python scripts/run_trace.py \
  --exp-id "$EXP" --group B --mode experiment --subset dev \
  --task-ids 0 2 3 4 5 7 24 27 31 43 44 46 57 61 67 69 72 76 82 87 90 93 94 96 99 101 106 108 109 111 \
  --allow-partial --num-trials 1 --max-steps 200 --seed 20261124 \
  --agent enhanced --enhanced-group "$ENH" \
  --llm-agent openai/global.moonshotai.kimi-k3 --llm-user anthropic/zai.glm-5 \
  --agent-reasoning-effort none --agent-max-tokens 4096 \
  --user-max-tokens 1024 --judge-max-tokens 1024 --max-errors 10 \
  --api-base http://127.0.0.1:8787 --budget-cap-cny "$CAP"
