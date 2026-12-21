"""既存の LIBERO タスクの BDDL を元に、物体の配置を変えた自作タスクを作る。

1. 元の BDDL の配置範囲（:regions の :ranges）を書き換えて custom_tasks/<スイート>/<名前>.bddl に保存する
2. reset（配置のサンプリング）→ 何もしない動作で物体を落ち着かせ、問題のない配置だけを初期状態として集める
   - 物体が落ち着いた後も動いている、または配置の直後から水平方向に大きく動いた（固定物と重なって押し出された・倒れた）ものは除く
3. 対象物体の見え方（agentview・手首カメラから、遮っている物体をどけた場合に対して表面の何 % が直接見えるか）を測る
   - --occluder を付けた隠れたシーンでは、評価と同じく待った後（settings.LIBERO_NUM_STEPS_WAIT）にどちらかのカメラで対象が
     見える配置を除く（settings.CUSTOM_TASK_HIDDEN_MAX_VISIBLE_POINTS。手首カメラに映ると、画像だけで隠し場所が分かるため）
4. 初期状態（.pruned_init）と tasks.json を保存し、スイートの全タスクを複数の視点で描画した確認用の画像
   （previews/overview.png、visualization/scene_overview.py）を作り直す

    uv run python vla3dsg/scripts/make_custom_task.py --suite vla3dsg_goal --name hidden_decoy \\
        --base libero_goal/put_the_bowl_on_the_plate --language "Put the bowl on the plate" \\
        --region akita_black_bowl_region=-0.48,-0.27,-0.46,-0.25 --target akita_black_bowl_1 --occluder wine_rack_1 \\
        --add-object akita_black_bowl_2:akita_black_bowl=-0.10,-0.01,-0.08,0.01

--min-distance を付けると、評価と同じく初期状態から落ち着かせた後に、動かせる物体どうしの水平距離がそれより近い配置と、
物体がほかの物体・固定物（皿・コンロなど）に乗った・触れた配置を除く（ボウルを広い範囲に置く学習用のシーン。範囲が他の物体と重なるため）。
--allow-on <物体>=<相手> を付けると、その組だけは乗っていてよい（乗っていなければ除く。ボウルを箱やラメキンに乗せるシーン）。
ラメキンの上のボウルは置いた直後に滑るため、--max-settle-move で落ち着くまでの移動の上限を広げる。

--copy-init を付けると、配置を変えず元のタスクの公式の初期状態をそのまま使う（vla3dsg_goal の standard）。
--goal-object を付けると、掴む対象（BDDL の :obj_of_interest と :goal）をその物体に替える（vla3dsg_spatial の、同じ配置で
もう一方のボウルを正解にしたタスク。--copy-init と合わせると画像は元のタスクとまったく同じになる）。

--preview を付けると、初期状態を 1 件だけ作って画像と見え方を tmp/ に保存する（custom_tasks/ には書かない）。
--overview だけを付けると、タスクは作らず確認用の画像だけを作り直す（例: --suite vla3dsg_goal --overview）。
"""

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from vla3dsg.config import settings  # noqa: E402

settings.apply_runtime_env()

import numpy as np  # noqa: E402
import torch  # noqa: E402
from libero.libero import benchmark, get_libero_path  # noqa: E402
from libero.libero.envs import OffScreenRenderEnv  # noqa: E402
from PIL import Image  # noqa: E402

