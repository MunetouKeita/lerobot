#!/bin/bash
# 段階 2 の汎化の検証（s2-l1-kitchen4）: キャビネットとワインラックの左右を入れ替えた配置（vla3dsg_kitchen4 の task 3〜5）を加え、
# 隠し場所の位置と物体の対応がエピソードごとに変わるデータで、SG なし（base）・SG あり（base_short）の 2 モデルを学習・評価する。
# s2-l1-kitchen4 は隠し場所の位置が固定で、SG ありが「wine rack」という単語と決まった座標の対応を覚えただけの可能性を除けなかった。
# 今回は両方の位置への動作をデモに含めたまま、SG の物体名だけでは位置が決まらない（画像の物体と結び付ける必要がある）。
# デモ: s2-l1-kitchen4 の配置（隠れた 2 タスク各 50 本 kitchen4_hidden、見えるボウル 100 本 kitchen4_wide）と、
#       入れ替えた配置（隠れた 2 タスク各 50 本 kitchen4_swap_hidden、見えるボウル 100 本 kitchen4_swap_wide）の計 400 本。
# 学習: 6000ada の GPU 2 枚 × バッチ 16（合計 32、s2-l1-kitchen4 と同じ）、更新 4,000 回、ウォームアップ 200 回・減衰 4,000 回、シード 1000。
#       s2-l1-kitchen4 は更新 1,000〜2,000 回で SG ありが 36〜37/40 に達したため、データが 2 倍でも 4,000 回で足りると見込む。
# 評価: 更新 1,000 回ごとに 6 タスク × 20 本（最大 400 ステップ）。最後のチェックポイントは SG ありに誤った SG（base_wrong）も与える。
#       評価は 1 枚に 1 つずつ。評価が済んだ途中のチェックポイントは消す。各工程を status.log に記録する。
#   setsid nohup vla3dsg/results/s2-l1-kitchen4/run.sh > vla3dsg/results/s2-l1-kitchen4/logs/run.log 2>&1 < /dev/null &
cd "$(dirname "$0")/../../../.." || exit 1
EXP=s2-l1-kitchen4
REC=vla3dsg/results/$EXP
export PATH=$HOME/.local/bin:$PATH UV_PROJECT_ENVIRONMENT=$HOME/environments/lerobot-vla3dsg
export __EGL_VENDOR_LIBRARY_FILENAMES=$HOME/.config/egl/10_nvidia.json
export MUJOCO_GL=egl PYOPENGL_PLATFORM=egl OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
export PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True
GPUS=(${GPUS_OVERRIDE:-0 1})
BATCH=$((32 / ${#GPUS[@]}))
SCENES=(hidden_rack hidden_cabinet wide swap_hidden_rack swap_hidden_cabinet swap_wide)
STEPS=(001000 002000 003000 004000)
LAST=004000
MODELS=(sg nosg)
declare -A DATA=([nosg]=kitchen4_train [sg]=kitchen4_train_sg)
declare -A COND=([nosg]=base [sg]=base_short)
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
    --save_checkpoint=true --save_freq=1000 --seed=1000 > $REC/logs/train_$model.log 2>&1 \
    && log "DONE  train $model" || log "FAIL  train $model"
  mkdir -p $REC/$model
  cp $out/checkpoints/last/pretrained_model/train_config.json $REC/$model/ 2>/dev/null
  grep -a "step:.*loss" $REC/logs/train_$model.log | tail -120 > $REC/$model/train_loss.log
}

jobs_list() {  # <ステップ> <シーン番号> <条件>
  local model=$1
  for s in "${STEPS[@]}"; do
    for t in "${!SCENES[@]}"; do echo "$s $t ${COND[$model]}"; done
  done
  [ $model = sg ] && for t in "${!SCENES[@]}"; do echo "$LAST $t base_wrong"; done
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
        --suite vla3dsg_kitchen4 --task-ids $t --n-episodes 20 --prompt-condition $cond --annotated-video \
        > $REC/logs/eval_slot$w.log 2>&1 && log "DONE  $name" || log "FAIL  $name"
    fi
  done < <(jobs_list $model)
}

run_model() {  # 学習 → 評価 → 要約 → 途中のチェックポイントを消す
  local model=$1
  train $model
  for w in "${!GPUS[@]}"; do eval_worker $model $w & done
  wait
  for s in "${STEPS[@]}"; do
    conds=(${COND[$model]}); [ $model = sg ] && [ $s = $LAST ] && conds+=(base_wrong)
    uv run --no-sync python vla3dsg/scripts/summarize_results.py --root $EXP/$model/step$s --scenes "${SCENES[@]}" \
      --names "${conds[@]}" > /dev/null 2>&1 || log "FAIL  summary $model step$s"
  done
  for s in "${STEPS[@]}"; do
    [ $s = $LAST ] && continue
    n=$(ls -d vla3dsg/results/$EXP/$model/step$s/*/*/summary.json 2>/dev/null | wc -l)
    [ "$n" -eq ${#SCENES[@]} ] && rm -rf outputs/train/${EXP}_$model/checkpoints/$s && log "DELETE checkpoint $model $s"
  done
}

log "BEGIN（git $(git rev-parse --short HEAD)）"
for model in "${MODELS[@]}"; do run_model $model; done
log "END"
