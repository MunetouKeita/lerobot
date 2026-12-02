# エピソードの結果（終了時に新しくできた on / in の関係）

## norel_short

| task | プロンプト（先頭） | 成功 | 結果（回数） |
|---|---|---|---|
| 9 | pick up the black bowl and place it on the plate. scene information: (black bowl 2, on, st | 19/20 | 19 × black bowl 2 on plate<br>1 × black bowl 1 on plate |

## norel

| task | プロンプト（先頭） | 成功 | 結果（回数） |
|---|---|---|---|
| 9 | pick up the black bowl and place it on the plate | 15/20 | 15 × black bowl 2 on plate<br>5 × black bowl 1 on plate |

## norel_wrong

| task | プロンプト（先頭） | 成功 | 結果（回数） |
|---|---|---|---|
| 9 | pick up the black bowl and place it on the plate. scene information: (black bowl 2, on, to | 0/20 | 12 × black bowl 1 on plate<br>8 × 変化なし |
