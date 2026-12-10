# エピソードの結果（終了時に新しくできた on / in の関係）

## norel_rel

| task | プロンプト（先頭） | 成功 | 結果（回数） |
|---|---|---|---|
| 11 | pick up the black bowl and place it on the plate. scene information: (black bowl, next to, | 0/20 | 20 × black bowl 1 on plate |

## norel_rel_wrong

| task | プロンプト（先頭） | 成功 | 結果（回数） |
|---|---|---|---|
| 11 | pick up the black bowl and place it on the plate. scene information: (black bowl, next to, | 3/20 | 15 × black bowl 1 on plate<br>3 × black bowl 2 on plate<br>2 × 変化なし |

## norel

| task | プロンプト（先頭） | 成功 | 結果（回数） |
|---|---|---|---|
| 11 | pick up the black bowl and place it on the plate | 8/20 | 12 × black bowl 1 on plate<br>8 × black bowl 2 on plate |
