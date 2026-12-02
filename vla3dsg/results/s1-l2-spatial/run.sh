#!/bin/bash
# 段階 1 の汎化の評価（s1-l2-spatial）: 学習に使っていない libero_spatial の残りの 5 配置（vla3dsg_spatial_heldout、10 タスク）で、
# 学習済みのモデルを評価する。学習はしない。元のモデルは libero_spatial の全 10 配置の公式デモで学習済みのため、掴んで置く動作はできる。
# 「SG の文字列と、学習した配置での動きの対応を覚えただけ」なら、配置が変わると SG があっても正解のボウルを選べないはず。
#   学習前（元のモデル）: ①・②（基準）
#   SG あり（s1-l1-spatial、自作デモ 5 配置だけで学習）: ③（本命）・②（SG を外す）・誤った SG
#   ① で学習（s1-l1-spatial-human）: ①（人が書いた関係での汎化の比較）
# 各 20 本、最大 280 ステップ。6000ada の GPU 2 枚に、1 枚 1 つずつ評価を割り当てる。各工程を status.log に記録する。
#   setsid nohup vla3dsg/results/s1-l2-spatial/run.sh > vla3dsg/results/s1-l2-spatial/logs/run.log 2>&1 < /dev/null &
cd "$(dirname "$0")/../../../.." || exit 1
EXP=spatial_heldout
REC=vla3dsg/results/$EXP
export PATH=$HOME/.local/bin:$PATH UV_PROJECT_ENVIRONMENT=$HOME/environments/lerobot-vla3dsg
export __EGL_VENDOR_LIBRARY_FILENAMES=$HOME/.config/egl/10_nvidia.json
export MUJOCO_GL=egl PYOPENGL_PLATFORM=egl OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
GPUS=(${GPUS_OVERRIDE:-0 1})
SCENES=(between_b1 between_b2 near_ramekin_b1 near_ramekin_b2 on_stove_b1 on_stove_b2 near_plate_b1 near_plate_b2 on_cabinet_b1 on_cabinet_b2)
# モデル名 → チェックポイント（空は元のモデル）
declare -A CKPT=([zeroshot]="" [sg]=outputs/train/s1-l1-spatial_sg/checkpoints/003000/pretrained_model
  [base]=outputs/train/s1-l1-spatial-human_base/checkpoints/003000/pretrained_model)
# 評価の組み合わせ: <モデル> <条件>（本命を先に）
COMBOS=("sg norel_short" "zeroshot base" "base base" "sg norel" "zeroshot norel" "sg norel_wrong")
mkdir -p $REC/logs
log() { echo "$(date '+%F %T') $*" >> $REC/status.log; }

jobs_list() {
  for c in "${COMBOS[@]}"; do
    for t in "${!SCENES[@]}"; do echo "$c $t"; done
  done
}

eval_worker() {  # eval_worker <スロット番号>
  local w=$1 n=${#GPUS[@]} gpu=${GPUS[$1]} i=0
  while read -r model cond t; do
    if (( i++ % n == w )); then
      local name=$EXP/$model/${SCENES[$t]}/$cond ckpt=${CKPT[$model]}
      [ -f vla3dsg/results/$name/summary.json ] && continue
      log "START eval gpu$gpu $name"
      CUDA_VISIBLE_DEVICES=$gpu uv run --no-sync python vla3dsg/scripts/run_eval.py --name $name ${ckpt:+--policy-path $ckpt} \
        --suite vla3dsg_spatial_heldout --task-ids $t --n-episodes 20 --prompt-condition $cond --annotated-video \
        > $REC/logs/eval_slot$w.log 2>&1 && log "DONE  $name" || log "FAIL  $name"
    fi
  done < <(jobs_list)
}

log "BEGIN（git $(git rev-parse --short HEAD)）"
for w in "${!GPUS[@]}"; do eval_worker $w & done
wait
log "START summary"
for model in zeroshot sg base; do
  conds=(); for c in "${COMBOS[@]}"; do set -- $c; [ $1 = $model ] && conds+=($2); done
  uv run --no-sync python vla3dsg/scripts/summarize_results.py --root $EXP/$model --scenes "${SCENES[@]}" \
    --names "${conds[@]}" > /dev/null 2>&1 || log "FAIL  summary $model"
done
log "DONE  summary"
log "END"
