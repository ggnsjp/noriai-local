# Noriai の数理モデル / The optimization model

日本語のあとに英語版があります。English follows the Japanese. 数字はすべて仮の値で、町と話して決める前提です。
All values are provisional until agreed with the town.

---

## やさしい説明（町の方向け）

**ひとことで**：みんなの「行きたい」をパズルのピースのように組み合わせ、車の台数と運転の手間が
いちばん少なくなる配車を、コンピューターに探させる仕組みです。

1. **候補を全部書き出す**。運転手ごとに「この人とこの人なら一緒に乗せられる」という組を、乗せる順番も
   含めて全部試します。遠浅から役場へ通勤する渡辺さんの車なら「佐藤さんだけ」「伊藤さんだけ」
   「佐藤さんと伊藤さん」など。予約に間に合わない、渡辺さんが出勤に遅れる、車に乗る時間が長すぎる、
   という組はこの時点で捨てます。残ったのが候補で、基本のデモでは13通りでした。
2. **全員がちょうど1回ずつ入るように選ぶ**。候補をパズルのピースと考えます。ピースには乗せる人と
   手間の点数が書いてあります。全員がちょうど1回ずつ入るようにピースを選び、点数の合計がいちばん
   小さい選び方を探します。バスで行ける人には「バス」のピース、どうしても無理な人には「今回は見送り」
   のピース（大きな減点）も用意します。
3. **点数の付け方が町の方針**。運転手が余分に走った1分は1点、乗客が寄り道で余分に乗った1分は0.3点、
   予約よりずっと早く着く場合は許容の20分を超えた1分が0.1点。バスは「ドアツードアでない不便さ」10点に
   歩く1分1点、乗る1分0.3点を足します。見送りは1000点（通院）か600点（用事）。バスの不便さを小さく
   すると、バスが合う人にはバスを勧めてボランティアの負担を減らす計画になります。
4. **絶対に守ることと、なるべく守りたいこと**。予約に遅れない、運転手の出勤時刻、座席の数、車に乗る
   時間の上限、冬にバス停まで歩く距離は絶対に守ります。早く着きすぎない、寄り道しない、運転の手間を
   減らす、はなるべく守り、守れないときは点数が増えるだけです。「全員を必ず乗せる」は絶対の条件に
   しません。無理な日に計画が作れなくなるので、見送りに大きな減点を付け、見送りが出たら調整役に知らせます。
5. **人の手配との違い**。人は来た順に「この車に乗れるか」を考えるので、後から来た依頼に合わせて前の人の
   割り当てを組み直すのは大変です。コンピューターは全員の依頼を同時に見て、すべての組み合わせから
   いちばんよいものを選びます。基本のデモでは先着順が車3台・追加の運転49分、最適化が車2台・7分でした。
6. **コンピューターが要る理由**。人数が増えると、組み合わせの数は人の手では比べきれないほど増えます。
   ソルバー（計算ソフト）はその中からいちばんよい組み合わせを一瞬で見つけ、これより良いものはない
   ことまで確かめます。平日1日・22件のシナリオでも、候補869本から1.2秒です。

## Plain-language version (for non-specialists)

**In one line**: Noriai fits everyone's trips together like puzzle pieces and lets a computer find
the plan with the fewest cars and the least extra driving.

1. **Write down every candidate.** For each driver, try every group of people who could share the
   car, in every pickup order. Drop any group that misses an appointment, makes the driver late for
   work, or keeps someone in the car too long. In the basic demo, 13 candidates survive.
2. **Pick pieces so that everyone appears exactly once.** Each candidate is a puzzle piece listing
   its riders and a score for the effort. Choose pieces so that every person is in exactly one, with
   the lowest total score. There is also a "bus" piece for people the bus can take, and a "not this
   time" piece with a big penalty.
3. **The scores are the town's policy.** One point per minute of extra driving, 0.3 per extra minute
   a rider sits in the car, 0.1 per minute of arriving early beyond a free 20 minutes. The bus costs
   10 for not being door to door, plus 1 per walking minute and 0.3 per minute on board. Leaving
   someone out costs 1000 (clinic) or 600 (errand). Make the bus cheaper and the plan sends people to
   the bus whenever it fits.
