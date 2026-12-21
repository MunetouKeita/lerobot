#!/bin/bash
# 段階 1・レベル 3 のやり直し（s1-l3-spatial-tray）: 学習していない関係と物体の組み合わせの SG を読めるか。
# s1-l3-spatial では、ラメキンの上のボウルが中心から 3.7cm ずれて乗り、画像では「ラメキンの隣」にも見えた（箱は小さく A の下に隠れた）。
# そこで、ボウル A を皿の上、ボウル B をコンロの上に置き（どちらも台がボウルの下からはみ出して見える）、皿とコンロを左右に隣り合わせにする。
# 行き先は木のトレー（皿を台に使うため）。初期姿勢の手首カメラに 2 つのボウルが映る範囲に置く（スイート vla3dsg_spatial_rel2、4 配置 × 4 タスク）
# 学習: (on, stove)→B、(next to, plate)→B、(on, plate)→A。評価だけ: (next to, stove)→A
# デモ: ボウル B の 2 タスク各 25 本（spatial_rel2_train_b1）＋ボウル A のタスク 50 本（spatial_rel2_train_b2）× 4 配置 ＝ 400 本。
#       SG は norel_rel で、結合して spatial_rel2_train_sg
# 学習: ローカルの RTX 5090 1 枚、バッチ 8 × 勾配累積 4（合計 32。s1-l3-spatial と同じ）、更新 4,000 回、ウォームアップ 200 回・減衰 4,000 回、シード 1000
#   LeRobot の --steps・学習率の予定・保存の間隔は小さなバッチ単位で数えるため、4 倍（16,000）を指定する（チェックポイントは 016000）
# 評価: 更新 4,000 回で、学習の 12 タスクに ③（norel_rel）、評価の 4 タスクに ③・誤った SG（norel_rel_wrong）・SG なし（norel）。各 20 本
#   setsid nohup vla3dsg/results/s1-l3-spatial-tray/run.sh > vla3dsg/results/s1-l3-spatial-tray/logs/run.log 2>&1 < /dev/null &
cd "$(dirname "$0")/../../.." || exit 1
EXP=s1-l3-spatial-tray
SUITE=vla3dsg_spatial_rel2
REC=vla3dsg/results/$EXP
export MUJOCO_GL=egl PYOPENGL_PLATFORM=egl OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
export PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True
export CUDA_VISIBLE_DEVICES=${GPU:-0}
SCENES=($(python3 -c "import json;print(' '.join(t['name'] for t in json.load(open('vla3dsg/custom_tasks/$SUITE/tasks.json'))['tasks']))"))
LAST=004000  # 結果の段の名前（更新回数）
CKPT=016000  # チェックポイントの名前（小さなバッチの回数）
MODEL=sg
DATA=spatial_rel2_train_sg
OUT=outputs/train/${EXP}_$MODEL
mkdir -p $REC/logs
log() { echo "$(date '+%F %T') $*" >> $REC/status.log; }
NORM=$(ls ~/.cache/huggingface/hub/models--allenai--MolmoAct2-LIBERO/snapshots/*/norm_stats.json | head -1)

demos() {  # デモの生成 → SG 付きのデータセット → 結合
  [ -d vla3dsg/data/$DATA ] && return
  local b1=() b2=()
  for a in 0 1 2 3; do b1+=($((a * 4)) $((a * 4 + 1))); b2+=($((a * 4 + 2))); done
  for part in b1 b2; do
    local name=spatial_rel2_train_$part ids n
    [ $part = b1 ] && { ids=("${b1[@]}"); n=25; } || { ids=("${b2[@]}"); n=50; }
    if [ ! -d vla3dsg/data/$name ]; then
      log "START demos $name"
      uv run --no-sync python vla3dsg/scripts/generate_demos.py --name $name --suite $SUITE --task-ids "${ids[@]}" --n-episodes $n \
        > $REC/logs/demos_$part.log 2>&1 && log "DONE  demos $name" || { log "FAIL  demos $name"; exit 1; }
    fi
    if [ ! -d vla3dsg/data/${name}_sg ]; then
      uv run --no-sync python vla3dsg/scripts/make_sg_dataset.py --src $name --name ${name}_sg --condition norel_rel \
        > $REC/logs/sg_$part.log 2>&1 && log "DONE  sg $name" || { log "FAIL  sg $name"; exit 1; }
    fi
  done
  uv run --no-sync python -c "
from pathlib import Path
from lerobot.datasets.aggregate import aggregate_datasets
r = Path('vla3dsg/data')
src = ['spatial_rel2_train_b1_sg', 'spatial_rel2_train_b2_sg']
aggregate_datasets(['vla3dsg/' + s for s in src], 'vla3dsg/$DATA', roots=[r / s for s in src], aggr_root=r / '$DATA')
" > $REC/logs/aggregate.log 2>&1 && log "DONE  aggregate $DATA" || { log "FAIL  aggregate"; exit 1; }
}

train() {
  [ -d $OUT/checkpoints/$CKPT ] && return
  log "START train $MODEL"
  uv run --no-sync python -m lerobot.scripts.lerobot_train --dataset.repo_id=vla3dsg/$DATA --dataset.root=vla3dsg/data/$DATA \
    --dataset.video_backend=pyav --dataset.image_transforms.enable=true \
    --policy.type=molmoact2 --policy.checkpoint_path=allenai/MolmoAct2-LIBERO \
    --policy.device=cuda --policy.action_mode=continuous --policy.norm_tag=libero --policy.norm_stats_path=$NORM \
    --policy.train_mode_vlm=lora --policy.chunk_size=10 --policy.n_action_steps=10 \
    --policy.setup_type="single franka robotic arm in libero" --policy.control_mode="delta end-effector pose" \
    --policy.image_keys='["observation.images.image","observation.images.image2"]' --policy.dtype=bfloat16 \
    --policy.num_flow_timesteps=8 --policy.gradient_checkpointing=true --policy.compile_model=false \
    --policy.freeze_embedding=true --policy.normalize_gripper=false --policy.enable_knowledge_insulation=false \
    --policy.max_sequence_length=1024 --policy.scheduler_warmup_steps=800 --policy.scheduler_decay_steps=16000 \
    --policy.normalize_language=false \
    --policy.push_to_hub=false --wandb.enable=false --output_dir=$OUT --job_name=${EXP}_$MODEL --steps=16000 --batch_size=8 \
    --accelerator.gradient_accumulation.steps=4 --num_workers=4 --log_freq=50 --env_eval_freq=-1 \
    --save_checkpoint=true --save_freq=16000 --seed=1000 > $REC/logs/train_$MODEL.log 2>&1 \
    && log "DONE  train $MODEL" || { log "FAIL  train $MODEL"; exit 1; }
  mkdir -p $REC/$MODEL
  cp $OUT/checkpoints/last/pretrained_model/train_config.json $REC/$MODEL/ 2>/dev/null
  grep -a "step:.*loss" $REC/logs/train_$MODEL.log | tail -120 > $REC/$MODEL/train_loss.log
}

jobs_list() {  # <タスク番号> <条件>
  for t in $(seq 0 15); do (( t % 4 < 3 )) && echo "$t norel_rel"; done
  for c in norel_rel norel_rel_wrong norel; do for t in 3 7 11 15; do echo "$t $c"; done; done
}

evaluate() {
  local ckpt=$OUT/checkpoints/$CKPT/pretrained_model
  while read -r t cond; do
    local name=$EXP/$MODEL/step$LAST/${SCENES[$t]}/$cond
    [ -f vla3dsg/results/$name/summary.json ] && continue
    rm -rf vla3dsg/results/$name  # 途中で止まった評価をやり直す
    log "START eval $name"
    uv run --no-sync python vla3dsg/scripts/run_eval.py --name $name --policy-path $ckpt \
      --suite $SUITE --task-ids $t --n-episodes 20 --prompt-condition $cond --annotated-video \
      > $REC/logs/eval.log 2>&1 && log "DONE  $name" || log "FAIL  $name"
  done < <(jobs_list)
  local train=() held=()
  for t in "${!SCENES[@]}"; do (( t % 4 < 3 )) && train+=(${SCENES[$t]}) || held+=(${SCENES[$t]}); done
  uv run --no-sync python vla3dsg/scripts/summarize_results.py --root $EXP/$MODEL/step$LAST --scenes "${train[@]}" \
    --names norel_rel --table comparison_train.md > /dev/null 2>&1 || log "FAIL  summary train"
  uv run --no-sync python vla3dsg/scripts/summarize_results.py --root $EXP/$MODEL/step$LAST --scenes "${held[@]}" \
    --names norel_rel norel_rel_wrong norel --table comparison_heldout.md > /dev/null 2>&1 || log "FAIL  summary heldout"
}

log "BEGIN（git $(git rev-parse --short HEAD)$(git diff --quiet || echo '、未コミットの変更あり')）"
demos
train
evaluate
log "END"
