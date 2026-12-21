"""自作タスクを作るための処理: BDDL の配置範囲の書き換え、配置のサンプリング、対象物体の見え方の計測。

scripts/make_custom_task.py（評価の初期状態）と scripts/generate_demos.py（デモの配置）から使う。
"""

import re

import mujoco
import numpy as np
from libero.libero.envs import OffScreenRenderEnv
from robosuite.utils.errors import RandomizationError

from vla3dsg.config import settings
from vla3dsg.modules.scripted_demo.scripted import NOOP
from vla3dsg.modules.scene_graph.builder import _display_names, _support_relations

CAMERAS = ["agentview", "robot0_eye_in_hand"]


def set_region_range(bddl: str, region: str, rng: tuple[float, float, float, float]) -> str:
    """BDDL の :regions 内の指定した領域の :ranges を (x_min y_min x_max y_max) に書き換える。"""
    pattern = re.compile(rf"(\({re.escape(region)}\s*\(:target [^)]+\)\s*\(:ranges \(\s*)\([^)]*\)", re.S)
    if not pattern.search(bddl):
        raise ValueError(f"BDDL に領域 {region!r} が見つからない")
    return pattern.sub(lambda m: m.group(1) + "(" + " ".join(f"{v}" for v in rng) + ")", bddl, count=1)


def set_region_yaw(bddl: str, region: str, yaw: float) -> str:
    """BDDL の :regions 内の指定した領域の :yaw_rotation を yaw（rad、固定）に書き換える（固定物の向きを左右反転するときなど）。"""
    pattern = re.compile(rf"(\({re.escape(region)}\s*\(:target [^)]+\)\s*\(:ranges \(\s*\([^)]*\)\s*\)\s*\)\s*\(:yaw_rotation \(\s*)\([^)]*\)", re.S)
    if not pattern.search(bddl):
        raise ValueError(f"BDDL に領域 {region!r} の :yaw_rotation が見つからない")
    return pattern.sub(lambda m: m.group(1) + f"({yaw} {yaw})", bddl, count=1)


def remove_object(bddl: str, obj_id: str) -> str:
    """BDDL の :objects と :init から物体を取り除く（例: おとりのボウルを除いたシーン）。"""
    objects = re.search(r"\(:objects(.*?)\n  \)", bddl, re.S)
    if objects is None or not re.search(rf"\b{re.escape(obj_id)}\b", objects.group(1)):
        raise ValueError(f"BDDL の :objects に {obj_id!r} がない")
    lines = []
    for line in objects.group(1).splitlines():
        if re.search(rf"\b{re.escape(obj_id)}\b", line):
            names, _, category = line.partition(" - ")
            rest = [n for n in names.split() if n != obj_id]
            if not rest:
                continue
            line = "    " + " ".join(rest) + " - " + category
        lines.append(line)
    bddl = bddl[: objects.start(1)] + "\n".join(lines) + bddl[objects.end(1) :]
    # :init の (On <obj_id> ...) などを消す
    return re.sub(rf"\n\s*\((On|In) {re.escape(obj_id)} [^)]*\)", "", bddl)


def set_goal_object(bddl: str, obj_id: str) -> str:
    """掴む対象（:obj_of_interest の先頭と :goal の中の同じ物体）を obj_id に替える（例: 同じ配置で、もう一方のボウルを正解にする）。"""
    interest = re.search(r"\(:obj_of_interest\s*\n\s*(\w+)", bddl)
    if interest is None:
        raise ValueError("BDDL に :obj_of_interest がない")
    old = interest.group(1)
    if not re.search(rf"\b{re.escape(obj_id)}\b", bddl[: interest.start()]):
        raise ValueError(f"BDDL の :objects に {obj_id!r} がない")
    bddl = bddl[: interest.start(1)] + obj_id + bddl[interest.end(1) :]
    goal = re.search(r"\(:goal.*", bddl, re.S)
    if not re.search(rf"\b{re.escape(old)}\b", goal.group(0)):
        raise ValueError(f":goal に元の対象 {old!r} がない")
    return bddl[: goal.start()] + re.sub(rf"\b{re.escape(old)}\b", obj_id, goal.group(0))


