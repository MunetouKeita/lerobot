#!/bin/bash
# 年末年始の自動実験（計画: Google ドライブの windows/2026-12-23_年末年始の自動実験/README.md。確認した点と変更は同じフォルダの README.md）
# 6000ada の GPU 2 枚（空きの多いものをモデルごとに選ぶ）で、段階 1 の 3 つの実験を、更新 500 回ごとにチェックポイントを残して学習し直し、
# 評価用の初期状態（20 番から）で全チェックポイントを測って一番良いものを選び、テスト用の初期状態（0〜19 番）で選んだものと最後のものを測る。
#   予備実験（s1-l1-spatial-sel）: ①・②・③、実験１（s1-l2-spatial-next-nonum-sel）・実験２（s1-l3-spatial-tray-sel）: ①・③・④
# 何度起動し直しても、終わった工程（チェックポイント・summary.json・.done）は飛ばして続きから進む。学習は最新のチェックポイントから再開する。
# 1 つの工程が失敗しても止めずに次へ進み（1 回だけやり直す）、失敗は status.log に FAIL として残す。
# チェックポイントと動画は NAS（rclone のリモート nas:）へ写し、大きさとファイル数が一致してから手元のチェックポイントを消す。
# 6000ada の cron が 30 分ごとに起動する（動いていれば flock で何もせず終わる。再起動後もここから戻る）:
#   */30 * * * * cd /home/munetou/lerobot && setsid vla3dsg/results/seminar/winter-auto/run.sh >> vla3dsg/results/seminar/winter-auto/logs/run.log 2>&1 < /dev/null
cd "$(dirname "$0")/../../../.." || exit 1
REC=vla3dsg/results/seminar/winter-auto
mkdir -p $REC/logs
[ -f $REC/logs/finished ] && exit 0  # 全部終わった（cron から何度起動されても何もしない）
exec 9> $REC/logs/run.lock
flock -n 9 || { echo "既に動いている"; exit 0; }

