"""年末年始の自動実験（results/seminar/winter-auto/）の進み具合を、results/seminar/winter-auto/progress.md に書く。

6000ada から結果（summary.json・selection.json・status.log）を写したあとに、winter_status.sh から呼ぶ。
数値は回数（x/20 など）で書き、2 つの結果を並べるときは「|」で区切る。

    uv run python vla3dsg/scripts/winter_report.py [--nas-usage "<NAS の使用量>"]
"""

import argparse
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from vla3dsg.config import settings  # noqa: E402

REC = settings.RESULTS_DIR / "seminar" / "winter-auto"
EXPS = {  # 実験 → (呼び方, スイート, 学習にないタスク, モデルと条件)
    "s1-l2-spatial-next-nonum-sel": (
        "実験１（レベル 2）",
        "vla3dsg_spatial_next",
        {12, 13, 14, 15, 16, 17, 18, 19},
        {"base": "base", "sg": "norel_next", "fmt": "norel_next_fmt"},
    ),
    "s1-l3-spatial-tray-sel": (
        "実験２（レベル 3）",
        "vla3dsg_spatial_rel2",
        {3, 7, 11, 15},
        {"base": "base", "sg": "norel_rel", "fmt": "norel_rel_fmt"},
    ),
    "s1-l1-spatial-sel": (
        "予備実験（レベル 1）",
        "vla3dsg_spatial",
        set(),
        {"base": "base", "nosg": "norel", "sg": "norel_short"},
    ),
}
MODEL_NAMES = {
    "base": "① 自然言語の指示",
    "nosg": "② 位置関係なし",
    "sg": "③ 位置関係なし＋SG",
    "fmt": "④ 形式の説明＋SG",
}


def scenes(suite: str) -> list[str]:
    return [
        t["name"] for t in json.loads((settings.CUSTOM_TASKS_DIR / suite / "tasks.json").read_text())["tasks"]
    ]


def count(root: Path, names: list[str], cond: str) -> tuple[int, int, int]:
    """(成功数, 本数, そろったタスク数)"""
    s = n = k = 0
    for sc in names:
        f = root / sc / cond / "summary.json"
        if f.exists():
            d = json.loads(f.read_text())
            s, n, k = s + d["n_success"], n + d["n_episodes"], k + 1
    return s, n, k


def fmt(c: tuple[int, int, int], n_tasks: int) -> str:
    if c[2] == 0:
        return "—"
    return f"{c[0]}/{c[1]}" + ("" if c[2] == n_tasks else f"（{c[2]}/{n_tasks} タスク）")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--nas-usage", default="不明")
    args = parser.parse_args()

    lines = [
        "# 年末年始の自動実験の進み具合",
        "",
        f"更新: {time.strftime('%Y-%m-%d %H:%M')}（毎朝 winter_status.sh が自動で書く）。NAS の使用量: {args.nas_usage}",
        "",
        "計画と、確認して変えた点は `README.md`。表は回数。学習したタスク | 学習にないタスク。",
        "",
    ]
    for exp, (title, suite, held, models) in EXPS.items():
        names = scenes(suite)
        train_names = [s for i, s in enumerate(names) if i not in held]
        held_names = [s for i, s in enumerate(names) if i in held]
        lines += [f"## {title}: `{exp}`", ""]
        lines += [
            "| モデル | 状態 | 選んだステップ | テスト（選んだもの） | テスト（最後のもの） | 誤った SG（学習にない、選んだもの） | SG なし（学習にない、選んだもの） |",
            "|---|---|---|---|---|---|---|",
        ]
        for model, cond in models.items():
            root = settings.RESULTS_DIR / exp / model
            done = (root / "done").exists() or (root / ".done").exists()
            sel = (
                json.loads((root / "selection.json").read_text())
                if (root / "selection.json").exists()
                else None
            )
            steps = sorted(p.name for p in root.glob("step*")) if root.exists() else []
            state = "終わり" if done else ("評価中" if steps else ("学習中か未着手" if not done else ""))
            best = sel["best"] if sel else None
            last = steps[-1][4:] if steps else None

            def test(step: str | None, c: str, which: list[str]) -> str:
                if step is None:
                    return "—"
                return fmt(count(root / f"step{step}" / "test", which, c), len(which))

            def both(step: str | None) -> str:
                a = test(step, cond, train_names)
                return a if not held_names else f"{a} \\| {test(step, cond, held_names)}"

            wrong = test(best, f"{cond}_wrong", held_names) if held_names and model != "base" else "—"
            nosg = test(best, "norel", held_names) if held_names and model != "base" else "—"
            lines.append(
                f"| {MODEL_NAMES[model]} | {state} | {best or '—'} | {both(best)} | {both(last)} | {wrong} | {nosg} |"
            )
        lines.append("")
    orig = settings.RESULTS_DIR / "s1-l3-spatial-tray-sel" / "original" / "test"
    if orig.exists():
        names = scenes("vla3dsg_spatial_rel2")
        lines += ["## 元のモデル（追加学習なし）、実験２の配置", "", "| 条件 | 全 16 タスク |", "|---|---|"]
        for c in ("base", "norel_rel", "norel_rel_fmt"):
            lines.append(f"| {c} | {fmt(count(orig, names, c), len(names))} |")
        lines.append("")
    status = REC / "status.log"
    if status.exists():
        log = status.read_text().splitlines()
        fails = [s for s in log if " FAIL " in f" {s[20:]} " or s[20:].startswith("FAIL")]
        lines += ["## 最近の記録（status.log の最後の 15 行）", "", "```", *log[-15:], "```", ""]
        lines += ["## エラー（FAIL）", ""] + ([f"- {s}" for s in fails] or ["- なし"]) + [""]
    (REC / "progress.md").write_text("\n".join(lines))
    print(REC / "progress.md")


if __name__ == "__main__":
    main()
