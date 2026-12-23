"""MolmoAct2 の LIBERO 評価を実行し、結果を条件とともに results/<name>/ に保存する。

lerobot-eval の出力先も results/<name>/ にする（eval_info.json と videos/）。
実行ログは results/<name>/eval.log に保存する（videos/ と eval.log は git 管理外）。

    uv run python vla3dsg/scripts/run_eval.py --name prep-baseline --suite libero_spatial,libero_object,libero_goal,libero_10 \
        --task-ids 0 1 2 3 4 5 6 7 8 9 --n-episodes 5 --annotated-video
    uv run python vla3dsg/scripts/run_eval.py --name prep-baseline --suite libero_spatial,libero_goal \
        --task-ids 0 5 --n-episodes 2 --annotated-video
"""

import argparse
import json
import subprocess
import sys
import time
from pathlib import Path
from typing import Any, TextIO

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from vla3dsg.config import settings  # noqa: E402
import vla3dsg.modules.envs  # noqa: E402, F401  自作スイート（custom_tasks/）を LIBERO に登録する（タスク数の取得に必要）
from vla3dsg.modules.prompting import prompt_condition  # noqa: E402
from vla3dsg.modules.visualization import rollout_video  # noqa: E402

settings.apply_runtime_env()

from lerobot.envs.libero import _get_suite  # noqa: E402
from lerobot.scripts import lerobot_eval  # noqa: E402


def git_info() -> dict[str, str | bool]:
    def run(*cmd: str) -> str:
        return subprocess.run(cmd, cwd=settings.REPO_ROOT, capture_output=True, text=True).stdout.strip()

    return {
        "commit": run("git", "rev-parse", "HEAD"),
        "upstream_base": run("git", "merge-base", "HEAD", "upstream/main"),
        "dirty": bool(run("git", "status", "--porcelain", "--", "src", "vla3dsg/modules/envs", "vla3dsg/config")),
    }


class _Tee:
    """標準出力・標準エラーを画面とログファイルの両方に書く。"""

    def __init__(self, stream: TextIO, log: TextIO) -> None:
        self.stream, self.log = stream, log

    def write(self, data: str) -> int:
        self.log.write(data)
        return self.stream.write(data)

    def flush(self) -> None:
        self.log.flush()
        self.stream.flush()

    def __getattr__(self, name: str) -> Any:
        return getattr(self.stream, name)