export PATH=$HOME/.local/bin:$PATH UV_PROJECT_ENVIRONMENT=$HOME/environments/lerobot-vla3dsg
export __EGL_VENDOR_LIBRARY_FILENAMES=$HOME/.config/egl/10_nvidia.json
export MUJOCO_GL=egl PYOPENGL_PLATFORM=egl OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
export PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True
N_GPUS=2                     # 6000ada は基本 2 枚まで
BATCH=$((32 / N_GPUS))       # 合計バッチ 32（勾配累積なし）
GPUS=()
NAS=nas:share/munetouDB/VLA-3DSG
TRAIN_MEM_FREE_MB=40000  # 学習を始める前に、各 GPU にこれだけ空きがあるか
EVAL_MEM_FREE_MB=28000   # 評価 1 つ約 26GB
# 動作確認用（SMOKE=1）: 更新 20 回・10 回ごとに保存・タスク 2 つ・各 1 本。結果は smoke-<実験>/、NAS は smoke/ に書く
SAVE_EVERY=500 VAL_N_TRAIN=5 VAL_N_HELD=10 TEST_N=20
[ -n "$SMOKE" ] && { SAVE_EVERY=10; VAL_N_TRAIN=1; VAL_N_HELD=1; TEST_N=1; NAS=$NAS/smoke; }
NORM=$(ls ~/.cache/huggingface/hub/models--allenai--MolmoAct2-LIBERO/snapshots/*/norm_stats.json | head -1)
STATUS=$REC/status${SMOKE:+_smoke}.log
log() { echo "$(date '+%F %T') $*" >> $STATUS; }

wait_gpu() {  # wait_gpu <必要な空き MB> <GPU 番号…>: 空くまで待つ（他の利用者や ollama がメモリを使っているとき）
  local need=$1 waited=0
  shift
  while true; do
    local ok=1
    for g in "$@"; do
      local free
      free=$(nvidia-smi --query-gpu=memory.free --format=csv,noheader,nounits -i "$g" 2>/dev/null | tr -d ' ')
      [ -n "$free" ] && [ "$free" -ge "$need" ] || ok=0
    done
    (( ok )) && break
    (( waited % 60 == 0 )) && log "WAIT  GPU $* の空きが ${need}MB 未満（${waited} 分）"
    sleep 60
    waited=$((waited + 1))
  done
}

pick_gpus() {  # 空きの多い GPU を N_GPUS 枚選んで GPUS に入れる（他の利用者が使っている GPU を避ける。足りなければ待つ）
  if [ -n "$GPUS_OVERRIDE" ]; then GPUS=($GPUS_OVERRIDE); return; fi
  local waited=0
  while true; do
    GPUS=($(nvidia-smi --query-gpu=index,memory.free --format=csv,noheader,nounits | tr -d ' ' \
      | awk -F, -v need=$TRAIN_MEM_FREE_MB '$2 >= need' | sort -t, -k2 -nr | head -$N_GPUS | cut -d, -f1 | sort -n))
    (( ${#GPUS[@]} == N_GPUS )) && return
    (( waited % 60 == 0 )) && log "WAIT  空きが ${TRAIN_MEM_FREE_MB}MB 以上の GPU が ${N_GPUS} 枚ない（${waited} 分）"
    sleep 60
    waited=$((waited + 1))
  done
}

# ---- 学習 ----
train() {  # train <実験> <モデル> <データ> <更新回数>
  local exp=$1 model=$2 data=$3 steps=$4 out=outputs/train/$1_$2 final
  final=$(printf "%06d" "$4")
  [ -f $out/checkpoints/$final/pretrained_model/model.safetensors ] && return 0
  local try
  for try in 1 2; do
    wait_gpu $TRAIN_MEM_FREE_MB "${GPUS[@]}"
    local resume=()
    if [ -e $out/checkpoints/last/pretrained_model/train_config.json ]; then
      resume=(--config_path=$out/checkpoints/last/pretrained_model/train_config.json --resume=true)
      log "START train $exp/$model（$(readlink $out/checkpoints/last) から再開）"
    else
      rm -rf $out
      log "START train $exp/$model"
    fi
    if CUDA_VISIBLE_DEVICES=$(IFS=,; echo "${GPUS[*]}") uv run --no-sync accelerate launch --multi_gpu --num_processes=${#GPUS[@]} \
      --mixed_precision=no -m lerobot.scripts.lerobot_train "${resume[@]}" \
      --dataset.repo_id=vla3dsg/$data --dataset.root=vla3dsg/data/$data \
      --dataset.video_backend=pyav --dataset.image_transforms.enable=true \
      --policy.type=molmoact2 --policy.checkpoint_path=allenai/MolmoAct2-LIBERO \
      --policy.device=cuda --policy.action_mode=continuous --policy.norm_tag=libero --policy.norm_stats_path=$NORM \
      --policy.train_mode_vlm=lora --policy.chunk_size=10 --policy.n_action_steps=10 \
      --policy.setup_type="single franka robotic arm in libero" --policy.control_mode="delta end-effector pose" \
      --policy.image_keys='["observation.images.image","observation.images.image2"]' --policy.dtype=bfloat16 \
      --policy.num_flow_timesteps=8 --policy.gradient_checkpointing=true --policy.compile_model=false \
      --policy.freeze_embedding=true --policy.normalize_gripper=false --policy.enable_knowledge_insulation=false \
      --policy.max_sequence_length=1024 --policy.scheduler_warmup_steps=200 --policy.scheduler_decay_steps=$steps \
      --policy.normalize_language=false \
      --policy.push_to_hub=false --wandb.enable=false --output_dir=$out --job_name=$1_$2 --steps=$steps --batch_size=$BATCH \
      --accelerator.gradient_accumulation.steps=1 --num_workers=4 --log_freq=50 --env_eval_freq=-1 \
      --save_checkpoint=true --save_freq=$SAVE_EVERY --seed=1000 >> vla3dsg/results/$exp/logs/train_$model.log 2>&1 \
      && [ -f $out/checkpoints/$final/pretrained_model/model.safetensors ]; then
      log "DONE  train $exp/$model"
      mkdir -p vla3dsg/results/$exp/$model
      cp $out/checkpoints/$final/pretrained_model/train_config.json vla3dsg/results/$exp/$model/
      grep -a "step:.*loss" vla3dsg/results/$exp/logs/train_$model.log | tail -200 > vla3dsg/results/$exp/$model/train_loss.log
      # 再開に要る状態（オプティマイザなど）は、学習が終われば要らない
      rm -rf $out/checkpoints/*/training_state
      return 0
    fi
    log "FAIL  train $exp/$model（${try} 回目）"
  done
  return 1
}