4. **Must and should.** Never late for an appointment, the driver's work start, seat counts, a cap on
   time in the car and on walking to a bus stop in winter are musts. Not arriving too early, no long
   detours and little extra driving are shoulds; breaking them only costs points. "Everyone gets a
   ride" is not a must, because on a bad day there would be no plan at all; instead it carries a big
   penalty and the coordinator hears about anyone left out.
5. **Why not first come, first served?** A person arranges rides in the order messages arrive and
   rarely reshuffles earlier riders. The computer looks at all requests at once. Basic demo: 3 cars and
   49 extra minutes by hand, 2 cars and 7 minutes optimized.
6. **Why a computer?** The number of combinations explodes as the town grows. The solver finds the
   best one in a moment and proves there is no better one: 22 requests and 869 candidates in 1.2 s.

---

## 日本語（詳しい説明）

### 2段構え

1. **候補経路の列挙**：運転枠ごとに、乗せる依頼の組（最大3件、座席数以内）と乗り降りの順番を試し、
   ハード制約をすべて満たすものだけを候補にする。組は「その部分集合がすべて実行可能なとき」だけ大きくする。
2. **組み合わせの選択（集合分割問題）**：候補・バス・見送りの中から、どの依頼もちょうど1回ずつ満たされる
   組み合わせを、点数の合計が最小になるように選ぶ。

### 記号

| 記号 | 意味 |
|---|---|
| $R$ | 依頼の集合。1件は片道1回。人数 $q_r$、車いす $w_r \in \{0,1\}$、優先度 $\pi_r$（通院1.0、用事0.6） |
| 行き | 乗車地 $o_r$（自宅）、降車地 $d_r$、到着時間帯 $[e_r, l_r]$、予約時刻 $t^{\mathrm{appt}}_r$（あれば） |
| 帰り | 乗車地 $o_r$（施設）、降車地 $d_r$（自宅）、迎えの時間帯 $[s_r, s_r + 60]$、対応する行き $\mathrm{out}(r)$ |
| $H \subseteq R$ | 帰りの依頼のうち、行きと対になっているもの |
| $K$ | 運転枠の集合。通勤者は1枠（自宅→職場）、ボランティアは午前・午後など複数枠（自宅→自宅） |
| 運転枠 $k$ | 出発可能 $\alpha_k$、到着期限 $\beta_k$、座席 $Q_k$、迂回上限 $\Delta_k$、福祉車両か |
| $P_k$ | 運転枠 $k$ の候補経路。経路 $p$ が乗せる依頼を $R_p$ と書く |
| $B \subseteq R$ | 町の循環バスで行ける依頼（公式時刻表で判定） |
| $\tau(i,j)$ | 実際の道路網での所要時間（分）。OSMの道路速度による時間 × 冬の係数 1.3 |

### 変数

- $x_p \in \{0,1\}$：経路 $p$ を採用するなら 1
- $y_r \in \{0,1\}$：依頼 $r$ にバスを案内するなら 1（$r \in B$ のときのみ）
- $u_r \in \{0,1\}$：依頼 $r$ を今回は見送るなら 1

### 目的関数

$$
\min \sum_{k \in K} \sum_{p \in P_k} c_p x_p + \sum_{r \in B} g_r y_r + \sum_{r \in R} 1000\,\pi_r u_r
$$

経路の点数 $c_p$：

$$
c_p = D_p + 0.3\,E_p + 0.1 \sum_{r \in R_p,\ \text{予約あり}} \bigl(l_r - t^{\text{降}}_r - 20\bigr)^+
+ 0.2 \sum_{r \in R_p \cap H} \bigl(t^{\text{乗}}_r - s_r - 15\bigr)^+
$$

- $D_p$：運転手の追加運転（分）= 経路の運転時間 − $\tau$(出発地, 到着地)。ボランティアは出発地と到着地が
  自宅なので、運転時間がそのまま追加になる
- $E_p = \sum_{r \in R_p} \bigl(t^{\text{降}}_r - t^{\text{乗}}_r - 2 - \tau(o_r, d_r)\bigr)$：乗客の余分な乗車時間（分）
- 早着は「到着期限 $l_r$（予約の10分前）よりどれだけ早いか」で数え、20分までは0点

バスの点数 $g_r$：

$$
g_r = 10 + 1.0\,(\text{家から停留所} + \text{停留所から行き先の徒歩分}) + 0.3\,(\text{バスの乗車分})
+ 0.1\,\bigl(l_r - \text{到着} - 20\bigr)^+
$$

