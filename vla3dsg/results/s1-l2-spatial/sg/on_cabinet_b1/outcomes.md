# エピソードの結果（終了時に新しくできた on / in の関係）

## norel_short

| task | プロンプト（先頭） | 成功 | 結果（回数） |
|---|---|---|---|
| 8 | pick up the black bowl and place it on the plate. scene information: (black bowl 1, on, to | 18/20 | 20 × black bowl 1 on plate |

## norel

| task | プロンプト（先頭） | 成功 | 結果（回数） |
|---|---|---|---|
| 8 | pick up the black bowl and place it on the plate | 5/20 | 10 × black bowl 2 on plate<br>5 × 変化なし<br>5 × black bowl 1 on plate |

## norel_wrong

| task | プロンプト（先頭） | 成功 | 結果（回数） |
|---|---|---|---|
| 8 | pick up the black bowl and place it on the plate. scene information: (black bowl 1, on, st | 0/20 | 17 × black bowl 2 on plate<br>3 × 変化なし |