# ---- 評価 ----
eval_one() {  # eval_one <GPU> <名前> <チェックポイント> <スイート> <タスク> <本数> <初期状態の開始番号> <条件>
  local gpu=$1 name=$2 ckpt=$3 suite=$4 t=$5 n=$6 off=$7 cond=$8 try
  [ -f vla3dsg/results/$name/summary.json ] && return 0
  local policy=()
  [ "$ckpt" = original ] || { [ -d $ckpt ] || { log "SKIP  $name（チェックポイントがない）"; return 1; }; policy=(--policy-path $ckpt); }
  for try in 1 2; do
    rm -rf vla3dsg/results/$name  # 途中で止まった結果（summary.json がない）は作り直す
    wait_gpu $EVAL_MEM_FREE_MB "$gpu"
    log "START eval gpu$gpu $name"
    mkdir -p "$(dirname vla3dsg/results/$name)"
    CUDA_VISIBLE_DEVICES=$gpu uv run --no-sync python vla3dsg/scripts/run_eval.py --name $name "${policy[@]}" \
      --suite $suite --task-ids $t --n-episodes $n --init-offset $off --prompt-condition $cond --annotated-video --save-all-videos \
      > $REC/logs/eval_gpu$gpu.log 2>&1 && [ -f vla3dsg/results/$name/summary.json ] && { log "DONE  $name"; return 0; }
    log "FAIL  $name（${try} 回目）"
  done
  return 1
}

run_jobs() {  # 標準入力の「<名前> <チェックポイント> <スイート> <タスク> <本数> <開始番号> <条件>」を GPU の数だけ並列に評価する
  local jobs=() w
  mapfile -t jobs
  for w in "${!GPUS[@]}"; do
    (
      local i
      for i in "${!jobs[@]}"; do
        (( i % ${#GPUS[@]} == w )) && eval_one "${GPUS[$w]}" ${jobs[$i]}
      done
    ) &
  done
  wait
}

# 実験ごとの設定: スイート・タスクの数・学習にないタスク（空なら全部学習したタスク）・更新回数・タスク名
setup_exp() {
  EXP=$1
  case $1 in
    s1-l1-spatial-sel) SUITE=vla3dsg_spatial; NT=10; HELD=(); STEPS=3000 ;;
    s1-l2-spatial-next-nonum-sel) SUITE=vla3dsg_spatial_next; NT=20; HELD=(12 13 14 15 16 17 18 19); STEPS=3000 ;;
    s1-l3-spatial-tray-sel) SUITE=vla3dsg_spatial_rel2; NT=16; HELD=(3 7 11 15); STEPS=4000 ;;
  esac
  TASKS=($(seq 0 $((NT - 1))))
  if [ -n "$SMOKE" ]; then EXP=smoke-$1; STEPS=20; TASKS=(0 ${HELD[0]:-1}); fi
  SCENES=($(python3 -c "import json;print(' '.join(t['name'] for t in json.load(open('vla3dsg/custom_tasks/$SUITE/tasks.json'))['tasks']))"))
  mkdir -p vla3dsg/results/$EXP/logs
}
is_held() { local h; for h in "${HELD[@]}"; do [ "$h" = "$1" ] && return 0; done; return 1; }

