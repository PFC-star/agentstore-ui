#!/usr/bin/env bash
# 组装完整 PRD：FRONT + CH1..CH7 + APPENDIX
set -eu
BASE="/Users/panfuchang.1/Downloads/agentstore-ui"
SRC="$BASE/原型/.prd_research"
OUT="$BASE/项目管理/DevKit产品PRD.md"

# 检查所有章节到位
missing=""
for f in FRONT CH1 CH2 CH3 CH4 CH5 CH6 CH7 APPENDIX; do
  if [ ! -f "$SRC/$f.md" ]; then
    missing="$missing $f.md"
  fi
done
if [ -n "$missing" ]; then
  echo "⚠️  缺失章节:$missing"
  echo "尚有 agent 在跑，不组装"
  exit 1
fi

# 拼装（用两个空行分隔）
{
  cat "$SRC/FRONT.md"
  echo; echo
  cat "$SRC/CH1.md"
  echo; echo
  cat "$SRC/CH2.md"
  echo; echo
  cat "$SRC/CH3.md"
  echo; echo
  cat "$SRC/CH4.md"
  echo; echo
  cat "$SRC/CH5.md"
  echo; echo
  cat "$SRC/CH6.md"
  echo; echo
  cat "$SRC/CH7.md"
  echo; echo
  cat "$SRC/APPENDIX.md"
} > "$OUT"

# 校验：mojibake、长度
mojibake=$(grep -c "�" "$OUT" || true)
lines=$(wc -l < "$OUT")
chars=$(wc -c < "$OUT")
echo "==== 组装完成 ===="
echo "  文件: $OUT"
echo "  行数: $lines"
echo "  字符: $chars"
echo "  mojibake: $mojibake"
echo
echo "==== 章节标题 (##) ===="
grep -nE '^#{1,2} ' "$OUT" | head -30
