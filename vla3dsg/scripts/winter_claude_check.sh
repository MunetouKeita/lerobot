#!/bin/bash
# 年末年始の自動実験の毎朝の確認を、Claude（claude -p）に行わせる（研究室の PC の cron から 1 日 1 回）。
# 指示は results/seminar/winter-auto/claude_check_prompt.md。利用制限などで失敗しても、実験（6000ada の run.sh）は止まらない。
# 長期間の無人実行用のトークン（claude setup-token で発行）があれば、~/.config/claude-cron/oauth_token（権限 600）から読む。
#   0 10 * * * /home/common/github/lerobot/vla3dsg/scripts/winter_claude_check.sh >> /home/common/github/lerobot/vla3dsg/tmp/winter/claude_cron.log 2>&1
cd "$(dirname "$0")/../.." || exit 1
export PATH=$HOME/.local/bin:/usr/local/bin:/usr/bin:/bin
TOKEN_FILE=$HOME/.config/claude-cron/oauth_token
[ -f "$TOKEN_FILE" ] && CLAUDE_CODE_OAUTH_TOKEN=$(cat "$TOKEN_FILE") && export CLAUDE_CODE_OAUTH_TOKEN
echo "=== $(date '+%F %T')"
timeout 1800 claude -p "$(cat vla3dsg/results/seminar/winter-auto/claude_check_prompt.md)" \
  --allowedTools "Bash(ssh munetou-6000ada:*)" "Bash(bash vla3dsg/scripts/sync_gdrive.sh)" "Read" \
  "Edit(vla3dsg/results/seminar/winter-auto/claude_check.md)" "Write(vla3dsg/results/seminar/winter-auto/claude_check.md)" 2>&1 | tail -30
echo "exit ${PIPESTATUS[0]}"
