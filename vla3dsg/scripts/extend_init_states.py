"""自作スイートの初期状態（.pruned_init）を、既存の番号を変えずに後ろへ足す。

make_custom_task.py と同じ手順（シード 0 から順にサンプリングし、同じ条件で除外する）でサンプリングし直し、
先頭の既存の初期状態と一致することを確かめてから、足りない分を後ろに足す。
評価用（チェックポイントの選択用）の初期状態を、テスト用（既存の 0〜n-1 番）と重ならないように用意するため。
隠れた物体の判定（--occluder）を使ったタスクには対応しない。

    uv run python vla3dsg/scripts/extend_init_states.py --suite vla3dsg_spatial_next --n-total 30

EGL のエラーで止まることがあるため、タスクごとに別のプロセスで実行するとよい（--task-ids）。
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
from libero.libero.envs import OffScreenRenderEnv  # noqa: E402

from vla3dsg.modules.envs.custom_task_builder import sample_init_state, too_close  # noqa: E402


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--suite", required=True)
    parser.add_argument("--n-total", type=int, required=True, help="足したあとの初期状態の数")
    parser.add_argument("--task-ids", type=int, nargs="*", help="省略時は全タスク")
    parser.add_argument(
        "--max-trials-factor",
        type=int,
        default=settings.CUSTOM_TASK_MAX_TRIALS_FACTOR,
        help="有効な配置が n-total の何倍の試行で集まらなければ中止するか",
    )
    parser.add_argument(
        "--dry-run", action="store_true", help="一致の確認とサンプリングだけを行い、保存しない"
    )
    args = parser.parse_args()

    suite_dir = settings.CUSTOM_TASKS_DIR / args.suite
    spec_path = suite_dir / "tasks.json"
    spec = json.loads(spec_path.read_text())
    size = settings.LIBERO_OBS_SIZE
    for task_id, task in enumerate(spec["tasks"]):
        if args.task_ids and task_id not in args.task_ids:
            continue
        vis = task.get("visibility", {})
        if vis.get("occluder") or task.get("official_init"):
            sys.exit(f"{task['name']}: 隠れた物体の判定・公式の初期状態を使ったタスクには対応しない")
        old = torch.load(suite_dir / task["init_states_file"], weights_only=False)
        if len(old) >= args.n_total:
            print(f"task {task_id} {task['name']}: 既に {len(old)} 個")
            if not args.dry_run and vis.get("n_init") != len(old):
                vis["n_init"] = len(old)
                task["visibility"] = vis
                spec_path.write_text(json.dumps(spec, indent=2, ensure_ascii=False) + "\n")
            continue
        env = OffScreenRenderEnv(
            bddl_file_name=str(suite_dir / task["bddl_file"]), camera_heights=size, camera_widths=size
        )
        allowed_on = task.get("allowed_on")
        states, seed, rejected = [], 0, 0
        while len(states) < args.n_total:
            if seed >= args.n_total * args.max_trials_factor:
                sys.exit(f"{task['name']}: 有効な配置が集まらない（{len(states)}/{args.n_total}）")
            state = sample_init_state(env, seed, max_move=task.get("max_settle_move"))
            seed += 1
            if state is None or (
                task.get("min_distance") is not None
                and too_close(env, state, task["min_distance"], allowed_on)
            ):
                rejected += 1
                continue
            states.append(state)
        env.close()
        new = np.stack(states)
        if not np.allclose(new[: len(old)], old, atol=1e-6):
            diff = [i for i in range(len(old)) if not np.allclose(new[i], old[i], atol=1e-6)]
            sys.exit(
                f"{task['name']}: 既存の初期状態と一致しない（番号 {diff[:5]}…）。手順が変わった可能性があるため中止"
            )
        print(
            f"task {task_id} {task['name']}: 既存 {len(old)} 個と一致、{len(old)}〜{args.n_total - 1} 番を追加（除外 {rejected}、シード {seed - 1} まで）"
        )
        if args.dry_run:
            continue
        torch.save(new, suite_dir / task["init_states_file"])
        vis["n_init"] = args.n_total
        vis["n_rejected"] = rejected
        task["visibility"] = vis
        spec_path.write_text(
            json.dumps(spec, indent=2, ensure_ascii=False) + "\n"
        )  # タスクごとに書く（途中で止まっても合う）


if __name__ == "__main__":
    main()
