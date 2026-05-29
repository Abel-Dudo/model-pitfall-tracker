#!/usr/bin/env bash
# Smoke test — 端到端验证 CLI 闭环
# 跑法: bash tests/smoke_test.sh
# 退出码: 0 = 全过, 非 0 = 某步失败

set -euo pipefail

REPO_DIR="$(cd "$(dirname "$0")/.." && pwd)"
CLI="$REPO_DIR/cli/model-pitfall.py"
TEST_MODEL="smoke-test-model-$$"

echo "=== smoke test ==="
echo "CLI:       $CLI"
echo "test model: $TEST_MODEL"
echo

# 用临时 HOME 跑（不污染真档案）
TMPHOME=$(mktemp -d)
trap "rm -rf $TMPHOME" EXIT

run() {
    HOME="$TMPHOME" python3 "$CLI" "$@"
}

echo "=== 1. log 三条不同 category ==="
run log --model "$TEST_MODEL" --tool hermes --category tool_loop \
    --lesson "工具失败两次后停下来诊断" --context "patch 反复失败时"

run log --model "$TEST_MODEL" --tool hermes --category premature_action \
    --lesson "动手前先读懂当前文件状态" --context "改 config.yaml 时"

run log --model "$TEST_MODEL" --tool claude-code --category format_drift \
    --lesson "tool_use ID 用新 UUID 不要复用历史" --context "tool_use ID 命名时"

echo
echo "=== 2. list ==="
run list

echo
echo "=== 3. show ==="
run show --model "$TEST_MODEL"

echo
echo "=== 4. inject 不存在的模型 — silent 模式 ==="
if run inject --model "nonexistent-$$" --silent; then
    echo "  ✓ silent 模式正确退出 0"
else
    echo "  ✗ silent 模式应该返回 0"
    exit 1
fi

echo
echo "=== 5. 验证文件结构 ==="
INC_PATH="$TMPHOME/.model-pitfalls/$TEST_MODEL/incidents.jsonl"
IDX_PATH="$TMPHOME/.model-pitfalls/index.json"
[ -f "$INC_PATH" ] || { echo "✗ incidents.jsonl 缺失"; exit 1; }
[ -f "$IDX_PATH" ] || { echo "✗ index.json 缺失"; exit 1; }

NUM_INCIDENTS=$(wc -l < "$INC_PATH")
[ "$NUM_INCIDENTS" -eq 3 ] || { echo "✗ 期望 3 条 incident，实际 $NUM_INCIDENTS"; exit 1; }
echo "  ✓ incidents.jsonl 有 3 行"

echo
echo "=== 6. status ==="
run status

echo
echo "=== ALL PASS ==="
echo
echo "未测试（需要真 LLM 和网络，跳过）:"
echo "  - generate 子命令（要调 LLM）"
echo "  - inject 含有 harness 的内容（依赖 generate）"
echo "  - 在真 LLM 下泛化产物的质量"