### 制約

$$
\sum_{p \,:\, r \in R_p} x_p + y_r + u_r = 1 \quad \forall r \in R
\qquad\text{（どの依頼も、車・バス・見送りのどれか1つ）}
$$

$$
\sum_{p \in P_k} x_p \le 1 \quad \forall k \in K
\qquad\text{（運転枠1つにつき経路は1本まで）}
$$

$$
u_{\mathrm{out}(r)} - u_r \le 0 \quad \forall r \in H
\qquad\text{（行きを見送るなら帰りも見送る）}
$$

### 候補経路の条件（ハード制約。列挙の段階で確認）

運転枠 $k$ の経路で、立ち寄り順を $v_0 = $ 出発地$, v_1, \dots, v_m, v_{m+1} = $ 到着地、各地点の時刻を $t_i$ とすると：

- 移動：$t_{i+1} \ge t_i + \tau(v_i, v_{i+1}) + 2$（乗り降りの介助2分。出発地を除く）
- 運転手：$t_0 \ge \alpha_k$、$t_{m+1} \le \beta_k$、$t_{m+1} - t_0 \le \tau(v_0, v_{m+1}) + \Delta_k$
- 行きの到着：$e_r \le t^{\text{降}}_r \le l_r$
- 帰りの迎え：$s_r \le t^{\text{乗}}_r \le s_r + 60$
- 乗車時間：$t^{\text{降}}_r - t^{\text{乗}}_r \le 1.6\,\tau(o_r, d_r) + 15$
- 順序と座席：乗車は降車より先、乗っている人数 $\le Q_k$、相乗りは最大3件
- 車いす：$w_r = 1$ の依頼は福祉車両の運転枠にしか入らない
- バス（$B$ の判定）：平日のみ。家と行き先から停留所まで道なり500m以内（直線×1.3、毎分50m）。行きは到着時間帯に、
  帰りは迎えの時間帯に出発が収まる便

順番を固定すると、時刻の条件はすべて $t_j - t_i \le c$ の形（差分制約）になります。満たす時刻が存在するのは
制約グラフに負の閉路がないときに限られるので、Floyd–Warshall 法で判定します（浮動小数の丸めに 1e−6 の許容）。
その前に「できるだけ早く走り、時間帯の開始だけ待つ」最早時刻の計算で枝刈りします。これは必要条件なので、
実行可能な順番を落とすことはありません（無作為な例で全通りと一致することをテストで確認）。時刻は
「出発はできるだけ遅く（家で待つ）、その後はできるだけ早く」と決めます。

### 係数の一覧

| 項目 | 値 | 単位 | 種類 | 意味・根拠 |
|---|---|---|---|---|
| 冬の所要時間係数 | 1.3（大雪シナリオは1.5） | 倍 | ハード | OSMの道路速度は乾いた路面の値。雪道はそれより遅い |
| 乗り降りの介助 | 2 | 分/回 | ハード | 高齢者の乗降に必要な時間 |
| 相乗りの最大件数 | 3 | 件/経路 | ハード | 座席の現実と、候補の数を抑えるため |
| 乗車時間の上限 | 直行×1.6＋15 | 分 | ハード | 乗客を寄り道で長く乗せない |
| 通院の到着時間帯 | 予約の60分前〜10分前 | 分 | ハード | 遅刻しない、早すぎない（デモのつまみで20〜120分に変更可） |
| 用事の到着時間帯 | 時刻の30分前〜5分前。時刻なしは9:00〜11:30（午後は13:00〜16:00） | 分 | ハード | 役場や買い物 |
| 帰りの迎えの時間帯 | 終わる時刻から60分以内 | 分 | ハード | 診察後に長く待たせない |
| 運転手の迂回上限 | 通勤者20〜25、ボランティアは枠の長さ | 分 | ハード | 通勤者には少しの寄り道だけ頼む |
| バス停までの徒歩上限 | 500 | m | ハード | 冬の高齢者。道なりは直線×1.3、毎分50m |
| 追加運転の重み | 1.0 | 点/分 | ソフト | 点数の基準。ボランティアの負担 |
| 余分な乗車の重み | 0.3 | 点/分 | ソフト | 乗客の余分な1分は運転手の1分より軽く見る |
| 早着の許容と重み | 20分まで0点、超えた分0.1 | 点/分 | ソフト | 予約があるときだけ。デモのつまみで0〜90分 |
| 帰りの待ちの許容と重み | 15分まで0点、超えた分0.2 | 点/分 | ソフト | 診察後の待ちは早着より重く見る |
| バスの基本負担 | 10 | 点 | ソフト | ドアツードアでない不便さ。デモのつまみで0〜60 |
| バスの徒歩の重み | 1.0 | 点/分 | ソフト | 冬に歩くのは運転と同じ重さ |
| バスの乗車の重み | 0.3 | 点/分 | ソフト | 車の余分な乗車と同じ |
| 見送りの罰則 | 1000 × 優先度（通院1.0、用事0.6） | 点 | ソフト | 他に手がないときだけ選ばれる大きさ。通院を優先 |

