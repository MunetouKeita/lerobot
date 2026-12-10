#!/bin/bash
# 段階 1・レベル 3（s1-l3-spatial）: 学習していない関係と物体の組み合わせの SG を読めるか。箱とラメキンを隣り合わせにし、
# ボウル A を箱の上（ラメキンの隣）、ボウル B をラメキンの上（箱の隣）に置く（スイート vla3dsg_spatial_rel、4 配置 × 4 タスク）。
# 学習: (on, ramekin)→B、(next to, cookie box)→B、(on, cookie box)→A。評価だけ: (next to, ramekin)→A。
# 学習では next to も ramekin も B を指すため、単語ごとの対応で選ぶと B（外れ）になる。A を選べれば組み合わせを読めている
# デモ: ボウル B の 2 タスク各 25 本（spatial_rel_train_b1）＋ボウル A のタスク 50 本（spatial_rel_train_b2）× 4 配置 ＝ 400 本。
#       SG は norel_rel（関係は元の指示文、相手はシミュレータの状態から）で、結合して spatial_rel_train_sg
# 学習: 6000ada の GPU 4 枚 × バッチ 8（合計 32。4 枚はこの実験だけユーザーの許可済み）、更新 4,000 回、ウォームアップ 200 回・減衰 4,000 回、シード 1000
# 評価: 更新 4,000 回で、学習の 12 タスクに ③（norel_rel）、評価の 4 タスクに ③・誤った SG（norel_rel_wrong）・SG なし（norel）。各 20 本
#   setsid nohup vla3dsg/results/s1-l3-spatial/run.sh > vla3dsg/results/s1-l3-spatial/logs/run.log 2>&1 < /dev/null &
cd "$(dirname "$0")/../../.." || exit 1
EXP=s1-l3-spatial
REC=vla3dsg/results/$EXP
export PATH=$HOME/.local/bin:$PATH UV_PROJECT_ENVIRONMENT=$HOME/environments/lerobot-vla3dsg
export __EGL_VENDOR_LIBRARY_FILENAMES=$HOME/.config/egl/10_nvidia.json
export MUJOCO_GL=egl PYOPENGL_PLATFORM=egl OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
export PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True
GPUS=(${GPUS_OVERRIDE:-0 1 2 3})
BATCH=$((32 / ${#GPUS[@]}))
SCENES=($(python3 -c "import json;print(' '.join(t['name'] for t in json.load(open('vla3dsg/custom_tasks/vla3dsg_spatial_rel/tasks.json'))['tasks']))"))
STEPS=(004000)
LAST=004000
MODELS=(sg)
declare -A DATA=([sg]=spatial_rel_train_sg)
declare -A COND=([sg]=norel_rel)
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
  for t in $(seq 0 15); do (( t % 4 < 3 )) && echo "$LAST $t norel_rel"; done
  for c in norel_rel norel_rel_wrong norel; do for t in 3 7 11 15; do echo "$LAST $t $c"; done; done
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
  local train=() held=()
  for t in "${!SCENES[@]}"; do (( t % 4 < 3 )) && train+=(${SCENES[$t]}) || held+=(${SCENES[$t]}); done
  uv run --no-sync python vla3dsg/scripts/summarize_results.py --root $EXP/$model/step$LAST --scenes "${train[@]}" \
    --names norel_rel --table comparison_train.md > /dev/null 2>&1 || log "FAIL  summary train"
  uv run --no-sync python vla3dsg/scripts/summarize_results.py --root $EXP/$model/step$LAST --scenes "${held[@]}" \
    --names norel_rel norel_rel_wrong norel --table comparison_heldout.md > /dev/null 2>&1 || log "FAIL  summary heldout"
  for s in "${STEPS[@]}"; do
    [ $s = $LAST ] && continue
    n=$(ls -d vla3dsg/results/$EXP/$model/step$s/*/*/summary.json 2>/dev/null | wc -l)
    [ "$n" -eq ${#SCENES[@]} ] && rm -rf outputs/train/${EXP}_$model/checkpoints/$s && log "DELETE checkpoint $model $s"
  done
}

log "BEGIN（git $(git rev-parse --short HEAD)）"
for model in "${MODELS[@]}"; do run_model $model; done
log "END"