def install_init_offset(offset: int) -> None:
    """LiberoEnv が使う初期状態の番号を offset だけずらす（エピソード i は offset + i 番の初期状態）。"""
    from lerobot.envs.libero import LiberoEnv

    orig_init = LiberoEnv.__init__

    def init_with_offset(self: LiberoEnv, *args: Any, **kwargs: Any) -> None:
        orig_init(self, *args, **kwargs)
        self.init_state_id += offset

    LiberoEnv.__init__ = init_with_offset


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--name", required=True, help="results/ 以下の保存先（例: prep-baseline）")
    parser.add_argument("--suite", default="libero_goal", help="カンマ区切りで複数指定できる")
    parser.add_argument("--task-ids", type=int, nargs="*", help="省略時はスイートの全タスク（複数スイートでは必須）")
    parser.add_argument("--n-episodes", type=int, default=5, help="1タスクあたりのエピソード数")
    parser.add_argument(
        "--annotated-video", action="store_true", help="2 視点を並べた実時間の動画で保存する（先頭 N 本＋失敗）"
    )
    parser.add_argument(
        "--prompt-condition",
        default="base",
        choices=list(settings.PROMPT_CONDITIONS),
        help="指示文の条件（settings.PROMPT_CONDITIONS）",
    )
    parser.add_argument(
        "--save-all-videos", action="store_true", help="--annotated-video で、成功も含めて全エピソードの動画を保存する"
    )
    parser.add_argument(
        "--init-offset",
        type=int,
        default=0,
        help="初期状態をこの番号から使う（評価用とテスト用の初期状態を分けるため。テスト用は 0 番から）",
    )
    parser.add_argument(
        "--policy-path", help="追加学習したチェックポイント（<出力先>/checkpoints/<ステップ>/pretrained_model）。省略時は元の MolmoAct2"
    )
    args = parser.parse_args()

    if args.save_all_videos:
        settings.VIDEO_SAVE_FIRST_N = 10**9
    suites = args.suite.split(",")
    if args.task_ids:
        task_ids = args.task_ids
    elif len(suites) == 1:
        task_ids = list(range(len(_get_suite(suites[0]).tasks)))
    else:
        sys.exit("複数スイートでは --task-ids を指定すること")
    if args.init_offset:
        # 初期状態の数を超えると LeRobot は先頭に戻って使うため（テスト用と重なる）、足りなければ止める
        for suite in suites:
            for t in task_ids:
                n_init = len(_get_suite(suite).get_task_init_states(t))
                if args.init_offset + args.n_episodes > n_init:
                    sys.exit(f"{suite} のタスク {t} の初期状態は {n_init} 個で、{args.init_offset} 番から {args.n_episodes} 本は使えない")
    res_dir = settings.RESULTS_DIR / args.name
    if res_dir.exists():
        sys.exit(f"{res_dir} は既に存在する。別の --name を指定すること")

    eval_args = settings.molmoact2_eval_args(args.suite, task_ids, args.n_episodes, res_dir)
    if args.policy_path:
        # 学習時の設定（config.json）を読み、評価の設定（dtype・正規化など）だけを上書きする
        eval_args = [a for a in eval_args if not a.startswith(("--policy.type=", "--policy.checkpoint_path="))]
        eval_args.insert(0, f"--policy.path={args.policy_path}")
        # 学習データ（lerobot/libero と同じ形式）は手首カメラを image2 と呼ぶ
        eval_args.append('--rename_map={"observation.images.wrist_image": "observation.images.image2"}')
    conditions = {
        "suite": args.suite,
        "task_ids": task_ids,
        "n_episodes_per_task": args.n_episodes,
        "init_offset": args.init_offset,
        "prompt_condition": args.prompt_condition,
        "prompt_condition_desc": settings.PROMPT_CONDITIONS[args.prompt_condition],
        "annotated_video": args.annotated_video,
        "video_save": {"first_n": settings.VIDEO_SAVE_FIRST_N, "failures": settings.VIDEO_SAVE_FAILURES},
        "checkpoint": args.policy_path or settings.MOLMOACT2_CHECKPOINT,
        "norm_tag": settings.MOLMOACT2_NORM_TAG,
        "dtype": settings.MOLMOACT2_DTYPE,
        "num_steps_wait": settings.LIBERO_NUM_STEPS_WAIT,
        "seed": settings.SEED,
        "eval_seed": settings.EVAL_SEED,
        "git": git_info(),
        "started_at": time.strftime("%Y-%m-%d %H:%M:%S"),
        "lerobot_eval_args": eval_args,
    }

    if args.init_offset:
        install_init_offset(args.init_offset)
    prompt_condition.install(args.prompt_condition)
    if args.annotated_video:
        rollout_video.install()
    sys.argv = [sys.argv[0], *eval_args]
    res_dir.mkdir(parents=True)
    t0 = time.perf_counter()
    # lerobot のロガーが stderr を保持するため、プロセス終了までログファイルを開いたままにする
    log = open(res_dir / "eval.log", "w")  # noqa: SIM115
    sys.stdout, sys.stderr = _Tee(sys.stdout, log), _Tee(sys.stderr, log)
    lerobot_eval.main()
    conditions["wall_s"] = round(time.perf_counter() - t0, 1)

    info = json.loads((res_dir / "eval_info.json").read_text())
    if args.annotated_video:
        # 保存しなかった動画（先頭 N 本以降の成功エピソード）のパスを除く
        def _existing(paths: list[str]) -> list[str]:
            return [p for p in paths if Path(p).exists()]

        for task in info["per_task"]:
            task["metrics"]["video_paths"] = _existing(task["metrics"].get("video_paths", []))
        for group in [*info["per_group"].values(), info["overall"]]:
            group["video_paths"] = _existing(group.get("video_paths", []))
        (res_dir / "eval_info.json").write_text(json.dumps(info, indent=2, ensure_ascii=False))
    per_task = [
        {
            "suite": t["task_group"],
            "task_id": t["task_id"],
            "instruction": _get_suite(t["task_group"]).get_task(t["task_id"]).language,
            "successes": t["metrics"]["successes"],
            "pc_success": t["pc_success"],
        }
        for t in info["per_task"]
    ]
    summary = {
        "pc_success": info["overall"]["pc_success"],
        "n_success": info["overall"]["n_success"],
        "n_episodes": info["overall"]["n_episodes"],
        "pc_success_ci95": info["overall"]["pc_success_ci95"],
        "per_suite": {g: v["pc_success"] for g, v in info["per_group"].items()},
        "per_task": per_task,
    }

    # 実際に使ったプロンプトと SG（エピソードごと）
    with open(res_dir / "prompts.jsonl", "w") as f:
        for record in prompt_condition.records:
            f.write(json.dumps(record, ensure_ascii=False) + "\n")
    (res_dir / "conditions.json").write_text(json.dumps(conditions, indent=2, ensure_ascii=False))
    (res_dir / "summary.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False))
    print(json.dumps(summary, indent=2, ensure_ascii=False))
    print(f"saved: {res_dir}")


if __name__ == "__main__":
    main()