重みの比で方針が決まります。たとえばバスの基本負担10は、「ボランティアが10分余分に運転するくらいなら、
ドアツードアでなくてもバスを使ってもらう」という線引きです。

### 計算例：基本デモ（木曜の朝、5件）

主問題は列19本（候補経路13＋バス1＋見送り5）、制約8行（依頼5＋運転枠3）。HiGHS で0.02秒。

| 手段 | 乗る人 | 点数の内訳 | 点数 |
|---|---|---|---|
| 渡辺さんの車（遠浅→役場へ通勤） | 佐藤さん、伊藤さん | 追加運転 3.25 ＋ 0.3 × 余分な乗車 4.61分 = 1.38 | 4.63 |
| 中村さんの車（早来→追分陽光苑へ通勤） | 田中さん、鈴木さん | 追加運転 3.66 ＋ 0.3 × 5.32分 = 1.60 ＋ 0.1 × 早着超過 8分 = 0.80 | 6.05 |
| 循環バス12便 | 高橋さん | 基本 10 ＋ 徒歩 6.13 ＋ 0.3 × 乗車33分 = 9.90 | 26.03 |
| 合計 | | | 36.71 |

田中さんは10:30の予約に9:52着で、到着期限（10:20）より28分早く、許容20分を8分超えるので0.8点です。
先着順の手配では同じ2台に加えて、ボランティアの山本さんが高橋さんを送ります（追加運転42分、42.03点、合計52.71点）。
バスの26.03点はボランティアの送迎42.03点より16点小さいので、最適化はバスを選びます。

### 「なぜこの計画？」の数え方

依頼ごとに、選ばれた手段を禁止して主問題を解き直し、目的関数がどれだけ増えるかを示します
（列挙済みの候補を使い回すので、主問題を解くだけで済む）。

| 人 | 選ばれた手段 | 禁止したときの悪化 | 意味 |
|---|---|---|---|
| 佐藤さん | 渡辺さんの車 | +998.0 | 間に合う手段が他になく、見送りになる |
| 伊藤さん | 渡辺さんの車 | +997.8 | 同上 |
| 鈴木さん | 中村さんの車 | +15.3 | 次善の計画より15.3点よい |
| 田中さん | 中村さんの車 | +27.0 | 次善より27.0点よい |
| 高橋さん | 循環バス | +15.3 | 次善（山本さんが送る）より15.3点よい |

### この形にした理由

- 村の規模なら候補を列挙しきれるので、集合分割問題を最適性の証明つきで解けます。
- 「同性の運転手がよい」「車いす対応」「この人とこの人は一緒に乗せない」といった現場の決まりは、
  候補経路を作る段階で除外するだけで入ります。車いすはこの方法で実装しています。
- ソフト制約の罰則は列の費用 $c_p$ に入るので、許容幅つきの区分線形でも主問題は集合分割のままです。
- 「この組み合わせを選んだ理由」を、候補と費用、禁止したときの悪化で説明できます。
- 依頼が数百件に増えたら、同じ主問題のまま候補を必要な分だけ生成する列生成法に切り替えられます。

### 10のシナリオと規模

「車/追加運転（分）/バス/見送り」の順。どれも HiGHS で解いた値。

