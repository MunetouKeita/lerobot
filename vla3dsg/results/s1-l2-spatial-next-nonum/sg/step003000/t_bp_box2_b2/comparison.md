## 全体

| 条件 | 内容 | 成功率 | プロンプトの長さ（トークン、中央値） |
|---|---|---|---|
| norel_next | norel + 掴む対象に最も近い動かせる物体（同じ種類と行き先を除く）との next to だけの SG | 100.0%（20/20） | 25 |

## タスクごと（成功回数）

| task | 指示文 | norel_next |
|---|---|---|
| vla3dsg_spatial_next 11 | pick up the black bowl next to the cookie box and place it on the plate | 20/20 |
