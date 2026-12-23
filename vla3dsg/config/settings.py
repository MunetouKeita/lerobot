"""VLA×3DSG の設定値を一元管理する。"""

import os
from pathlib import Path

# パス
VLA3DSG_DIR = Path(__file__).resolve().parents[1]
REPO_ROOT = VLA3DSG_DIR.parent
# 実験結果。1 実験 = results/<名前>/（要約・条件は git 管理、videos/ と eval.log は管理外）
RESULTS_DIR = VLA3DSG_DIR / "results"
# テスト・計測スクリプトの使い捨て出力。git 管理外で、いつ消してもよい
TMP_DIR = VLA3DSG_DIR / "tmp"
# 自作スイート（BDDL・初期状態・tasks.json）。envs/custom_suites.py が登録する
CUSTOM_TASKS_DIR = VLA3DSG_DIR / "custom_tasks"

# ヘッドレス描画と再現性のための環境変数（MuJoCo / torch の import 前に適用する）
RUNTIME_ENV = {
    "MUJOCO_GL": "egl",
    "PYOPENGL_PLATFORM": "egl",
    "OMP_NUM_THREADS": "1",
    "MKL_NUM_THREADS": "1",
}


def apply_runtime_env() -> None:
    """未設定の環境変数だけを設定する。"""
    for key, value in RUNTIME_ENV.items():
        os.environ.setdefault(key, value)


# シード
SEED = 1000
EVAL_SEED = 1000

# LIBERO 環境
LIBERO_OBS_SIZE = 360  # LeRobot の LiberoEnv 設定の既定値（縦横共通）
# reset 後の no-op ステップ数。MolmoAct2 の LIBERO 報告値は 50 で測定されている
LIBERO_NUM_STEPS_WAIT = 50
LIBERO_CONTROL_FPS = 20  # robosuite の制御周期。動画を実時間で保存するのに使う
# 評価動画の保存（run_eval.py --annotated-video 時）: 各タスクの先頭 N 本と、それ以降の失敗エピソード
VIDEO_SAVE_FIRST_N = 10
VIDEO_SAVE_FAILURES = True

# デモ動画のテロップ
DEMO_FONT_PATH = "/usr/share/fonts/opentype/noto/NotoSansCJK-Medium.ttc"  # 日本語表示用（fonts-noto-cjk）
# 発表資料と比較動画の配色（意味を固定し、ほかの意味には使わない。scripts/make_comparison_video.py）
SEMINAR_COLORS = {
    "proposed": "#85023E",  # 提案・注目する条件（SG あり、公式デモも混ぜる、指示どおりに動いた例）、成功（九大カラー）
    "baseline": "#6B7280",  # 比較・ベースライン（追加学習なし、SG なし、自作デモだけ、指示に従わない例）、失敗（灰）
    "text": "#1F2937",  # 普通の文字（背景は白）
    "caution": "#2F4A6D",  # 課題・注意を示したいときだけ（紺）
}
DEMO_HOLD_LAST_S = 1.0  # 各エピソードの最後のフレームを止めて見せる秒数
DEMO_EPISODES_PER_TASK = 1  # デモ動画に載せるエピソード数（成功率は全エピソードから計算）
# MolmoAct2 のドキュメントの評価コマンドに合わせる
LIBERO_CAMERA_NAME_MAPPING = {
    "agentview_image": "image",
    "robot0_eye_in_hand_image": "wrist_image",
}

# 自作タスクの生成（scripts/make_custom_task.py）
CUSTOM_TASK_MAX_STEPS = 300  # libero_spatial・object は 280、goal は 300。vla3dsg_goal は 400（隠れたシーンはスクリプト制御でも 300 を超えることが多いため。2026-10-26）
CUSTOM_TASK_N_INIT = 50  # 初期状態の数（元の LIBERO と同じ）
CUSTOM_TASK_STABILITY_STEPS = 50  # 落ち着いた後、さらに何もしないで進めて動きを確かめるステップ数
CUSTOM_TASK_MAX_SETTLE_MOVE = 0.02  # m。配置の直後から落ち着くまでに水平方向にこれ以上動いた配置は除く（押し出し・転倒）
CUSTOM_TASK_MAX_DRIFT = 0.005  # m。落ち着いた後にこれ以上動く配置は除く
# 隠れたシーン（--occluder を付けたタスク）では、評価の待ちの後にどちらかのカメラで対象がこれより多く見える配置を除く
# （s2-l1-kitchen4 の経緯 で、ワインラックの裏のボウルが手首カメラに映り、SG なしでも隠し場所が分かった。2026-11-20）
CUSTOM_TASK_HIDDEN_MAX_VISIBLE_POINTS = 2
CUSTOM_TASK_MAX_TRIALS_FACTOR = 4  # 有効な配置が n_init の何倍の試行で集まらなければ中止するか
ENV_CREATE_RETRIES = 5  # 環境を作るときの配置のサンプリングが失敗したときに作り直す回数（配置範囲の広いタスクでまれに失敗する）
CUSTOM_TASK_VIS_MAX_POINTS = 400  # 見え方を測るときに使う対象物体の表面の点の数（メッシュの頂点を間引く）