| シナリオ | 依頼 | 運転枠 | 候補経路 | 求解（秒） | 最適化 | 先着順 |
|---|---|---|---|---|---|---|
| 1. 基本：木曜の朝 | 5 | 3 | 13 | 0.02 | 2/7/1/0 | 3/49/0/0 |
| 2. 運転手の急なキャンセル | 5 | 2 | 10 | 0.01 | 2/62/0/0 | 2/62/0/0 |
| 3. 帰り便つき | 10 | 4 | 72 | 0.05 | 4/78/2/0 | 4/131/1/0 |
| 4. 平日1日・町全体 | 22 | 9 | 869 | 1.21 | 6/148/4/1 | 7/243/1/2 |
| 5. 通院ラッシュで運転手不足 | 10 | 2 | 128 | 0.26 | 2/61/2/2 | 2/61/2/2 |
| 6. 土曜日（バスなし） | 6 | 3 | 20 | 0.01 | 3/140/0/0 | 3/157/0/0 |
| 7. 大雪の日 | 7 | 3 | 57 | 0.06 | 2/37/1/2 | 2/76/0/2 |
| 8. 車いすの人と2人連れ | 6 | 3 | 44 | 0.03 | 3/44/0/0 | 3/60/0/0 |
| 9. 町外の病院 | 7 | 4 | 29 | 0.01 | 3/159/0/2 | 4/230/0/2 |
| 10. 地区をまたぐ移動 | 6 | 4 | 41 | 0.04 | 3/84/1/0 | 3/106/1/0 |

見送りが出るシナリオは、5（用事2件。通院は全員乗れる）、7（大雪で朝一番の通院2件に間に合う車がない）、
9（通勤時間に合わない10時の予約2件）。どれも調整役に知らせ、ハイヤーや町の通院移送サービスなど人の判断に回す想定です。

### ソルバー

標準は HiGHS（オープンソース、MIT）。環境変数 `NORIAI_SOLVER=gurobi` で Gurobi に切り替わります。
どちらにも同じ0-1整数計画（目的係数と疎な制約行列）を渡します（`noriai/solver.py`）。

### 乗合いポイントの配置（計画中・水曜に実装）

毎日の手配とは別に、町の計画として「通勤の車の流れに乗せられる乗り場をどこに置くか」を決めます。
迂回を許すフロー捕捉型の配置問題です。

- $F$：運転手の移動の流れ（通勤など）。流れ $f$ の量 $v_f$
- $I$：需要地点（1kmメッシュ）。重み $w_i$ は送迎が必要な高齢者の数（75歳以上人口などから推定）
- $J$：乗り場の候補（公民館、郵便局、駅など屋内で待てる場所）
- 流れ $f$ が候補 $j$ に立ち寄れる条件：$\tau(o_f, j) + \tau(j, d_f) - \tau(o_f, d_f) \le \delta$（集合 $A_f$）
- 需要 $i$ が候補 $j$ を使える条件：$\tau(i, j) \le D$（集合 $N_i$）

$$
\max \sum_{i \in I} w_i c_i \quad \text{s.t.}\quad
\sum_{j} z_j = p, \quad
c_i \le \sum_{j \in N_i} z_j \ \ \forall i, \quad
\sum_{f \,:\, j \in A_f} v_f \ \ge \kappa z_j \ \ \forall j
$$

### 将来の人口で確かめる（計画中）

国土数値情報の将来推計人口メッシュ（令和6年推計、2025〜2070年、5歳階級）を使い、2020・2035・2045年の
それぞれで依頼の出方 $w_i^t$ と運転手の流れ $v_f^t$ を作ります。毎日の手配の必要な延べ運転時間を年ごとに
比べ、乗り場は「どの年でもカバー率がなるべく高い配置」をロバスト最適化で選びます
（$\max \lambda$ s.t. 各年 $t$ のカバー率 $\ge \lambda$）。

### いまの簡略化

- 所要時間は道路の種類ごとの速度に冬の係数を掛けた値で、天候や渋滞の変動は入れていない
- 循環バスは公式時刻表（2026年4月版、平日のみ）で判定するが、祝日はまだ見ていない。停留所24か所のうち
  6か所は位置を道路上に補間した推定値。デマンドバス（地区内のみ、要予約）、ハイヤー、福祉輸送は未対応
- 運転枠1つにつき1回の出発。ボランティアの複数回は午前・午後の枠に分けて表す
- 当日の急なキャンセルは、その時点で解き直して対応する（確率的には扱っていない）

---

## English (detailed)

