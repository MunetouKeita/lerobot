# ML ゼミ（2026-12-23）の比較動画

## center_b2 のエピソード 5（予備実験 s1-l1-spatial）

- タスク: `vla3dsg_spatial` の `center_b2`（タスク 1）。正解は皿の隣のボウル（ボウル 2）。エピソード 5（初期状態 5、シード 1000 ＋ エピソードごとのシード）
- 動画: `videos/center_b2_123.mp4`、最後のコマ（結果が分かる場面）: `videos/center_b2_123_last.png`。並べ方は `layouts/center_b2_123.json`（agentview だけ、枠の色は ① 灰 #6B7280・③ #85023E、結果は角丸のタグ。フォントは Noto Sans CJK JP（Noto Sans JP と同じ字形））

| | 学習 | チェックポイント | 評価の指示文 | エピソード 5 | 動画 |
|---|---|---|---|---|---|
| ① 自然言語の指示 | 人が書いた関係の指示文で学習 | `s1-l1-spatial-human/base/step003000`（`outputs/train/s1-l1-spatial-human_base/checkpoints/003000`） | pick up the black bowl next to the plate and place it on the plate | 成功（eval_info.json と同じ） | 保存されていた動画（`results/s1-l1-spatial-human/base/step003000/center_b2/base/`） |
| ② 位置関係なし | 位置関係を外した指示文で学習 | `s1-l1-spatial/nosg/step003000`（チェックポイントは削除済み） | pick up the black bowl and place it on the plate | 失敗（eval_info.json。20 本中 5 本成功） | なし（動画は保存されておらず、チェックポイントも無いため評価し直せない。比較動画には入れず、スライドに文字で書く） |
| ③ 位置関係なし＋SG | 位置関係を外した指示文＋SG で学習 | `s1-l1-spatial/sg/step003000`（`outputs/train/s1-l1-spatial_sg/checkpoints/003000`、6000ada） | pick up the black bowl and place it on the plate. scene information: (black bowl 2, left of, wooden cabinet); (black bowl 2, left of, stove) | 成功（eval_info.json と同じ） | 評価し直した（下記） |

- ③ の評価し直し: 動画が保存されていなかったため、同じチェックポイント・指示文の条件（`norel_short`）・シードで、エピソード 0〜5 を 6000ada で評価し直した（2026-12-23、`rerun/s1-l1-spatial_sg_center_b2_norel_short/`）。成否は o x x o o o で、もとの評価の最初の 6 本と一致した
- レイアウトの名前は依頼どおり `center_b2_123.json` のままにしたが、② は入っていない（① と ③ の 2 本）
