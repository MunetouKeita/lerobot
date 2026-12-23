年末年始の自動実験（vla3dsg/results/seminar/winter-auto/README.md）の、毎朝の確認です。ユーザーは不在です。日本語で、次を行ってください。

1. 6000ada（`ssh munetou-6000ada`、リポジトリは /home/munetou/lerobot）で、次を確かめる
   - `vla3dsg/results/seminar/winter-auto/status.log` の最後の 40 行と、FAIL・WAIT の行
   - キューが動いているか（`flock -n vla3dsg/results/seminar/winter-auto/logs/run.lock true` が失敗すれば動いている）、`logs/finished` があるか
   - 失敗した工程があれば、その工程のログ（`logs/eval_gpu*.log`、`vla3dsg/results/<実験>/logs/train_*.log`）の最後
   - `nvidia-smi`（キューが使っている GPU（status.log の GPU の行）の使用状況と、他の利用者のプロセス）と、`df -h /home`（空きが 60GB を切っていないか）
2. キューが止まっていて `logs/finished` もなければ、起動し直す:
   `ssh munetou-6000ada 'cd /home/munetou/lerobot && setsid vla3dsg/results/seminar/winter-auto/run.sh >> vla3dsg/results/seminar/winter-auto/logs/run.log 2>&1 < /dev/null &'`
3. 研究室の PC の `vla3dsg/results/seminar/winter-auto/claude_check.md` の先頭に、今日の日付の節を足す（古い節は消さない）。書くこと: 進み具合（終わったモデル、今の工程）、異常（FAIL・長い WAIT・ディスク・同じ工程の繰り返し）と、その原因の見立て、行ったこと（起動し直したかどうか）、ユーザーが戻ったときに判断が要ること
4. `bash vla3dsg/scripts/sync_gdrive.sh` で Google ドライブへ写す

してはいけないこと: コードや設定の変更、ファイル・チェックポイントの削除、GPU を 3 枚以上使うこと、sudo、git のコミット・push、学習や評価を手で始めること（起動し直す 2 だけはよい）。原因が分からないことは、推測で書かず「分からない」と書く。