### Two steps

1. **Enumerate candidate routes.** For each driver shift, try every group of requests (up to 3,
   within the seats) in every pickup/drop-off order and keep only those that satisfy every hard
   constraint. A group grows only when all its subgroups are feasible.
2. **Choose a combination (set partitioning).** Among routes, bus trips and "unserved", pick so that
   every request is handled exactly once, at minimum total score.

### Notation

| Symbol | Meaning |
|---|---|
| $R$ | Requests, each one one-way trip, with party size $q_r$, wheelchair $w_r \in \{0,1\}$, priority $\pi_r$ (clinic 1.0, errand 0.6) |
| Trip out | pickup $o_r$ (home), drop-off $d_r$, arrival window $[e_r, l_r]$, appointment $t^{\mathrm{appt}}_r$ if any |
| Trip home | pickup $o_r$ (the facility), drop-off $d_r$ (home), pickup window $[s_r, s_r + 60]$, paired trip out $\mathrm{out}(r)$ |
| $H \subseteq R$ | Trips home paired with a trip out |
| $K$ | Driver shifts: a commuter has one (home to work); a volunteer may have several (home to home) |
| Shift $k$ | earliest departure $\alpha_k$, latest arrival $\beta_k$, seats $Q_k$, detour allowance $\Delta_k$, wheelchair van or not |
| $P_k$ | Candidate routes of shift $k$; route $p$ serves $R_p$ |
| $B \subseteq R$ | Requests the town circular bus can serve (official timetable) |
| $\tau(i,j)$ | Travel minutes on the real road network: OSM road speeds × winter factor 1.3 |

### Variables

- $x_p \in \{0,1\}$: route $p$ is used
- $y_r \in \{0,1\}$: request $r$ is told to take the bus (only for $r \in B$)
- $u_r \in \{0,1\}$: request $r$ is left unserved for now

### Objective

$$
\min \sum_{k \in K} \sum_{p \in P_k} c_p x_p + \sum_{r \in B} g_r y_r + \sum_{r \in R} 1000\,\pi_r u_r
$$

$$
c_p = D_p + 0.3\,E_p + 0.1 \sum_{r \in R_p,\ \text{appointment}} \bigl(l_r - t^{\text{drop}}_r - 20\bigr)^+
+ 0.2 \sum_{r \in R_p \cap H} \bigl(t^{\text{pick}}_r - s_r - 15\bigr)^+
$$

- $D_p$: the driver's extra driving = route driving time − $\tau$(start, end); for a volunteer (home to
  home) all driving is extra
- $E_p = \sum_{r \in R_p} \bigl(t^{\text{drop}}_r - t^{\text{pick}}_r - 2 - \tau(o_r, d_r)\bigr)$: riders' extra minutes in the car
- Early arrival counts minutes before $l_r$ (10 minutes before the appointment); the first 20 are free

$$
g_r = 10 + 1.0\,(\text{walking minutes to and from the stops}) + 0.3\,(\text{minutes on the bus})
+ 0.1\,\bigl(l_r - \text{arrival} - 20\bigr)^+
$$

### Constraints

$$
\sum_{p \,:\, r \in R_p} x_p + y_r + u_r = 1 \quad \forall r \in R
\qquad\text{(each request: one car, the bus, or unserved)}
$$

$$
\sum_{p \in P_k} x_p \le 1 \quad \forall k \in K
\qquad\text{(each shift drives at most one route)}
$$

$$
u_{\mathrm{out}(r)} - u_r \le 0 \quad \forall r \in H
\qquad\text{(no trip out, no trip home)}
$$

### What makes a route feasible (hard constraints, checked during enumeration)

- Travel: $t_{i+1} \ge t_i + \tau(v_i, v_{i+1}) + 2$ (2 minutes to help someone in or out)
- Driver: $t_0 \ge \alpha_k$, $t_{m+1} \le \beta_k$, $t_{m+1} - t_0 \le \tau(v_0, v_{m+1}) + \Delta_k$
- Trip out: $e_r \le t^{\text{drop}}_r \le l_r$; trip home: $s_r \le t^{\text{pick}}_r \le s_r + 60$
- Time in the car: $t^{\text{drop}}_r - t^{\text{pick}}_r \le 1.6\,\tau(o_r, d_r) + 15$
- Order and seats: pickup before drop-off, load $\le Q_k$, at most 3 requests per route
- Wheelchair: a request with $w_r = 1$ only enters routes of a wheelchair van
- Bus ($B$): weekdays only; stops within 500 m walking (straight line × 1.3, 50 m per minute) of home
  and destination; trips out arrive in the window, trips home leave within the pickup window

