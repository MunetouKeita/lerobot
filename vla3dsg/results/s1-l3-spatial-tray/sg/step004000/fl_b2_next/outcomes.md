# エピソードの結果（終了時に新しくできた on / in の関係）

## norel_rel

| task | プロンプト（先頭） | 成功 | 結果（回数） |
|---|---|---|---|
| 3 | pick up the black bowl and place it in the tray. scene information: (black bowl, next to,  | 1/20 | 13 × black bowl 1 on wooden tray<br>5 × 変化なし<br>1 × wooden tray on black bowl 1<br>1 × black bowl 1 on wooden tray, black bowl 2 on stove |

## norel_rel_wrong

| task | プロンプト（先頭） | 成功 | 結果（回数） |
|---|---|---|---|
| 3 | pick up the black bowl and place it in the tray. scene information: (black bowl, next to,  | 3/20 | 11 × black bowl 1 on wooden tray<br>8 × 変化なし<br>1 × plate on stove |

## norel

| task | プロンプト（先頭） | 成功 | 結果（回数） |
|---|---|---|---|
| 3 | pick up the black bowl and place it in the tray | 0/20 | 16 × black bowl 1 on wooden tray<br>4 × 変化なし |
