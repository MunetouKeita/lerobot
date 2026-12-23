#!/bin/bash
# 年末年始の自動実験の毎朝の確認（研究室の PC の cron から 1 日 1 回）。Claude は使わない（API の利用制限と関係なく動く）。
# 1. 6000ada から結果（summary.json など。動画・チェックポイントは除く）をこのリポジトリへ写す
# 2. キューが止まっていて終わってもいなければ、6000ada で起動し直す（6000ada の cron も 30 分ごとに起動している）
# 3. 進み具合（results/seminar/winter-auto/progress.md）を書き、Google ドライブへ写す
#   0 9 * * * /home/common/github/lerobot/vla3dsg/scripts/winter_status.sh >> /home/common/github/lerobot/vla3dsg/tmp/winter/status_cron.log 2>&1
cd "$(dirname "$0")/../.." || exit 1
export PATH=$HOME/.local/bin:/usr/local/bin:/usr/bin:/bin
HOST=munetou-6000ada
RREPO=/home/munetou/lerobot
REC=vla3dsg/results/seminar/winter-auto
echo "=== $(date '+%F %T')"
for d in s1-l1-spatial-sel s1-l2-spatial-next-nonum-sel s1-l3-spatial-tray-sel; do
  ssh $HOST "[ -d $RREPO/vla3dsg/results/$d ]" || continue  # まだ始まっていない実験
  rsync -a --exclude videos/ --exclude '*.mp4' --exclude eval.log --exclude 'logs/' $HOST:$RREPO/vla3dsg/results/$d/ vla3dsg/results/$d/ || echo "rsync 失敗: $d"
done
rsync -a $HOST:$RREPO/$REC/status.log $REC/status.log 2>/dev/null
running=$(ssh $HOST "cd $RREPO && if [ -f $REC/logs/finished ]; then echo finished; elif flock -n $REC/logs/run.lock true; then echo stopped; else echo running; fi")
echo "queue: $running"
if [ "$running" = stopped ]; then
  ssh $HOST "cd $RREPO && setsid $REC/run.sh >> $REC/logs/run.log 2>&1 < /dev/null &" && echo "restarted"
fi
nas=$(ssh $HOST '~/.local/bin/rclone size nas:share/munetouDB/VLA-3DSG 2>/dev/null | grep "Total size" | sed "s/Total size: //"')
uv run --no-sync python vla3dsg/scripts/winter_report.py --nas-usage "${nas:-不明}（キュー: $running）"
bash vla3dsg/scripts/sync_gdrive.sh 2>&1 | tail -1