With the order fixed, every timing condition is a difference constraint $t_j - t_i \le c$; times exist
exactly when the constraint graph has no negative cycle (Floyd–Warshall, with a 1e−6 tolerance for
rounding). An earliest-time pass (drive as early as possible, wait only for window openings) prunes
orders first; it is a necessary condition, so no feasible order is lost (a test checks it against
brute force). The schedule leaves as late as possible, then runs as early as possible.

### Every coefficient

| Item | Value | Unit | Type | Meaning and reason |
|---|---|---|---|---|
| Winter travel factor | 1.3 (1.5 in the heavy-snow scenario) | × | Hard | OSM speeds are dry-road speeds |
| Help getting in or out | 2 | min per stop | Hard | Time older riders need |
| Max requests per route | 3 | requests | Hard | Real seats; keeps enumeration small |
| Max time in the car | direct × 1.6 + 15 | min | Hard | No long detours for riders |
| Arrival window, clinic | 60 to 10 min before the appointment | min | Hard | Never late, not too early (slider 20–120) |
| Arrival window, errand | 30 to 5 min before; no time: 9:00–11:30 (afternoon 13:00–16:00) | min | Hard | Town office, shopping |
| Pickup window, trip home | within 60 min of finishing | min | Hard | No long wait after the clinic |
| Driver's detour allowance | commuters 20–25; volunteers the shift length | min | Hard | Commuters only add a little |
| Max walk to a bus stop | 500 | m | Hard | Older people on snow |
| Weight of extra driving | 1.0 | per min | Soft | The unit: volunteers' time |
| Weight of extra ride time | 0.3 | per min | Soft | A rider's extra minute weighs less than a driver's |
| Early arrival | free up to 20 min, then 0.1 | per min | Soft | Only with an appointment (slider 0–90) |
| Waiting for the ride home | free up to 15 min, then 0.2 | per min | Soft | Waiting after the clinic weighs more |
| Bus base burden | 10 | points | Soft | Not door to door (slider 0–60) |
| Bus walking weight | 1.0 | per min | Soft | Walking in winter weighs like driving |
| Bus ride weight | 0.3 | per min | Soft | Same as extra time in a car |
| Leaving someone out | 1000 × priority (clinic 1.0, errand 0.6) | points | Soft | A last resort; clinic visits come first |

The ratios carry the policy. A bus base of 10 says: rather than ask a volunteer for 10 extra minutes
of driving, ask the rider to take the bus even though it is not door to door.

### Worked example: basic demo (Thursday morning, 5 requests)

The master has 19 columns (13 routes, 1 bus trip, 5 unserved) and 8 rows (5 requests, 3 shifts);
HiGHS solves it in 0.02 s.

| Option | Riders | Breakdown | Points |
|---|---|---|---|
| Watanabe-san's car (Toasa to the town office) | Sato-san, Ito-san | extra driving 3.25 + 0.3 × 4.61 extra ride min = 1.38 | 4.63 |
| Nakamura-san's car (Hayakita to Oiwake Yokoen) | Tanaka-san, Suzuki-san | 3.66 + 0.3 × 5.32 = 1.60 + 0.1 × 8 min early beyond tolerance = 0.80 | 6.05 |
| Circular bus no. 12 | Takahashi-san | base 10 + walking 6.13 + 0.3 × 33 min on board = 9.90 | 26.03 |
| Total | | | 36.71 |

Tanaka-san reaches a 10:30 appointment at 9:52, 28 minutes before the 10:20 deadline and 8 minutes
beyond the free 20, hence 0.8 points. First come, first served uses the same two cars and sends
volunteer Yamamoto-san for Takahashi-san (42 extra minutes, 42.03 points; total 52.71). The bus at
26.03 beats the volunteer at 42.03 by 16 points, so the optimizer picks the bus.

### "Why this plan": what each choice is worth

For each request, forbid its chosen option and solve the master again (reusing the enumerated
candidates); the increase in the objective is what the choice is worth.

