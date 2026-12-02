## 全体

| 条件 | 内容 | 成功率 | プロンプトの長さ（トークン、中央値） |
|---|---|---|---|
| base | 公式の指示文のみ（例: put the bowl on the plate） | 100.0%（20/20） | 15 |
| norel | 公式の指示文から対象の位置関係を外したもの（例: pick up the black bowl and place it on the plate） | 30.0%（6/20） | 11 |

## タスクごと（成功回数）

| task | 指示文 | base | norel |
|---|---|---|---|
| vla3dsg_spatial_heldout 8 | pick up the black bowl on the wooden cabinet and place it on the plate | 20/20 | 6/20 |
