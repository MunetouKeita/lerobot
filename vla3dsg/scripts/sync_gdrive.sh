#!/usr/bin/env bash
# リポジトリを Google ドライブへ一方向で写す（Windows の PC から読むため）。
# ドライブ側は読むだけ。sync なので、ドライブ側だけにあるファイルは消え、このリポジトリと同じ内容になる。
# データセット・チェックポイント・仮想環境・ログ・秘密の情報は写さない。
#
# 使い方（リポジトリのルートで）:
#   bash vla3dsg/scripts/sync_gdrive.sh            # 写す
#   bash vla3dsg/scripts/sync_gdrive.sh --dry-run  # 何が変わるかだけを見る
set -euo pipefail

REMOTE="gdrive:研究/VLA-3DSG/lerobot"   # 写し先（rclone のリモート名とフォルダ）
ROOT="$(git -C "$(dirname "$0")" rev-parse --show-toplevel)"
cd "$ROOT"

FILTER="$(mktemp)"
INFO="$(mktemp)"
trap 'rm -f "$FILTER" "$INFO"' EXIT

cat > "$FILTER" <<'EOF'
- /SYNC_INFO.txt
- /.git/**
- /.venv/**
- /outputs/**
- /.ruff_cache/**
- /.vscode/**
- /vla3dsg/data/**
- /vla3dsg/tmp/**
- **/logs/**
- **/__pycache__/**
- **/.pytest_cache/**
- .env
- .env.*
- /.claude/settings.local.json
EOF

{
  echo "写した日時: $(date '+%Y-%m-%d %H:%M %Z')"
  echo "写し元: 研究室の PC の lerobot リポジトリ（ブランチ $(git branch --show-current)）"
  echo "git のコミット: $(git log -1 --format='%h %s')"
  echo "このフォルダは研究室の PC からの一方向の写し。読むだけで、書き換えない（次に写すときに上書きされる）。"
  echo "除いたもの: .git .venv outputs（チェックポイント） vla3dsg/data（データセット） vla3dsg/tmp logs __pycache__ .env .vscode"
  echo
  echo "未コミットのファイル:"
  git status --short
} > "$INFO"

# シンボリックリンクは写さない（警告だけ出るので消す）
rclone sync . "$REMOTE" --filter-from "$FILTER" --transfers 16 --checkers 32 --stats 0 "$@" 2>&1 \
  | grep -v "Can't follow symlink" || true
if [[ " $* " != *" --dry-run "* ]]; then
  rclone copyto "$INFO" "$REMOTE/SYNC_INFO.txt"
  echo "写し終わり: $REMOTE"
fi