def add_object(bddl: str, obj_id: str, category: str, region: str, rng: tuple[float, float, float, float]) -> str:
    """BDDL に物体を足す（例: おとりのボウル）。テーブル上の領域 region（範囲 rng）を作り、そこに置く。"""
    if re.search(rf"\b{re.escape(obj_id)}\b", bddl):
        raise ValueError(f"BDDL に {obj_id!r} がすでにある")
    table = re.search(r"\(:fixtures\s*\n\s*(\w+) - ", bddl).group(1)
    ranges = " ".join(f"{v}" for v in rng)
    entry = f"\n      ({region}\n          (:target {table})\n          (:ranges (\n              ({ranges})\n            )\n          )\n      )"
    bddl = re.sub(r"\(:regions", lambda m: m.group(0) + entry, bddl, count=1)
    same = re.search(rf"(\(:objects.*?\n\s*)([\w ]+?)( - {re.escape(category)}\n)", bddl, re.S)
    if same:  # 同じ種類の物体がすでにあれば同じ行に足す（LIBERO の BDDL の読み込みは種類ごとに 1 行）
        bddl = bddl[: same.end(2)] + f" {obj_id}" + bddl[same.end(2) :]
    else:
        bddl = re.sub(r"(\(:objects.*?)(\n  \))", lambda m: m.group(1) + f"\n    {obj_id} - {category}" + m.group(2), bddl, count=1, flags=re.S)
    return re.sub(r"\(:init", lambda m: m.group(0) + f"\n    (On {obj_id} {table}_{region})", bddl, count=1)


