# エピソードの結果（終了時に新しくできた on / in の関係）

## norel_next

| task | プロンプト（先頭） | 成功 | 結果（回数） |
|---|---|---|---|
| 13 | pick up the black bowl and place it on the plate. scene information: (black bowl, next to, | 0/20 | 19 × black bowl 1 on plate<br>1 × ramekin on plate |

## norel_next_wrong

| task | プロンプト（先頭） | 成功 | 結果（回数） |
|---|---|---|---|
| 13 | pick up the black bowl and place it on the plate. scene information: (black bowl, next to, | 0/20 | 17 × black bowl 1 on plate<br>1 × 変化なし<br>1 × black bowl 2 on ramekin<br>1 × ramekin on plate |

## norel

| task | プロンプト（先頭） | 成功 | 結果（回数） |
|---|---|---|---|
| 13 | pick up the black bowl and place it on the plate | 0/20 | 17 × black bowl 1 on plate<br>2 × 変化なし<br>1 × ramekin on plate |
