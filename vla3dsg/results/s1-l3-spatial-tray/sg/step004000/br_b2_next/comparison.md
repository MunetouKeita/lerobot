## 全体

| 条件 | 内容 | 成功率 | プロンプトの長さ（トークン、中央値） |
|---|---|---|---|
| norel_rel | norel + 元の指示文の関係（on / next to）で、対象が乗っている物体か隣の物体を書いた SG | 65.0%（13/20） | 24 |
| norel_rel_wrong | norel + 同じ関係で相手の物体を入れ替えた SG（もう一方のボウルを表す。norel_rel の対照） | 75.0%（15/20） | 24 |
| norel | 公式の指示文から対象の位置関係を外したもの（例: pick up the black bowl and place it on the plate） | 75.0%（15/20） | 11 |

## タスクごと（成功回数）

| task | 指示文 | norel_rel | norel_rel_wrong | norel |
|---|---|---|---|---|
| vla3dsg_spatial_rel2 15 | pick up the black bowl next to the stove and place it in the tray | 13/20 | 15/20 | 15/20 |