# 評価用の初期状態（20 番から）: 全チェックポイント × 全タスク。学習したタスクは 5 本、学習にないタスクは 10 本。条件はモデルの学習と同じ
val_jobs() {  # val_jobs <モデル> <条件>
  local model=$1 cond=$2 s t n
  for s in $(seq $SAVE_EVERY $SAVE_EVERY $STEPS); do
    s=$(printf "%06d" $s)
    for t in "${TASKS[@]}"; do
      is_held $t && n=$VAL_N_HELD || n=$VAL_N_TRAIN
      echo "$EXP/$model/step$s/val/${SCENES[$t]}/$cond outputs/train/${EXP}_$model/checkpoints/$s/pretrained_model $SUITE $t $n 20 $cond"
    done
  done
}

# 一番良いチェックポイント: 学習にないタスクの成功数 → 学習したタスクの成功数 → 後のステップ（学習の前に決めた選び方）
select_best() {  # select_best <モデル> <条件>
  local names=() t
  for t in "${TASKS[@]}"; do names+=(${SCENES[$t]}); done
  python3 - "$EXP" "$1" "$2" "$(for t in "${HELD[@]}"; do echo -n "${SCENES[$t]} "; done)" "${names[*]}" <<'EOF'
import json, sys
from pathlib import Path
exp, model, cond, held, scenes = sys.argv[1], sys.argv[2], sys.argv[3], sys.argv[4].split(), sys.argv[5].split()
held = set(held)
root = Path("vla3dsg/results") / exp / model
rows = []
for step_dir in sorted(root.glob("step*")):
    h = tr = 0
    for sc in scenes:
        f = step_dir / "val" / sc / cond / "summary.json"
        if not f.exists():
            break
        n = json.loads(f.read_text())["n_success"]
        h, tr = (h + n, tr) if sc in held else (h, tr + n)
    else:
        rows.append((h, tr, step_dir.name[4:]))
if rows:
    best = max(rows)
    (root / "selection.json").write_text(json.dumps(
        {"rule": "学習にないタスクの成功数 → 学習したタスクの成功数 → 後のステップ（評価用の初期状態 20 番から）",
         "best": best[2], "per_step": [{"step": s, "heldout": h, "train": t} for h, t, s in rows]}, indent=2, ensure_ascii=False))
    print(best[2])
EOF
}

# テスト用の初期状態（0〜19 番）: 選んだものと最後のもの × 全タスク 20 本。学習にないタスクは、③・④ のモデルなら誤った SG と SG なしでも測る
test_jobs() {  # test_jobs <モデル> <条件> <ステップ…>
  local model=$1 cond=$2 s t c
  shift 2
  for s in "$@"; do
    for t in "${TASKS[@]}"; do
      local conds=($cond)
      if is_held $t && [ "$cond" != base ] && [ "$cond" != norel ] && [ "$cond" != norel_short ]; then
        conds=($cond ${cond}_wrong norel)
      fi
      for c in "${conds[@]}"; do
        echo "$EXP/$model/step$s/test/${SCENES[$t]}/$c outputs/train/${EXP}_$model/checkpoints/$s/pretrained_model $SUITE $t $TEST_N 0 $c"
      done
    done
  done
}