from vla3dsg.modules.envs.custom_task_builder import (  # noqa: E402
    add_object,
    body_positions,
    remove_object,
    sample_init_state,
    set_goal_object,
    set_region_range,
    set_region_yaw,
    too_close,
    visibility,
    visible_after_wait,
)
from vla3dsg.modules.visualization.scene_overview import render_overview  # noqa: E402


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--suite", required=True)
    parser.add_argument("--name", help="タスク名（ファイル名にも使う）")
    parser.add_argument(
        "--base", help="元のタスク。LIBERO のタスク（<スイート>/<タスク名>）か、custom_tasks/ からの BDDL のパス（例: vla3dsg_goal/standard.bddl）"
    )
    parser.add_argument("--language", help="ポリシーに渡す指示文")
    parser.add_argument("--region", action="append", default=[], help="<領域名>=x_min,y_min,x_max,y_max（複数可）")
    parser.add_argument("--yaw", action="append", default=[], help="<領域名>=<向き（rad）>（固定物の向きを変える。複数可）")
    parser.add_argument("--remove-object", action="append", default=[], help="シーンから取り除く物体（例: akita_black_bowl_2。複数可）")
    parser.add_argument(
        "--add-object", action="append", default=[], help="シーンに足す物体 <物体>:<種類>=x_min,y_min,x_max,y_max（例: おとりのボウル。複数可）"
    )
    parser.add_argument("--target", help="見え方を測る対象物体（例: akita_black_bowl_1）")
    parser.add_argument("--occluder", help="対象を遮っている固定物（見え方の比較用）")
    parser.add_argument("--goal-object", help="掴む対象をこの物体に替える（例: akita_black_bowl_2）")
    parser.add_argument("--copy-init", action="store_true", help="LIBERO のタスクの公式の初期状態をそのまま使う（配置を変えない対照用）")
    parser.add_argument("--min-distance", type=float, help="動かせる物体どうしの水平距離の下限（m）。乗った配置も除く")
    parser.add_argument(
        "--allow-on", action="append", default=[], help="--min-distance で、乗っていてよい組 <物体>=<相手>（乗っていなければ除く。複数可）"
    )
    parser.add_argument("--max-settle-move", type=float, help="置いた直後に落ち着くまでの水平移動の上限（m。省略時は settings の既定値）")
    parser.add_argument(
        "--max-trials-factor", type=int, default=settings.CUSTOM_TASK_MAX_TRIALS_FACTOR, help="有効な配置が n_init の何倍の試行で集まらなければ中止するか"
    )
    parser.add_argument("--max-steps", type=int, help="評価の最大ステップ数（省略時は既存の tasks.json の値、なければ settings の既定値）")
    parser.add_argument("--n-init", type=int, default=settings.CUSTOM_TASK_N_INIT)
    parser.add_argument("--preview", action="store_true")
    parser.add_argument("--overview", action="store_true", help="確認用の画像だけを作り直す")
    args = parser.parse_args()
    if args.overview:
        print(f"saved: {render_overview(args.suite)}")
        return
    allowed_on = dict(a.split("=", 1) for a in args.allow_on)
    for required in ("name", "base", "language", "target"):
        if getattr(args, required) is None:
            parser.error(f"--{required} が必要")

    if args.base.endswith(".bddl"):
        bddl = (settings.CUSTOM_TASKS_DIR / args.base).read_text()
    else:
        base_suite, base_task = args.base.split("/")
        bddl = (Path(get_libero_path("bddl_files")) / base_suite / f"{base_task}.bddl").read_text()
    for obj_id in args.remove_object:
        bddl = remove_object(bddl, obj_id)
    for spec in args.add_object:
        obj, values = spec.split("=")
        obj_id, category = obj.split(":")
        bddl = add_object(bddl, obj_id, category, f"{obj_id}_region", tuple(float(v) for v in values.split(",")))
    for spec in args.region:
        region, values = spec.split("=")
        bddl = set_region_range(bddl, region, tuple(float(v) for v in values.split(",")))
    for spec in args.yaw:
        region, value = spec.split("=")
        bddl = set_region_yaw(bddl, region, float(value))
    if args.goal_object:
        bddl = set_goal_object(bddl, args.goal_object)

    out_dir = settings.TMP_DIR / "make_custom_task" / args.name if args.preview else settings.CUSTOM_TASKS_DIR / args.suite
    out_dir.mkdir(parents=True, exist_ok=True)
    bddl_path = out_dir / f"{args.name}.bddl"
    bddl_path.write_text(bddl)

    size = settings.LIBERO_OBS_SIZE
    env = OffScreenRenderEnv(bddl_file_name=str(bddl_path), camera_heights=size, camera_widths=size)
    n_target = 1 if args.preview else args.n_init
    states, vis_list, wait_list, rejected, rejected_visible = [], [], [], 0, 0
    seed = 0
    if args.copy_init:
        base_suite, base_task = args.base.split("/")
        suite = benchmark.get_benchmark_dict()[base_suite]()
        official = suite.get_task_init_states([t.name for t in suite.tasks].index(base_task))
        for state in official[:n_target]:
            env.reset()
            env.set_init_state(state)
            states.append(state)
            vis_list.append(visibility(env, args.target, args.occluder))
    while len(states) < n_target:
        if seed >= n_target * args.max_trials_factor:
            raise RuntimeError(f"有効な配置が集まらない（{len(states)}/{n_target}、除外 {rejected}）。配置範囲を見直すこと")
        state = sample_init_state(env, seed, max_move=args.max_settle_move)
        seed += 1
        if state is None or (args.min_distance is not None and too_close(env, state, args.min_distance, allowed_on)):
            rejected += 1
            continue
        vis = visibility(env, args.target, args.occluder)
        if args.occluder:
            seen = visible_after_wait(env, state, args.target)
            if max(seen.values()) > settings.CUSTOM_TASK_HIDDEN_MAX_VISIBLE_POINTS:
                rejected += 1
                rejected_visible += 1
                continue
            wait_list.append(seen)
        states.append(state)
        vis_list.append(vis)

    first = vis_list[0]
    if args.preview:
        for cam, img in first["images"].items():
            Image.fromarray(img).save(out_dir / f"{args.name}_{cam}.png")
    stats = {
        "target": args.target,
        "occluder": args.occluder,
        "n_init": len(states),
        "n_rejected": rejected,
        "target_position_last": [round(float(v), 3) for v in body_positions(env)[args.target]],
    }
    if args.occluder:
        ratios = [v["visible_ratio"]["agentview"] for v in vis_list if v["visible_ratio"]["agentview"] is not None]
        stats["agentview_visible_ratio"] = {"mean": round(float(np.mean(ratios)), 3), "max": round(float(np.max(ratios)), 3)}
        stats["wrist_visible_ratio_first"] = first["visible_ratio"]["robot0_eye_in_hand"]
        if wait_list:  # --copy-init では測らない
            stats["n_rejected_visible_after_wait"] = rejected_visible
            stats["visible_points_after_wait_max"] = {c: max(w[c] for w in wait_list) for c in wait_list[0]}
    stats["visible_points_first"] = first["visible_points"]
    env.close()

    if not args.preview:
        torch.save(np.stack(states), out_dir / f"{args.name}.pruned_init")
        spec_path = out_dir / "tasks.json"
        spec = json.loads(spec_path.read_text()) if spec_path.exists() else {"max_steps": settings.CUSTOM_TASK_MAX_STEPS, "tasks": []}
        if args.max_steps is not None:
            spec["max_steps"] = args.max_steps
        entry = {
            "name": args.name,
            "language": args.language,
            "bddl_file": f"{args.name}.bddl",
            "init_states_file": f"{args.name}.pruned_init",
            "base": args.base,
            "regions": args.region,
            **({"yaw": args.yaw} if args.yaw else {}),
            "official_init": args.copy_init,
            "goal_object": args.goal_object,
            "removed_objects": args.remove_object,
            "added_objects": args.add_object,
            "min_distance": args.min_distance,
            **({"allowed_on": allowed_on} if allowed_on else {}),
            **({"max_settle_move": args.max_settle_move} if args.max_settle_move else {}),
            "visibility": stats,
        }
        # 作り直すときは同じ位置に置く（タスク ID は settings.DEMO_TASK_SPECS などで番号で参照されるため）
        names = [t["name"] for t in spec["tasks"]]
        if args.name in names:
            spec["tasks"][names.index(args.name)] = entry
        else:
            spec["tasks"].append(entry)
        spec_path.write_text(json.dumps(spec, indent=2, ensure_ascii=False))
        print(f"saved: {render_overview(args.suite)}")
    print(json.dumps(stats, indent=2, ensure_ascii=False))
    print(f"saved: {out_dir}")


if __name__ == "__main__":
    main()