def _target_points(model: mujoco.MjModel, data: mujoco.MjData, target: str) -> tuple[np.ndarray, set[int]]:
    """対象物体の見た目用メッシュの頂点（世界座標）と、対象物体の geom の ID。"""
    geoms = {g for g in range(model.ngeom) if model.body(model.geom_bodyid[g]).name.startswith(f"{target}_")}
    points = []
    for g in geoms:
        if model.geom_type[g] != mujoco.mjtGeom.mjGEOM_MESH:
            continue
        mesh = model.geom_dataid[g]
        verts = model.mesh_vert[model.mesh_vertadr[mesh] : model.mesh_vertadr[mesh] + model.mesh_vertnum[mesh]]
        points.append(verts @ data.geom_xmat[g].reshape(3, 3).T + data.geom_xpos[g])
    points = np.concatenate(points)
    step = max(1, len(points) // settings.CUSTOM_TASK_VIS_MAX_POINTS)
    return points[::step], geoms


def ray_hits(model: mujoco.MjModel, data: mujoco.MjData, target: str, cam: str) -> list[str | None]:
    """カメラの画角内にある対象物体の表面の点ごとに、カメラからその点へ飛ばした光線が最初に当たる body の名前。

    最初に当たったのが対象物体（その点か、同じ物体の手前側の面）なら、その方向に対象が見えている。
    robosuite・mujoco.Renderer のセグメンテーション描画は、この環境（numpy 2、robosuite の描画コンテキストと併用）では
    正しく動かないため、描画に頼らない方法にしている。
    """
    points, _ = _target_points(model, data, target)
    cam_id = model.camera(cam).id
    origin = data.cam_xpos[cam_id].copy()
    rot = data.cam_xmat[cam_id].reshape(3, 3)  # 列: カメラの x・y・z 軸（-z が視線方向）
    tan_half = np.tan(np.deg2rad(model.cam_fovy[cam_id]) / 2)
    geom_id = np.zeros(1, dtype=np.int32)
    hits: list[str | None] = []
    for p in points:
        local = rot.T @ (p - origin)
        if local[2] >= 0 or abs(local[0] / -local[2]) > tan_half or abs(local[1] / -local[2]) > tan_half:
            continue  # カメラの後ろ、または画角の外
        vec = (p - origin) / np.linalg.norm(p - origin)
        hit = mujoco.mj_ray(model, data, origin, vec, None, 1, -1, geom_id) >= 0
        hits.append(model.body(model.geom_bodyid[int(geom_id[0])]).name if hit else None)
    return hits


def visible_points(env: OffScreenRenderEnv, target: str) -> dict[str, tuple[int, int]]:
    """カメラごとに、(画角内にある対象物体の表面の点の数, そのうちカメラから直接見える点の数)。"""
    model, data = env.env.sim.model._model, env.env.sim.data._data
    result = {}
    for cam in CAMERAS:
        hits = ray_hits(model, data, target, cam)
        result[cam] = (len(hits), sum(1 for h in hits if h is not None and h.startswith(f"{target}_")))
    return result


def visible_after_wait(env: OffScreenRenderEnv, state: np.ndarray, target: str) -> dict[str, int]:
    """評価と同じく初期状態から何もしないで待った後の、カメラごとに対象物体の直接見える点の数。

    待つあいだにロボットの姿勢が落ち着いて手首カメラの視点が変わるため、配置の直後には映らなくても、待った後に映ることがある
    （s2-l1-kitchen4 の経緯 のキャビネットの裏）。
    """
    env.reset()
    env.set_init_state(state)
    for _ in range(settings.LIBERO_NUM_STEPS_WAIT):
        env.step(NOOP)
    return {c: v[1] for c, v in visible_points(env, target).items()}


def visibility(env: OffScreenRenderEnv, target: str, occluder: str | None) -> dict:
    """対象物体の見え方。遮っている物体を遠くへどけた場合に見える点の数に対する割合で表す。"""
    e = env.env
    seen = visible_points(env, target)
    result: dict = {"visible_points": {c: v[1] for c, v in seen.items()}}
    if occluder:
        body_id = e.sim.model.body_name2id(e.get_object(occluder).root_body)
        orig = np.array(e.sim.model.body_pos[body_id])
        e.sim.model.body_pos[body_id] = orig + np.array([0.0, 0.0, -10.0])
        e.sim.forward()
        unoccluded = visible_points(env, target)
        e.sim.model.body_pos[body_id] = orig
        e.sim.forward()
        result["visible_points_without_occluder"] = {c: v[1] for c, v in unoccluded.items()}
        result["visible_ratio"] = {
            c: round(seen[c][1] / unoccluded[c][1], 3) if unoccluded[c][1] else None for c in CAMERAS
        }
    obs = e._get_observations(force_update=True)
    result["images"] = {cam: np.ascontiguousarray(obs[f"{cam}_image"][::-1, ::-1]) for cam in CAMERAS}
    return result


def make_env(bddl_file: str, **kwargs) -> OffScreenRenderEnv:
    """環境を作る。作るときの配置のサンプリング（乱数は固定されない）が、配置範囲の広いタスクでまれに失敗するため作り直す
    （配置は後で初期状態やシードで上書きする）。"""
    for attempt in range(settings.ENV_CREATE_RETRIES):
        try:
            return OffScreenRenderEnv(bddl_file_name=bddl_file, **kwargs)
        except RandomizationError:
            if attempt == settings.ENV_CREATE_RETRIES - 1:
                raise
    raise AssertionError


def body_positions(env: OffScreenRenderEnv) -> dict[str, np.ndarray]:
    e = env.env
    return {name: np.array(e.sim.data.body_xpos[e.obj_body_id[name]]) for name in e.objects_dict}


def sample_init_state(env: OffScreenRenderEnv, seed: int, check: bool = True, max_move: float | None = None) -> np.ndarray | None:
    """seed で配置をサンプリングし、何もしない動作で落ち着かせる。問題がなければ MuJoCo の状態を返す。

    check=False では判定をせずに状態を返す（生成済みのデモの配置を再現するとき。MuJoCo は直前の状態を引き継いで計算するため、
    同じシードでも判定がしきい値の付近で変わることがある）。

    物体が落ち着いた後も動いている、または配置の直後から水平方向に大きく動いた（固定物と重なって押し出された・
    倒れた）配置は None を返す。物体はテーブルの少し上に置かれて落ちるため、押し出し・転倒は水平方向の移動で判定する。
    max_move で水平方向の移動の上限を変えられる（省略時は settings.CUSTOM_TASK_MAX_SETTLE_MOVE）。
    """
    # LIBERO は reset（モデルの作り直し）のたびに扉・引き出しの開閉のサンプラーを足していき、消さない。そのままでは配置の前に使う
    # 乱数の数が reset の回数で変わり、同じシードでも配置が変わる（KITCHEN_SCENE4 の開いた引き出し）。空にしてから reset する
    env.env.object_property_initializers.clear()
    env.seed(seed)
    env.reset()
    sampled = body_positions(env)
    for _ in range(settings.LIBERO_NUM_STEPS_WAIT):
        env.step(NOOP)
    settled = body_positions(env)
    for _ in range(settings.CUSTOM_TASK_STABILITY_STEPS):
        env.step(NOOP)
    final = body_positions(env)
    moved = max(np.linalg.norm(settled[k][:2] - sampled[k][:2]) for k in sampled)
    drift = max(np.linalg.norm(final[k] - settled[k]) for k in sampled)
    limit = settings.CUSTOM_TASK_MAX_SETTLE_MOVE if max_move is None else max_move
    if check and (moved > limit or drift > settings.CUSTOM_TASK_MAX_DRIFT):
        return None
    return env.get_sim_state()


def too_close(env: OffScreenRenderEnv, state: np.ndarray, min_distance: float, allowed_on: dict[str, str] | None = None) -> bool:
    """評価と同じく初期状態から落ち着かせた後、動かせる物体どうしが min_distance より近いか、
    物体がテーブル以外の物（ほかの物体・固定物）に乗っている・触れているか、待つあいだに大きく動いたか。

    保存した状態では問題がなくても、読み込んで待つとコンロに乗る・隣の物体にもたれる・皿と重なった物体が弾かれてテーブルの外へ
    落ちることがある（MuJoCo の状態の読み込みが、保存したときの動きを完全には再現しない）ため、評価と同じ手順で確かめる。

    allowed_on（{物体: 乗せる相手}）を渡すと、その組だけは乗っていてよく（乗っていなければ除く）、その組の距離と接触は見ない。
    """
    allowed_on = allowed_on or {}
    pairs = {frozenset(p) for p in allowed_on.items()}
    env.reset()
    env.set_init_state(state)
    e = env.env
    names = _display_names(e)

    def bad_support() -> bool:
        sup = _support_relations(e, names)
        return set(sup) != set(allowed_on) or any(names[allowed_on[k]] not in sup[k][1] for k in sup)

    if bad_support():
        return True
    start = body_positions(env)
    for _ in range(settings.LIBERO_NUM_STEPS_WAIT):
        env.step(NOOP)
    pos = body_positions(env)
    ids = list(pos)
    if any(np.linalg.norm(pos[k] - start[k]) > settings.CUSTOM_TASK_MAX_SETTLE_MOVE for k in ids):
        return True
    if any(np.linalg.norm(pos[a][:2] - pos[b][:2]) < min_distance for i, a in enumerate(ids) for b in ids[i + 1 :] if frozenset((a, b)) not in pairs):
        return True
    if bad_support():
        return True
    owners = sorted([*e.objects_dict, *e.fixtures_dict], key=len, reverse=True)
    model, data = e.sim.model._model, e.sim.data._data

    def owner(geom: int) -> str | None:
        body = mujoco.mj_id2name(model, mujoco.mjtObj.mjOBJ_BODY, model.geom_bodyid[geom]) or ""
        return next((o for o in owners if body.startswith(o)), None)

    for c in data.contact[: data.ncon]:
        a, b = owner(c.geom1), owner(c.geom2)
        if a and b and a != b and (a in e.objects_dict or b in e.objects_dict) and "table" not in a + b and frozenset((a, b)) not in pairs:
            return True
    return False