# NAS へ写す（チェックポイントは大きさとファイル数を比べてから手元を消す。結果は動画ごと写し、手元にも残す）
archive() {  # archive <モデル>
  local model=$1 out=outputs/train/${EXP}_$1 d
  rclone copy vla3dsg/results/$EXP/$model $NAS/$EXP/$model/results --transfers 4 \
    >> $REC/logs/archive.log 2>&1 || log "FAIL  NAS へ結果 $EXP/$model"
  for d in $out/checkpoints/0*; do
    [ -d "$d" ] || continue
    local dst=$NAS/$EXP/$model/checkpoints/$(basename $d)
    if rclone copy $d $dst --transfers 4 >> $REC/logs/archive.log 2>&1 \
      && [ "$(rclone size $d --json)" = "$(rclone size $dst --json)" ]; then
      rm -rf $d
      log "NAS   $EXP/$model/$(basename $d)（手元を削除）"
    else
      log "FAIL  NAS へ $EXP/$model/$(basename $d)（手元に残す）"
    fi
  done
  rclone copy vla3dsg/results/$EXP/logs $NAS/$EXP/logs >> $REC/logs/archive.log 2>&1
}

run_model() {  # run_model <実験> <モデル> <データ> <条件>
  setup_exp $1
  local model=$2 data=$3 cond=$4 best last
  [ -f vla3dsg/results/$EXP/$model/.done ] && return 0
  [ -d vla3dsg/data/$data ] || { log "FAIL  $EXP/$model（データ $data がない）"; return 1; }
  pick_gpus
  log "GPU   $EXP/$model: ${GPUS[*]}"
  train $EXP $model $data $STEPS || return 1
  val_jobs $model $cond | run_jobs
  best=$(select_best $model $cond)
  last=$(printf "%06d" $STEPS)
  [ -n "$best" ] || { log "FAIL  $EXP/$model（評価用の結果がそろわず選べない）"; best=$last; }
  log "SELECT $EXP/$model step$best"
  test_jobs $model $cond $(echo $best $last | tr ' ' '\n' | sort -u) | run_jobs
  archive $model
  touch vla3dsg/results/$EXP/$model/.done
  log "END   $EXP/$model"
}

# 元のモデル（追加学習なし）を実験２の配置で評価する（右側のボウルを選ぶ偏りが元からあるか）
run_original() {  # run_original <条件…>
  setup_exp s1-l3-spatial-tray-sel
  local c t
  pick_gpus
  for c in "$@"; do
    [ -f vla3dsg/results/$EXP/original/.done_$c ] && continue
    for t in "${TASKS[@]}"; do
      echo "$EXP/original/test/${SCENES[$t]}/$c original $SUITE $t $TEST_N 0 $c"
    done | run_jobs
    touch vla3dsg/results/$EXP/original/.done_$c
  done
  rclone copy vla3dsg/results/$EXP/original $NAS/$EXP/original/results >> $REC/logs/archive.log 2>&1
}

if [ -n "$SMOKE" ]; then
  log "BEGIN smoke"
  run_original base
  run_model s1-l2-spatial-next-nonum-sel fmt spatial_next_train_sg norel_next_fmt
  log "END smoke"
  exit 0
fi
log "BEGIN（git $(git rev-parse --short HEAD)$(git status --porcelain -- vla3dsg src | grep -q . && echo '、未コミットの変更あり')）"
run_original base
run_model s1-l2-spatial-next-nonum-sel base spatial_next_train_base base
run_model s1-l3-spatial-tray-sel base spatial_rel2_train_base base
run_model s1-l1-spatial-sel base spatial_train_base base
run_model s1-l1-spatial-sel nosg spatial_train_norel norel
run_model s1-l1-spatial-sel sg spatial_train_sg norel_short
run_model s1-l2-spatial-next-nonum-sel sg spatial_next_train_sg norel_next
run_model s1-l3-spatial-tray-sel sg spatial_rel2_train_sg norel_rel
run_model s1-l2-spatial-next-nonum-sel fmt spatial_next_train_fmt norel_next_fmt
run_model s1-l3-spatial-tray-sel fmt spatial_rel2_train_fmt norel_rel_fmt
# 余裕があれば: 追加学習なしのモデルに、形式の説明つきの SG を与える（説明だけで SG を使えるか）
run_original norel_rel norel_rel_fmt
log "END"
touch $REC/logs/finished