# スクリプト制御による pick-and-place（scripted_demo/scripted.py）。正解の位置へ手先を動かす
# 2026-11-13 に公式デモの速さ・止まり方に近づけた（GAIN 25・SPEED 0.8・SLOW 0.3・ACCEL 0.1・STALL_STEPS 10・PASS_TOL 0.01・
# 掴む／放す後の待ち 15・15・DEMO_EXTRA_VIA_PROB 0.5・DEMO_SPEED_RANGE (0.7, 1.0) から変更。それ以前のデモはこの古い値。比較は experiments.md s1-l1-spatial）
SCRIPTED_GAIN = 40.0  # 手先の位置の誤差（m）に掛けて、移動量の指令（-1〜1）にする
SCRIPTED_SPEED = 1.3  # 移動の指令の大きさ（3 軸まとめたベクトルの長さ）の上限
SCRIPTED_SLOW_SPEED = 0.5  # 掴む・置く直前に下ろすときの速さの上限
SCRIPTED_SLOW_DZ = 0.03  # m。掴む・置く高さのこれだけ上から、ゆっくり下ろす
SCRIPTED_ACCEL = 0.15  # 移動・回転の指令の 1 ステップあたりの変化量の上限（加速・減速をなめらかにする）
SCRIPTED_ROT_GAIN = 1.0  # 手先の向きの初期からのずれ（回転ベクトル、rad）に掛けて、回転の指令にする
SCRIPTED_STALL_STEPS = 5  # このステップ数の間に
SCRIPTED_STALL_MOVE = 0.002  # m。手先がこれだけしか動かなければ、止まった（物体に当たっている）とみなして次の動作へ進む
SCRIPTED_TOL = 0.01  # m。各経由点にこれより近づいたら次へ進む
SCRIPTED_PASS_TOL = 0.04  # m。途中の点（真上・持ち上げ・運ぶ途中）で次へ進む距離。大きくすると止まらずに通り過ぎる
SCRIPTED_GRASP_HOLD = 10  # 閉じる指令を出してから持ち上げるまでのステップ数
SCRIPTED_RELEASE_HOLD = 5  # 放す指令を出してから手先を上げるまでのステップ数
SCRIPTED_GRASP_OFFSET = (-0.04, 0.0, 0.01)  # m。ボウルの中心から見た掴む点（ロボット側の縁）
SCRIPTED_APPROACH_DZ = 0.12  # m。掴む点の上のこの高さから下ろす
SCRIPTED_LIFT_DZ = 0.15  # m。掴んだ後に持ち上げる高さ
SCRIPTED_VIA_DZ = 0.25  # m。障害物を避ける経由点の高さ（掴む点から）
SCRIPTED_RELEASE_DZ = 0.04  # m。置き場所の上のこの高さで放す
SCRIPTED_MAX_STEPS = 600  # 1 エピソードの動作指令の上限（robosuite の horizon 1000 から、待機の 50 ステップを引いても十分に小さく）
SCRIPTED_ACTION_MAX = 0.9375  # 移動量の指令の上限（LIBERO の公式デモの動作の範囲 ±0.9375 に合わせる）