| Who | Chosen | Cost if forbidden | Meaning |
|---|---|---|---|
| Sato-san | Watanabe-san's car | +998.0 | No other way to make it; she would be left out |
| Ito-san | Watanabe-san's car | +997.8 | Same |
| Suzuki-san | Nakamura-san's car | +15.3 | 15.3 points better than the next best |
| Tanaka-san | Nakamura-san's car | +27.0 | 27.0 points better than the next best |
| Takahashi-san | Circular bus | +15.3 | Better than the next best (Yamamoto-san drives him) |

### Ten scenarios and their size

Cars / extra driving minutes / bus / unserved, solved with HiGHS.

| Scenario | Requests | Shifts | Candidates | Solve (s) | Optimized | First come |
|---|---|---|---|---|---|---|
| 1. Basic: Thursday morning | 5 | 3 | 13 | 0.02 | 2/7/1/0 | 3/49/0/0 |
| 2. A driver cancels | 5 | 2 | 10 | 0.01 | 2/62/0/0 | 2/62/0/0 |
| 3. With trips home | 10 | 4 | 72 | 0.05 | 4/78/2/0 | 4/131/1/0 |
| 4. A full weekday | 22 | 9 | 869 | 1.21 | 6/148/4/1 | 7/243/1/2 |
| 5. Morning rush, too few drivers | 10 | 2 | 128 | 0.26 | 2/61/2/2 | 2/61/2/2 |
| 6. Saturday, no buses | 6 | 3 | 20 | 0.01 | 3/140/0/0 | 3/157/0/0 |
| 7. Heavy snow | 7 | 3 | 57 | 0.06 | 2/37/1/2 | 2/76/0/2 |
| 8. Wheelchair user and a couple | 6 | 3 | 44 | 0.03 | 3/44/0/0 | 3/60/0/0 |
| 9. Hospitals outside town | 7 | 4 | 29 | 0.01 | 3/159/0/2 | 4/230/0/2 |
| 10. Trips across districts | 6 | 4 | 41 | 0.04 | 3/84/1/0 | 3/106/1/0 |

Requests are left out in scenario 5 (two errands; every clinic visit fits), 7 (no car can reach the
two earliest clinic visits in heavy snow) and 9 (two 10:00 appointments outside commuting hours). The
coordinator is told, so a person can arrange a taxi or the town's hospital transport.

### Solver

HiGHS (open source, MIT) by default; `NORIAI_SOLVER=gurobi` switches to Gurobi. Both receive the same
0-1 program (objective vector and sparse constraint matrices) via `noriai/solver.py`.

### Pickup-point placement (planned, Wednesday)

Where to put pickup points that commuters' cars can reach: a flow-capturing location problem with detours.

- $F$: driver flows (commutes), flow $f$ with volume $v_f$
- $I$: demand points (1 km meshes), weight $w_i$ = older residents who need rides
- $J$: candidate pickup points (community halls, post offices, stations)
- Flow $f$ can stop at $j$ if $\tau(o_f, j) + \tau(j, d_f) - \tau(o_f, d_f) \le \delta$ (set $A_f$)
- Demand $i$ can use $j$ if $\tau(i, j) \le D$ (set $N_i$)

$$
\max \sum_{i \in I} w_i c_i \quad \text{s.t.}\quad
\sum_{j} z_j = p, \quad
c_i \le \sum_{j \in N_i} z_j \ \ \forall i, \quad
\sum_{f \,:\, j \in A_f} v_f \ \ge \kappa z_j \ \ \forall j
$$

### Checking against future population (planned)

Using the national 1 km mesh population projections (MLIT, 2024 edition, 2025–2070 in 5-year age
bands), build demand $w_i^t$ and flows $v_f^t$ for 2020, 2035 and 2045, compare the driving each year
needs, and choose pickup points with a robust model ($\max \lambda$ s.t. coverage in year $t \ge \lambda$).

### Current simplifications

- Travel times are road-type speeds times a winter factor; no weather or traffic variation
- The circular bus uses the official timetable (April 2026, weekdays only) but ignores national
  holidays; 6 of 24 stop positions are interpolated; the demand bus, taxis and welfare transport are
  not modelled yet
- One departure per shift; a volunteer's several trips are separate shifts
- Last-minute cancellations are handled by solving again, not modelled as uncertainty
