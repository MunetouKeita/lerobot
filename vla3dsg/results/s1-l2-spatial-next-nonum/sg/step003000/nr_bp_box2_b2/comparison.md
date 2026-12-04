## 全体

| 条件 | 内容 | 成功率 | プロンプトの長さ（トークン、中央値） |
|---|---|---|---|
| norel_next | norel + 掴む対象に最も近い動かせる物体（同じ種類と行き先を除く）との next to だけの SG | 100.0%（20/20） | 25 |
| norel_next_wrong | norel + もう一方の同じ種類の物体の隣の物体を、対象の名前で書いた SG（norel_next の対照） | 75.0%（15/20） | 26 |
| norel | 公式の指示文から対象の位置関係を外したもの（例: pick up the black bowl and place it on the plate） | 95.0%（19/20） | 11 |

## タスクごと（成功回数）

| task | 指示文 | norel_next | norel_next_wrong | norel |
|---|---|---|---|---|
| vla3dsg_spatial_next 19 | pick up the black bowl next to the cookie box and place it on the plate | 20/20 | 15/20 | 19/20 |