# スクリプト制御によるデモの生成（scripts/generate_demos.py）
DEMO_DIR = VLA3DSG_DIR / "data"  # 生成したデータセット（LeRobot 形式、git 管理外）
DEMO_SEED_START = 100_000  # 配置のサンプリングのシード。評価の初期状態（make_custom_task.py はシード 0 から）と重ならないようにする
DEMO_MAX_TRIALS_FACTOR = 10  # 成功したデモが n_episodes の何倍の試行で集まらなければ中止するか（広い範囲の配置は約 8 割が除かれる）
DEMO_IMAGE_SIZE = 256  # lerobot/libero と同じ
DEMO_FPS = 10  # lerobot/libero の表記に合わせる（実際の制御は 20Hz で、1 フレーム = 1 制御ステップ）
DEMO_GRASP_JITTER = 0.0  # m。掴む点を水平方向にずらす幅（縁を掴む動作はずれに敏感で、0.005 でも半分ほど掴み損ねるため 0）
DEMO_VIA_JITTER = 0.02  # m。経由点を水平方向にずらす幅
DEMO_MOVE_NOISE = 0.02  # 移動の指令に加える揺らぎ（1 ステップあたりの標準偏差）
DEMO_ROT_NOISE = 0.01  # 回転の指令に加える揺らぎ
# 経路のばらつき（rng を渡したとき、デモごとに決める）
DEMO_HEIGHT_JITTER = 0.03  # m。近づく高さ・持ち上げる（運ぶ）高さ・経由点の高さを、それぞれ ± この範囲で変える
DEMO_EXTRA_VIA_PROB = 0.0  # 掴んだ所から置き場所までの途中に、経由点を 1 つ足す確率（タスクに経由点がない場合）
DEMO_EXTRA_VIA_SIDE = 0.08  # m。足す経由点を、まっすぐな経路の中点から横へずらす幅（±）
DEMO_SPEED_RANGE = (0.85, 1.0)  # 速さの上限（SCRIPTED_SPEED・SCRIPTED_SLOW_SPEED）に掛ける倍率の範囲
SCRIPTED_RIM_RADIUS = 0.04  # m。ボウルの中心から縁を掴む点までの水平距離（grasp_angles で掴む点を決めるとき）
SCRIPTED_RIM_DZ = 0.01  # m。縁を掴む点の、ボウルの中心からの高さ
DEMO_OFFICIAL_DATASET = "lerobot/libero"  # 比べる公式デモ（generate_demos.py --report）
DEMO_OFFICIAL_TASK = "libero_goal/put_the_bowl_on_the_plate"  # 自作のシーンのタスクと比べる公式デモ
DEMO_REPORT_N_EPISODES = 20  # 統計に使うエピソード数（各グループ）
DEMO_SG_CONDITION = "base_short"  # SG 付きのデータセット（make_sg_dataset.py）の指示文のプロンプト条件（評価と同じ関数で作る）
DEMO_REPORT_STALL_MOVE = 0.001  # m。1 ステップの手先の移動がこれ未満なら「止まっている」と数える
DEMO_NOISE_THETA = 0.1  # 揺らぎが 0 に戻る速さ（オルンシュタイン＝ウーレンベック過程）
# タスクごとのスクリプト制御の設定: 掴む物体、置き場所、経由点（世界座標の x, y）、掴む点（省略時は SCRIPTED_GRASP_OFFSET）、
# 掴む前に手先を鉛直軸まわりに回す角度（度）。開いた指は初期の向きでは y 方向に並ぶため、x 方向の縁を掴むときは 90° 回して
# 指が縁の壁を挟むようにする（回さないと片方の指が縁に乗って下りられず、押し続ける）
# grasp_angles: 縁を掴む向きの範囲（度。ボウルの中心から見て 0 = 手前（+x）、90 = 左（+y）、180 = ロボット側）。指定すると、
# 掴む点と手先の向きを grasp_offset・grasp_yaw_deg の代わりにこの角度から決める（rng を渡すと範囲内でランダム、渡さないと中央）
# grasp_angles と grasp_yaw_deg を両方指定すると、掴む点は角度から決め、手先の向きは grasp_yaw_deg にする（縁の向きに合わせて回さない）
DEMO_TASK_SPECS = {
    # libero_goal の put the bowl on the plate を元にしたスイート
    "vla3dsg_goal": {
        # 縁を掴む向きの範囲は、角度ごとに 4 回ずつ試して全部成功した範囲（経路のランダム化あり。tmp の調査、2026-10-26）
        0: {"target": "akita_black_bowl_1", "dest": "plate_1", "via": [], "grasp_angles": (-60.0, 150.0)},  # 標準
        1: {"target": "akita_black_bowl_1", "dest": "plate_1", "via": [], "grasp_angles": (120.0, 270.0)},  # 場所シャッフル
        # ワインラックの裏: 手先を大きく回すと前腕がラックに当たる（ロボット側の縁は 3/8）。左の縁の付近（75〜120°）なら成功する
        2: {"target": "akita_black_bowl_1", "dest": "plate_1", "via": [(-0.47, 0.02)], "grasp_angles": (75.0, 120.0)},
        3: {"target": "akita_black_bowl_1", "dest": "plate_1", "via": [(-0.47, 0.02)], "grasp_angles": (75.0, 120.0)},
    },
    # libero_90 の KITCHEN_SCENE4（put the black bowl on top of the cabinet）を元にしたスイート。置き場所はキャビネットの天面
    # 掴む向きは段階 1（s1-l1-spatial）と同じく、手先を回さずに左の縁（75〜105°）を掴む（各角度 5 回ずつ試し、3 シーンとも 4〜5/5 成功。2026-11-19）
    # 以前（s2-l1-kitchen4 の経緯）はワインラックの裏 90〜240°・キャビネットの裏 90〜270°・見えるボウル -30〜30° で、手先を最大 90° 回していた
    # 見えるボウル（task 2）は、y > -0.06 では左の縁が 50 か所中 13 か所で掴み損ねるが、右の縁（255〜285°）なら掴める（2026-11-19）
    # task 3〜5 は 0〜2 のキャビネットとワインラックを左右（y）で入れ替えた配置（s2-l1-kitchen4）。掴む縁の向きも左右反転する（θ → -θ）
    "vla3dsg_kitchen4": {
        k: {"target": "akita_black_bowl_1", "dest": "white_cabinet_1", "dest_site": "white_cabinet_1_top_side", "via": [],
            "grasp_angles": (255.0, 285.0) if k in (3, 5) else (75.0, 105.0), "grasp_yaw_deg": 0.0,
            **({"grasp_angles_by_y": ((-0.06, (75.0, 105.0)), (None, (255.0, 285.0)))} if k == 2 else {}),
            **({"grasp_angles_by_y": ((0.06, (75.0, 105.0)), (None, (255.0, 285.0)))} if k == 5 else {})}
        for k in range(6)
    },
    # 段階 1（5 節）: libero_spatial の 5 配置。偶数の task は公式と同じボウル 1、奇数の task はもう一方のボウル 2 を皿に置く
    # 掴む向きは公式デモに合わせ、手先をほとんど回さずに縁を掴む（公式デモの閉じた時点の手先の位置と向きから。
    # 公式は多くが左の縁（約 90°）を回さずに掴み、引き出しは約 140° を約 25° 回して、ラメキンの上は約 -30° を掴む。2026-11-13）
    "vla3dsg_spatial": {
        k: {
            "target": f"akita_black_bowl_{k % 2 + 1}",
            "dest": "plate_1",
            "via": [],
            "grasp_angles": {0: (70.0, 110.0), 2: (125.0, 155.0), 4: (75.0, 115.0), 6: (75.0, 105.0), 8: (-45.0, -10.0)}.get(k, (75.0, 105.0)),
            "grasp_yaw_deg": 25.0 if k == 2 else 0.0,
            # ラメキンの上のボウルは、置いた直後に必ず約 3.7cm 滑って落ち着く（公式の初期状態も滑った後の位置）。配置の判定の上限を広げる
            **({"max_settle_move": 0.05} if k in (8, 9) else {}),
        }
        for k in range(10)
    },
    # s1-l2-spatial-next: ボウル 2 つを公式の位置（中央 t・皿の隣 np・ラメキンの隣 nr・皿とラメキンの間 bp・箱の隣 nb）に置き、
    # 箱とラメキンを各ボウルの隣に置く。task = 組 × 4 + (箱がボウル 2 の隣なら 2) + (正解がボウル 2 なら 1)。組の順は
    # t-np・t-nr・t-bp（学習）、t-nb・nr-bp（評価）。掴む向きは vla3dsg_spatial の同じ位置に合わせる
    "vla3dsg_spatial_next": {
        k: {
            "target": f"akita_black_bowl_{k % 2 + 1}",
            "dest": "plate_1",
            "via": [],
            "grasp_angles": {"t": (70.0, 110.0), "nb": (75.0, 115.0)}.get(
                [("t", "np"), ("t", "nr"), ("t", "bp"), ("t", "nb"), ("nr", "bp")][k // 4][k % 2], (75.0, 105.0)
            ),
            "grasp_yaw_deg": 0.0,
        }
        for k in range(20)
    },
    # s1-l3-spatial: 箱とラメキンを前後に隣り合わせにし、ボウル 1 をラメキンの上、ボウル 2 を箱の上に置く。task = 配置 × 4 + j
    # （配置は y = -0.05 で箱が奥 bk・手前 bf、y = +0.06 で箱が奥 lbk・手前 lbf。j = 0 ラメキンの上・1 箱の隣（どちらもボウル 1）・
    # 2 箱の上・3 ラメキンの隣（ボウル 2、評価だけ））。左右に並べるとラメキンの上のボウルが滑り落ちるため使わない。
    # 掴む向きは公式デモと同じく左の縁を回さずに掴む（公式のラメキンの上の向き -45〜-10° では 1/5 しか成功しなかった）
    "vla3dsg_spatial_rel": {
        k: {
            "target": f"akita_black_bowl_{k % 4 // 2 + 1}",
            "dest": "plate_1",
            "via": [],
            "grasp_angles": (75.0, 105.0),
            "grasp_yaw_deg": 0.0,
            # ラメキンの上のボウルは、低い位置を掴むとラメキンも一緒に挟んで持ち上げるため、高めを掴む
            **({"grasp_dz": 0.025} if k % 4 < 2 else {}),
            "max_settle_move": 0.05,
        }
        for k in range(16)
    },
    # s1-l3-spatial-tray: ボウル 1 をコンロの上、ボウル 2 を皿の上に置き、木のトレーへ運ぶ（皿とコンロは左右に隣り合わせ）。
    # task = 配置 × 4 + j（配置は手前の列で皿が左 fl・右 fr、奥の列で皿が左 bl・右 br。j = 0 コンロの上・1 皿の隣（ボウル 1）・
    # 2 皿の上・3 コンロの隣（ボウル 2、評価だけ））。初期姿勢の手首カメラに 2 つのボウルが映る範囲に置く
    "vla3dsg_spatial_rel2": {
        k: {
            "target": f"akita_black_bowl_{k % 4 // 2 + 1}",
            "dest": "wooden_tray_1",
            "via": [],
            "grasp_angles": (75.0, 105.0),
            "grasp_yaw_deg": 0.0,
            "max_settle_move": 0.05,
        }
        for k in range(16)
    },
    # 実験1 の追加検証: 標準から、ボウルか皿の一方だけを動かしたシーン
    "vla3dsg_goal_layout": {
        **{k: {"target": "akita_black_bowl_1", "dest": "plate_1", "via": [], "grasp_yaw_deg": 90.0} for k in (0, 1, 3, 4, 6)},
        # ボウルが遠い（手前）: ロボット側の縁を回して掴むと、皿へ戻す途中で手先が止まり皿の縁に置いてしまう（0/5）。
        # 手先を回さずに -y 側の縁を掴む
        **{k: {"target": "akita_black_bowl_1", "dest": "plate_1", "via": [], "grasp_offset": (0.0, -0.04, 0.01)} for k in (2, 5)},
    },
}

# Scene Graph の生成（scene_graph/builder.py）
SG_NEAREST_K = 2  # 各物体について前後左右の関係を付ける近傍の数
SG_NEXT_TO_MAX_DIST = 0.03  # m。これより近い物体は前後左右ではなく "next to"
SG_ON_MIN_DZ = 0.005  # m。接触していて、相手よりこれ以上高いと "on"
# 掴む対象についての小さな SG（scene_graph/relevant.py）
SG_RELEVANT_MAX = 2  # 関係の最大数
SG_HIDDEN_MAX_VISIBLE = 0.2  # agentview から見える点の割合がこれ未満なら「隠れている」
SG_LANDMARK_OBJECTS = ("plate",)  # 固定物のほかに、位置の手がかりにする（大きくて動かない）物体の種類（行き先の物体は除く）
# 隠し場所の候補（表示名）。誤った SG は、おとりがなく対象がこのどれかの裏にあれば、別の隠し場所の裏とする（vla3dsg_kitchen4）
SG_HIDING_PLACES = ("wine rack", "white cabinet")

# プロンプト条件（run_eval.py --prompt-condition）
PROMPT_CONDITIONS = {
    "base": "公式の指示文のみ（例: put the bowl on the plate）",
    "base_short": "公式の指示文 + 掴む対象を見分ける最小の関係だけの SG（三つ組、1〜2 本。scene_graph/relevant.py）",
    "base_wrong": "公式の指示文 + 対象には当てはまらない関係の SG（三つ組）（おとりがあればおとりの関係、隠し場所の裏なら別の隠し場所の裏、どれでもなければ前後左右を逆にしたもの）",
}
# 指示文から対象の位置関係を外した条件（vla3dsg_spatial。人が場所を言わない場合）。外し方は NOREL_PATTERNS
PROMPT_CONDITIONS["norel"] = "公式の指示文から対象の位置関係を外したもの（例: pick up the black bowl and place it on the plate）"
PROMPT_CONDITIONS["norel_short"] = "norel + 掴む対象を見分ける最小の関係だけの SG（三つ組）"
PROMPT_CONDITIONS["norel_wrong"] = "norel + 対象には当てはまらない関係の SG（三つ組）（学習後に SG の中身を読んでいるかの対照）"
# 手がかりを「隣」に限った条件（s1-l2-spatial-next。向きの関係を使わない）
PROMPT_CONDITIONS["norel_next"] = "norel + 掴む対象に最も近い動かせる物体（同じ種類と行き先を除く）との next to だけの SG"
PROMPT_CONDITIONS["norel_next_wrong"] = "norel + もう一方の同じ種類の物体の隣の物体を、対象の名前で書いた SG（norel_next の対照）"
# 関係と物体の組み合わせ（s1-l3-spatial。レベル 3）
PROMPT_CONDITIONS["norel_rel"] = "norel + 元の指示文の関係（on / next to）で、対象が乗っている物体か隣の物体を書いた SG"
PROMPT_CONDITIONS["norel_rel_wrong"] = "norel + 同じ関係で相手の物体を入れ替えた SG（もう一方のボウルを表す。norel_rel の対照）"
# SG の形式の説明を指示文の前に加えた条件（④。2026-12-23 の ML ゼミの質問「三つ組の形式を in-context で説明していないのか」への対応）
# 説明の例には、どのシーンにもない物体を使う（シーンにある三つ組を例にすると、その答えへの手がかりになるため）
PROMPT_SG_FORMAT_NOTE = (
    "Scene information lists (object, relation, object) triples that describe spatial relations between objects. "
    "For example, (red mug, on, shelf) means the red mug is on the shelf."
)
for _c in ("norel_next", "norel_next_wrong", "norel_rel", "norel_rel_wrong"):
    _fmt = _c.replace("_wrong", "") + "_fmt" + ("_wrong" if _c.endswith("_wrong") else "")
    PROMPT_CONDITIONS[_fmt] = "SG の形式の説明（PROMPT_SG_FORMAT_NOTE）+ " + PROMPT_CONDITIONS[_c]
# 位置関係を外す書き換え（正規化した指示文に順に当て、最初に一致したものを使う。一致しなければエラー）
NOREL_PATTERNS = [
    (r"^pick up the black bowl .+ and place it on the plate$", "pick up the black bowl and place it on the plate"),
    (r"^pick up the black bowl .+ and place it in the tray$", "pick up the black bowl and place it in the tray"),  # vla3dsg_spatial_rel2
]
# 自作スイートのタスク名の表示名（確認用の資料・表）
SCENE_LABELS = {
    "standard": "標準",
    "shuffle": "場所シャッフル",
    "hidden": "標準＋隠れ",
    "hidden_decoy": "標準＋隠れ（おとりあり）",
    "visible_decoy": "標準＋見える方が正解（おとりは裏）",
    "bowl_near": "ボウルを近くへ",
    "bowl_shuffle": "ボウルを手前左へ（固定）",
    "bowl_far": "ボウルを遠くへ",
    "plate_left": "皿を左へ",
    "plate_far": "皿を遠くへ",
    "bowl_far_apart": "ボウルを遠く、皿から離して",
    "plate_next_to_bowl": "皿をボウルの隣へ",
    "wide": "見えるボウルを広い範囲に",
    "decoy_visible": "隠れたおとり（見える方が正解）",
    "hidden_rack": "ワインラックの裏に隠れ",
    "hidden_cabinet": "キャビネットの裏に隠れ",
    "swap_hidden_rack": "左右入れ替え・ワインラックの裏に隠れ",
    "swap_hidden_cabinet": "左右入れ替え・キャビネットの裏に隠れ",
    "swap_wide": "左右入れ替え・見えるボウルを広い範囲に",
    # vla3dsg_spatial: libero_spatial の配置そのままで、<配置>_b1 は公式と同じ正解、<配置>_b2 はもう一方のボウルが正解
    "center_b1": "中央のボウル（もう一方は皿の隣）",
    "center_b2": "皿の隣のボウル（もう一方は中央）",
    "drawer_b1": "引き出しの中のボウル（もう一方は棚の上）",
    "drawer_b2": "棚の上のボウル（もう一方は引き出しの中）",
    "near_box_b1": "クッキーの箱の隣のボウル（もう一方はコンロの上）",
    "near_box_b2": "コンロの上のボウル（もう一方は箱の隣）",
    "on_box_b1": "クッキーの箱の上のボウル（もう一方は棚の上）",
    "on_box_b2": "棚の上のボウル（もう一方は箱の上）",
    "on_ramekin_b1": "ラメキンの上のボウル（もう一方は箱の上）",
    "on_ramekin_b2": "クッキーの箱の上のボウル（もう一方はラメキンの上）",
    # vla3dsg_spatial_heldout: 段階 1 の学習に使っていない libero_spatial の残りの 5 配置（汎化の評価用。対の作り方は同じ）
    "between_b1": "皿とラメキンの間のボウル（もう一方はラメキンの隣）",
    "between_b2": "ラメキンの隣のボウル（もう一方は皿とラメキンの間）",
    "near_ramekin_b1": "ラメキンの隣のボウル（もう一方は箱の隣）",
    "near_ramekin_b2": "クッキーの箱の隣のボウル（もう一方はラメキンの隣）",
    "on_stove_b1": "コンロの上のボウル（もう一方は棚の上）",
    "on_stove_b2": "棚の上のボウル（もう一方はコンロの上）",
    "near_plate_b1": "皿の隣のボウル（もう一方はラメキンの隣）",
    "near_plate_b2": "ラメキンの隣のボウル（もう一方は皿の隣）",
    "on_cabinet_b1": "棚の上のボウル（もう一方はコンロの上）",
    "on_cabinet_b2": "コンロの上のボウル（もう一方は棚の上）",
}
PROMPT_SG_LABEL = "scene information"  # 指示文と追加テキストの区切り: "<指示文>. <ラベル>: <テキスト>"
# SG を加えると指示文が長くなるため、系列長の上限を広げる（既定は指示文 32 トークン分の見込み）
MOLMOACT2_MAX_SEQUENCE_LENGTH = 1024

# MolmoAct2（元の HF チェックポイント。LeRobot 形式は config.json が現在の LeRobot と非互換）
MOLMOACT2_CHECKPOINT = "allenai/MolmoAct2-LIBERO"
MOLMOACT2_NORM_TAG = "libero"
MOLMOACT2_DTYPE = "float32"  # ドキュメントの元チェックポイント用評価コマンドに合わせる


def molmoact2_eval_args(suite: str, task_ids: list[int], n_episodes: int, output_dir: Path) -> list[str]:
    """lerobot-eval の共通引数（環境タイプ libero_vla3dsg、シード固定）。"""
    return [
        "--env.discover_packages_path=vla3dsg.modules.envs",
        "--env.type=libero_vla3dsg",
        f"--env.task={suite}",
        f"--env.task_ids={task_ids}",
        f"--env.num_steps_wait={LIBERO_NUM_STEPS_WAIT}",
        "--env.camera_name_mapping="
        + "{" + ",".join(f'"{k}":"{v}"' for k, v in LIBERO_CAMERA_NAME_MAPPING.items()) + "}",
        "--policy.type=molmoact2",
        f"--policy.checkpoint_path={MOLMOACT2_CHECKPOINT}",
        f"--policy.norm_tag={MOLMOACT2_NORM_TAG}",
        "--policy.inference_action_mode=continuous",
        f"--policy.dtype={MOLMOACT2_DTYPE}",
        f"--policy.max_sequence_length={MOLMOACT2_MAX_SEQUENCE_LENGTH}",
        # 指示文の正規化は prompting/prompt_condition.py で元の指示文だけに行う（SG のテキストを壊さないため）
        "--policy.normalize_language=false",
        "--policy.enable_inference_cuda_graph=true",
        "--policy.device=cuda",
        "--policy.per_episode_seed=true",
        f"--policy.eval_seed={EVAL_SEED}",
        "--eval.batch_size=1",
        f"--eval.n_episodes={n_episodes}",
        f"--seed={SEED}",
        f"--output_dir={output_dir}",
    ]
