## 全体

| 条件 | 内容 | 成功率 | プロンプトの長さ（トークン、中央値） |
|---|---|---|---|
| norel_rel | norel + 元の指示文の関係（on / next to）で、対象が乗っている物体か隣の物体を書いた SG | 15.0%（3/20） | 26 |
| norel_rel_wrong | norel + 同じ関係で相手の物体を入れ替えた SG（もう一方のボウルを表す。norel_rel の対照） | 15.0%（3/20） | 25 |
| norel | 公式の指示文から対象の位置関係を外したもの（例: pick up the black bowl and place it on the plate） | 85.0%（17/20） | 11 |

## タスクごと（成功回数）

| task | 指示文 | norel_rel | norel_rel_wrong | norel |
|---|---|---|---|---|
| vla3dsg_spatial_rel 15 | pick up the black bowl next to the ramekin and place it on the plate | 3/20 | 3/20 | 17/20 |
