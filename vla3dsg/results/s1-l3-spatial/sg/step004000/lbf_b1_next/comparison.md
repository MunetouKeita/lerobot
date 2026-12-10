## 全体

| 条件 | 内容 | 成功率 | プロンプトの長さ（トークン、中央値） |
|---|---|---|---|
| norel_rel | norel + 元の指示文の関係（on / next to）で、対象が乗っている物体か隣の物体を書いた SG | 85.0%（17/20） | 25 |

## タスクごと（成功回数）

| task | 指示文 | norel_rel |
|---|---|---|
| vla3dsg_spatial_rel 13 | pick up the black bowl next to the cookie box and place it on the plate | 17/20 |
