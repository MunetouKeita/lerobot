#!/bin/bash
# s1-l3-spatial の追加検証（run_human.sh）: レベル 3 の失敗が SG の書き方によるものか、VLA の学習一般の限界かを切り分ける。
#   1. 学習前の元のモデル（zeroshot）に、人が書いた関係の指示文 ①（base、例: pick up the black bowl next to the ramekin and place it on the plate）を
#      16 タスクで与える。学習前から「ラメキンの隣」を読めるなら、SG ありモデルの失敗は追加学習で単語の近道を覚えたため
#   2. 同じデモ 400 本の指示文を ① にしたデータ（spatial_rel_train_base）で 1 モデル（base）を学習し、① で 16 タスクを評価する。
#      学習にない「next to the ramekin」（*_b2_next）が SG ありモデル（3/80）と同じく解けなければ、SG の書き方の問題ではない
# 学習の設定は run.sh と同じ（合計バッチ 32、更新 4,000 回、ウォームアップ 200 回・減衰 4,000 回、シード 1000）。違いは GPU の数だけ（6000ada の 2 枚 × バッチ 16）
# 各 20 本。各工程を status.log に追記する
#   setsid nohup vla3dsg/results/s1-l3-spatial/run_human.sh > vla3dsg/results/s1-l3-spatial/logs/run_human.log 2>&1 < /dev/null &
cd "$(dirname "$0")/../../.." || exit 1
EXP=s1-l3-spatial
REC=vla3dsg/results/$EXP
export PATH=$HOME/.local/bin:$PATH UV_PROJECT_ENVIRONMENT=$HOME/environments/lerobot-vla3dsg
export __EGL_VENDOR_LIBRARY_FILENAMES=$HOME/.config/egl/10_nvidia.json
export MUJOCO_GL=egl PYOPENGL_PLATFORM=egl OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
export PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True
GPUS=(${GPUS_OVERRIDE:-0 1})
BATCH=$((32 / ${#GPUS[@]}))
SCENES=($(python3 -c "import json;print(' '.join(t['name'] for t in json.load(open('vla3dsg/custom_tasks/vla3dsg_spatial_rel/tasks.json'))['tasks']))"))
STEPS=(004000)
LAST=004000
MODELS=(base)
declare -A DATA=([base]=spatial_rel_train_base)
declare -A COND=([base]=base)
mkdir -p $REC/logs
log() { echo "$(date '+%F %T') $*" >> $REC/status.log; }
NORM=$(ls ~/.cache/huggingface/hub/models--allenai--MolmoAct2-LIBERO/snapshots/*/norm_stats.json | head -1)

train() {  # train <モデル名>
  local model=$1 out=outputs/train/${EXP}_$1 data=${DATA[$1]}
  [ -d $out/checkpoints/$LAST ] && return
  log "START train $model"
  CUDA_VISIBLE_DEVICES=$(IFS=,; echo "${GPUS[*]}") uv run --no-sync accelerate launch --multi_gpu --num_processes=${#GPUS[@]} \
    --mixed_precision=no -m lerobot.scripts.lerobot_train --dataset.repo_id=vla3dsg/$data --dataset.root=vla3dsg/data/$data \
    --dataset.video_backend=pyav --dataset.image_transforms.enable=true \
    --policy.type=molmoact2 --policy.checkpoint_path=allenai/MolmoAct2-LIBERO \
    --policy.device=cuda --policy.action_mode=continuous --policy.norm_tag=libero --policy.norm_stats_path=$NORM \
    --policy.train_mode_vlm=lora --policy.chunk_size=10 --policy.n_action_steps=10 \
    --policy.setup_type="single franka robotic arm in libero" --policy.control_mode="delta end-effector pose" \
    --policy.image_keys='["observation.images.image","observation.images.image2"]' --policy.dtype=bfloat16 \
    --policy.num_flow_timesteps=8 --policy.gradient_checkpointing=true --policy.compile_model=false \
    --policy.freeze_embedding=true --policy.normalize_gripper=false --policy.enable_knowledge_insulation=false \
    --policy.max_sequence_length=1024 --policy.scheduler_warmup_steps=200 --policy.scheduler_decay_steps=4000 \
    --policy.normalize_language=false \
    --policy.push_to_hub=false --wandb.enable=false --output_dir=$out --job_name=${EXP}_$model --steps=4000 --batch_size=$BATCH \
    --accelerator.gradient_accumulation.steps=1 --num_workers=4 --log_freq=50 --env_eval_freq=-1 \
    --save_checkpoint=true --save_freq=4000 --seed=1000 > $REC/logs/train_$model.log 2>&1 \
    && log "DONE  train $model" || log "FAIL  train $model"
  mkdir -p $REC/$model
  cp $out/checkpoints/last/pretrained_model/train_config.json $REC/$model/ 2>/dev/null
  grep -a "step:.*loss" $REC/logs/train_$model.log | tail -120 > $REC/$model/train_loss.log
}

jobs_list() {  # <ステップ> <タスク番号> <条件>
  for t in $(seq 0 15); do echo "$LAST $t base"; done
}

zeroshot_worker() {  # zeroshot_worker <スロット番号>: 元のモデルに ①
  local w=$1 n=${#GPUS[@]} gpu=${GPUS[$1]}
  for t in $(seq 0 15); do
    (( t % n == w )) || continue
    local name=$EXP/zeroshot/${SCENES[$t]}/base
    [ -f vla3dsg/results/$name/summary.json ] && continue
    log "START eval gpu$gpu $name"
    CUDA_VISIBLE_DEVICES=$gpu uv run --no-sync python vla3dsg/scripts/run_eval.py --name $name \
      --suite vla3dsg_spatial_rel --task-ids $t --n-episodes 20 --prompt-condition base --annotated-video \
      > $REC/logs/eval_slot$w.log 2>&1 && log "DONE  $name" || log "FAIL  $name"
  done
}

eval_worker() {  # eval_worker <モデル名> <スロット番号>
  local model=$1 w=$2 n=${#GPUS[@]} gpu=${GPUS[$2]} i=0
  while read -r s t cond; do
    if (( i++ % n == w )); then
      local name=$EXP/$model/step$s/${SCENES[$t]}/$cond ckpt=outputs/train/${EXP}_$model/checkpoints/$s/pretrained_model
      [ -f vla3dsg/results/$name/summary.json ] && continue
      [ -d $ckpt ] || { log "SKIP  $name（チェックポイントがない）"; continue; }
      log "START eval gpu$gpu $name"
      CUDA_VISIBLE_DEVICES=$gpu uv run --no-sync python vla3dsg/scripts/run_eval.py --name $name --policy-path $ckpt \
        --suite vla3dsg_spatial_rel --task-ids $t --n-episodes 20 --prompt-condition $cond --annotated-video \
        > $REC/logs/eval_slot$w.log 2>&1 && log "DONE  $name" || log "FAIL  $name"
    fi
  done < <(jobs_list $model)
}

run_model() {  # 学習 → 評価 → 要約 → 途中のチェックポイントを消す
  local model=$1
  train $model
  for w in "${!GPUS[@]}"; do eval_worker $model $w & done
  wait
  uv run --no-sync python vla3dsg/scripts/summarize_results.py --root $EXP/$model/step$LAST --scenes "${SCENES[@]}" \
    --names base > /dev/null 2>&1 || log "FAIL  summary $model"
  for s in "${STEPS[@]}"; do
    [ $s = $LAST ] && continue
    n=$(ls -d vla3dsg/results/$EXP/$model/step$s/*/*/summary.json 2>/dev/null | wc -l)
    [ "$n" -eq ${#SCENES[@]} ] && rm -rf outputs/train/${EXP}_$model/checkpoints/$s && log "DELETE checkpoint $model $s"
  done
}

log "BEGIN run_human（git $(git rev-parse --short HEAD)）"
for w in "${!GPUS[@]}"; do zeroshot_worker $w & done
wait
uv run --no-sync python vla3dsg/scripts/summarize_results.py --root $EXP/zeroshot --scenes "${SCENES[@]}" \
  --names base > /dev/null 2>&1 || log "FAIL  summary zeroshot"
for model in "${MODELS[@]}"; do run_model $model; done
log "END"
