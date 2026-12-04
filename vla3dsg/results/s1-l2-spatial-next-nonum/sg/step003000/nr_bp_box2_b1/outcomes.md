# エピソードの結果（終了時に新しくできた on / in の関係）

## norel_next

| task | プロンプト（先頭） | 成功 | 結果（回数） |
|---|---|---|---|
| 18 | pick up the black bowl and place it on the plate. scene information: (black bowl, next to, | 5/20 | 15 × black bowl 2 on plate<br>4 × black bowl 1 on plate<br>1 × black bowl 1 on black bowl 2 |

## norel_next_wrong

| task | プロンプト（先頭） | 成功 | 結果（回数） |
|---|---|---|---|
| 18 | pick up the black bowl and place it on the plate. scene information: (black bowl, next to, | 0/20 | 19 × black bowl 2 on plate<br>1 × 変化なし |

## norel

| task | プロンプト（先頭） | 成功 | 結果（回数） |
|---|---|---|---|
| 18 | pick up the black bowl and place it on the plate | 1/20 | 16 × black bowl 2 on plate<br>3 × 変化なし<br>1 × black bowl 1 on plate |
