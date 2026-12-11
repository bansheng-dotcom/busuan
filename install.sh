#!/usr/bin/env bash
# 安装爻狐涂知技能到技能目录
# 用法: ./install.sh [user|project]
set -euo pipefail

SCOPE="${1:-user}"
REPO="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
SRC="$REPO/爻狐涂知"

if [ ! -d "$SRC" ]; then
  echo "未找到技能目录: $SRC" >&2
  exit 1
fi

if [ "$SCOPE" = "user" ]; then
  DEST="$HOME/.trae-cn/skills/yaohu-tuzhi"
else
  DEST="$(pwd)/.claude/skills/yaohu-tuzhi"
fi

mkdir -p "$(dirname "$DEST")"
if [ -e "$DEST" ] || [ -L "$DEST" ]; then
  echo "已存在，先移除旧链接/副本: $DEST"
  rm -rf "$DEST"
fi

cp -R "$SRC" "$DEST"
echo "已安装到: $DEST"
echo "验证: python \"$DEST/scripts/cast.py\" xiaoliuren"
