# 連続する星景写真から流星を検出するための前処理と検出アルゴリズムの比較

**技術報告｜Detect Meteors 2.0.1 開発実験｜2026年11月20日**

[[English|Meteor Detection Algorithm Comparison]]

## 要旨

連続撮影した星景 RAW 画像から流星候補を抽出するため、隣接差分を入力とする確率的ハフ変換、連結成分解析、ガウシアン差分と白トップハットを用いた線分検出、探索窓を限定したラドン変換を比較した。領域方式には RANSAC による直線再推定、符号付き差分による出現判定、連続支持区間の下限を順に導入した。開発に使った同梱11ペアと2021GEMINIの35ペアでは、最終設定が確認済みの5本すべてを維持した。同梱とは同夜・同構図で画像の重複がない後半75ペアでは、領域方式が Hough の66候補を4候補に減らした。目視注釈した淡く短い流星1本については、Hough が画像を候補に含め、両方式とも軌跡との一致は得られなかった。候補画像数、幾何学的な一致、処理時間を別々に測ることで、目視負担の軽減と淡い流星の維持の間にある差を示す。

**キーワード**　フレーム間差分、数理形態学、LSD、ラドン変換、連結成分、RANSAC、軌跡被覆率

## 1. 研究目的と観測モデル

星景写真で検出したい対象は、露光中に一時的に現れる細長い発光像である。自動処理は、目視確認すべき画像と、その判断に寄与した軌跡を出力する。中心線が直線に近いことは有用な特徴であり、人工衛星、航空機、風で変化した樹木の輪郭でも成り立ち得る。ここでは、前処理が候補の形と強度をどう変え、検出器がそれをどう選別するかを調べる。

2×2ビニング後の画素を $I_t(x,y)$ とし、露光時間内に積分された背景 $B_t$、流星 $M_t$、その他の変動物 $U_t$、雑音 $\epsilon_t$ を用いて

```math
I_t(x,y)=B_t(x,y)+M_t(x,y)+U_t(x,y)+\epsilon_t(x,y)
```

と近似する。局所的に PSF を $h$ とみなし、露光中の軌跡を $\mathbf p(s)$、発光強度を $a(s)$ とすれば、$`M_t(\mathbf x)=\int a(s)h(\mathbf x-\mathbf p(s))\,ds`$ と表せる。明るさの変動や PSF の広がりがあるため、観測像の長さ、信号幅、閾値以上で連続する区間はそれぞれ異なる。

実験では RAW モザイクの2×2平均を切り捨てた単一チャネルの `uint16` を扱い、DN はそこでのデジタル値を指す。座標は $x$ が右、$`y`$ が下に向かうビニング後の画素座標である。位置合わせと画素値の正規化を行わず、全画面を解析対象領域（ROI）とした。恒星像が微小変位 $\boldsymbol\delta$ だけ移動すると、背景の差に一次近似で $-\boldsymbol\delta\cdot\nabla B$ が残る。細い軌跡と、恒星・雲・前景の残差を同じ画像から分ける必要がある。[[標準検出器とRAW処理|Technical Processing Overview (日本語)]]。

## 2. 前処理

### 2.1 隣接差分、時間方向の背景推定

```math
S_t=I_t-I_{t-1},\qquad D_t=|S_t|,\qquad
F_t(x,y)=\mathbf 1[D_t(x,y)>\tau]\,\mathbf 1[(x,y)\in\mathrm{ROI}].
```

絶対差分 $D_t$ はフレーム間の変動を強調する。対象が時刻 $t$ に1露光だけ写れば、同じ場所が $`S_t`$ では正、$`S_{t+1}`$ では負になる。絶対値を用いると両方が前景になる。背景と対象の信号を固定し、ゼロ平均で等分散 $\sigma_\epsilon^2$ の独立雑音を仮定した場合、差の分散は $2\sigma_\epsilon^2$ である。共分散がある場合には $`\mathrm{Var}(S_t)=\mathrm{Var}(\epsilon_t)+\mathrm{Var}(\epsilon_{t-1})-2\mathrm{Cov}(\epsilon_t,\epsilon_{t-1})`$ となる。

代替案は、直前の $m$ 枚の各画素の中央値 $`\widehat B_t(x,y)=\mathrm{median}_{1\le j\le m}I_{t-j}(x,y)`$ を背景とする方法である。対象の混入が窓の半数未満なら、その画素で一過性の高値の影響を抑えやすい。星の移動や雲の明るさの変化があるため、窓長と位置合わせが推定誤差に影響する。空間メディアンは同一フレームの近傍に対する非線形フィルタで、点状外れ値とともに細い流星を削る場合がある。時間中央値による背景差分と空間メディアンの性能は今回の比較では未測定である。注釈作業で使った $I_t-\max(I_{t-1},I_{t+1})$ は前後関係の目視確認用であり、検出器は処理時点の2枚を入力とした。[OpenCV の画像フィルタ仕様][ocv-filter]。

### 2.2 ガウシアン差分

標準偏差 $\sigma$ の正規化二次元ガウス核を $G_\sigma(x,y)=(2\pi\sigma^2)^{-1}\exp[-(x^2+y^2)/(2\sigma^2)]$ とする。試作では

```math
R_{\mathrm{DoG}}=(G_{\sigma_1}-G_{\sigma_2})*D_t,\qquad
\sigma_1=1\ \mathrm{px},\quad \sigma_2=3\ \mathrm{px}
```

を用いた。直流成分は相殺され、高周波の応答は両ガウス核で減衰する。中間の周波数帯に応答し、軌跡の横幅がこの帯域と合えば、ゆっくり変化する背景との差を見やすくする。 $\sigma_2=k\sigma_1$ で $k$ が1に近いとき、熱方程式の関係 $\partial_\sigma G_\sigma=\sigma\nabla^2G_\sigma$ より、$`G_\sigma-G_{k\sigma}\simeq -(k-1)\sigma^2\nabla^2G_\sigma`$ となる。今回の $k=3$ は帯域フィルタとして選んだ実験値である。[Lowe (2004)][lowe]。

### 2.3 形態学的オープニングと白トップハット

構造要素 $K$ を用いて、グレースケールの侵食を $(D\ominus K)(\mathbf x)=\min_{\mathbf k\in K}D(\mathbf x+\mathbf k)$、膨張を $(D\oplus K)(\mathbf x)=\max_{\mathbf k\in K}D(\mathbf x-\mathbf k)$ と定める。白トップハットは

```math
D\circ K=(D\ominus K)\oplus K,\qquad R_{\mathrm{TH}}=D-(D\circ K).
```

オープニングで残る背景を引くことで、構造要素が収まりにくい明るい構造が正の応答を持つ。白トップハットには9×9 pxの楕円を使った。Hough 前処理では二値マスクに3×3の正方形オープニングを直接適用する。この場合は孤立点とともに、幅が構造要素に満たない軌跡も弱くなる。LSD の入力は両フィルタとも $`Q(R)=\lfloor255\,\mathrm{clip}(R,0,70)/70\rfloor`$ の8ビット。上限70 DNは同梱系列の最初のペアで決め、全ペアで共通にした。[OpenCV の形態学演算][ocv-filter]。

![図1。同梱の短い流星に対する実際のRAW、符号付き差分、絶対差分、Houghの入力、DoG、白トップハット](https://raw.githubusercontent.com/wiki/shin3tky/detect_meteors/images/meteor-algorithm-comparison/bundled-preprocessing.png)

**図1　`_C140343.ORF` → `_C140344.ORF` の前処理。** 全パネルは同じ実画素の切り出しである。B の橙は正、青は負。C・E・F は0〜70 DNの同じ表示範囲で、E は負の応答を0でクリップしている。D は閾値9 DNと3×3オープニングを施した Hough の入力マスク。

## 3. 検出器と候補判定

### 3.1 Hough と輪郭解析

直線は法線角 $\theta$ と原点からの符号付き距離 $\rho$ で $\rho=x\cos\theta+y\sin\theta$ と表せる。二値画像の前景点 $(x_i,y_i)$ が各 $\theta_j$ で $\rho(x_i,y_i,\theta_j)$ のビンに投票する。共線な点は同じビンの投票を増やす。実装は `cv2.HoughLinesP` を使い、投票閾値10、最短線分15 px、許容間隙5 pxとした。候補判定は、返された線分長の総和 $S_{\rm H}\ge30$ に加え、同じ二値マスクに面積 $A>3$ かつ最小外接矩形の縦横比 $r>3$ の非退化輪郭があることを要求する。重複線分もスコアに入る。線分と輪郭は画像単位で条件を満たせばよいため、候補フラグからどの軌跡が検出されたかは判定できない。[Duda・Hart (1972)][duda]、[OpenCV の線分検出仕様][ocv-hough]。

### 3.2 LSD と横断輝度プロファイル

LSD（Line Segment Detector）は $\nabla Q$ に直交する等高線方向がそろう画素をつないだ支持領域から、有限の線分を得る。原論文では、方向が一様で独立という帰無モデルの下で、領域に含まれる $n$ 画素のうち $k$ 以上が方向許容幅を満たす確率を二項分布で求める。偶然の検出の期待数を

```math
\mathrm{NFA}=N_{\text{tests}}\Pr[\mathrm{Bin}(n,p_0)\ge k]
```

として抑える。$`p_0`$ は帰無モデルで方向が許容幅に入る確率である。試作が使用した `LSD_REFINE_STD` は OpenCV の標準精錬モードであり、NFA を得る `LSD_REFINE_ADV` の設定による評価は実施していない。[Grompone von Gioi ほか (2012)][lsd]、[OpenCV の LSD 仕様][ocv-hough]。

採否は元の絶対差分 $D_t$ 上で判定する。軸と平行な中央3 px帯を $\mathcal C$、軸から6〜8 px離れた両側の帯を $\mathcal B$ とし、

```math
C=\mathrm{median}_{\mathcal C}\,D_t-\mathrm{median}_{\mathcal B}\,D_t
```

を局所コントラストとする。LSD・ラドンの試作では長さ15 px以上、線分上のサンプル点がすべて ROI 内、$`C\ge15`$ DN を満たす線分を採用した。照合では整数に丸める前の端点を使った。領域方式も同じ帯で、成分画素が支持した位置について $C$ を測定する。

### 3.3 ラドン変換と有限区間

$f(x,y)$ を非負の応答画素値とすると、直線上の積分は

```math
\mathcal R f(\theta,\rho)=\int_{\mathbb R} f(\rho\cos\theta-s\sin\theta,\ \rho\sin\theta+s\cos\theta)\,ds
```

である。Hough の投票では二値点の個数を数え、ここではグレースケールの応答値を積算する。ラドンのピークは直線の向きと位置を示す。有限の軌跡は、ピークを与える帯で信号が支持される区間として切り出す。実装では DoG から6 DNを引いて0〜70 DNに切り詰め、256 px角のタイルを応答総和で順位付けした。上位8タイルに32 pxの余白を加え、2°刻みで回転して行方向に足し、3行和のピークを窓ごとに最大6個選んだ。帯内の6 DN以上の支持点を、欠損3画素まで連結し、長い区間を最大2本戻した。最大720投影、最大96区間。窓選択で低応答の流星を見逃す可能性がある。[Kak・Slaney (1988)][kak]、[Nir ほか (2018)][nir]。

### 3.4 連結成分、直交回帰、RANSAC

領域方式は $D_t>9$ を8近傍でラベル付けし、面積24画素以上かつ外接矩形の対角長15 px以上の領域を測定する。成分画素を $\mathbf p_i$、重心を $\bar{\mathbf p}$ とすると、

```math
\Sigma=\frac1N\sum_i(\mathbf p_i-\bar{\mathbf p})(\mathbf p_i-\bar{\mathbf p})^\mathsf T
```

の最大固有値に対応する単位方向 $\mathbf u$ が直交最小二乗の軸方向となる。$`\mathbf u`$ に沿う投影幅を長さ $L$、法線方向の投影幅を $W$ とし、$`r=L/\max(W,1)`$ とする。通常フィットでは $L\ge15$ px、$`r\ge3`$、$`C\ge15`$ DN を要求する。面積は二値画像の画素数で、Hough の輪郭面積とは測り方が異なる。[OpenCV のラベル付けと `fitLine`][ocv-shape]。

RANSAC は不採用領域の点対から直線仮説を作り、軸から2 px以内の支持点が最も多いものを選ぶ。同数なら支持点との距離の合計が小さい方を優先する。全領域画素に戻して支持点を求め、`fitLine` の `DIST_L2` で再推定する。再推定軸の支持点は24画素以上かつ成分の20%以上を必要とする。実装は仮説生成を1領域につき最大1,024点、最大64試行に限定した。独立な2点抽出で真の支持点の割合を $w$、試行回数を $T$ と近似したとき、少なくとも1回双方が支持点となる確率は $1-(1-w^2)^T$。領域外へ分離した画素や、最初の二値化で消えた軌跡はこの操作の入力に入らない。[Fischler・Bolles (1981)][ransac]。

面積 $A$、通常フィット時のコントラスト $C$、縦横比 $r$ を用いて、不採用領域を次の優先度で並べる。$`C`$ が未定義の領域の重みは0である。

```math
q=\log(1+A/24)\,\mathrm{clip}(C/15,0,1)\min(r/3,1).
```

上位64領域のみを試す。再推定後の閾値は通常フィットと独立に指定できる。軸から1.5 px以内の支持点を整数の投影ビンへ丸め、連続したビンの区間を求める。最長区間 $\ell_{\max}$ が45 px以上という条件は、再推定軸に適用する。

### 3.5 出現の符号と分類の範囲

軸の支持区間に沿うROI内の画素を重複なく抽出し、その集合を $P$ とする。設定では

```math
p_-=\frac{|\{\mathbf x\in P:S_t(\mathbf x)<0\}|}{|P|}<0.75,\qquad
p_+=\frac{|\{\mathbf x\in P:S_t(\mathbf x)>0\}|}{|P|}\ge0.75
```

を通常・再推定の採用軸に適用する。0も分母に含まれる。正の条件は、符号が混在する航空機の像や消失像を減らす手掛かりである。雲や樹木も正の差分を持つため、符号と直線性の組み合わせで流星クラスが確定するわけではない。分類器の候補には、時系列での延長・点滅、横断輝度プロファイルの形、CNN による軌跡パッチ分類がある。CNN では特徴写像からクラス別ロジット $z_k$ を求め、$`p_k=e^{z_k}/\sum_j e^{z_j}`$ とする方法がある。撮影夜をまたいだ学習・評価分割と背景クラスの注釈が必要で、今回のベンチマークでは学習・推論を実施していない。[LeCun ほか (1998)][cnn]。

### 3.6 計算量と測定時間の解釈

画素数を $N$、二値マスクの前景数を $F$、角度の数を $K$ とする。全前景点を全角度に投票する素朴な Hough は $O(FK)$、全画面を各角度で回転して加算する素朴なラドンは $O(KN)$ 程度の処理を要する。試作のラドンは対象窓の面積に応じて回転計算を減らし、Hough は確率的実装を使った。連結成分のラベル付け後に成分ごとの画素と輝度帯を測る領域方式では、細片が多い画像ほど呼び出し回数が増える。RANSAC も試行回数と評価点数に応じて費用が増える。したがって第5節の時間は、アルゴリズム名だけで決まる値ではなく、探索量、入力の残差、ライブラリ、診断出力を含む実装条件に対応する。

## 4. 実験方法

### 4.1 RAW 系列、設定と実装

| 系列 | フレーム範囲 | ペア数 | 参照となる流星 |
| --- | --- | ---: | --- |
| A　2024GEMINI_AIRCRAFT | `_C140335.ORF`〜`_C140346.ORF` | 11 | 所有者確認の2本。全RAWに航空機も写る |
| B　2021GEMINI | `_C150295.ORF`〜`_C150330.ORF` | 35 | 目視注釈3本。明るい1本、淡い1本、短く淡い1本 |
| C　2024GEMINI後半 | `_C140452.ORF`〜`_C140527.ORF` | 75 | 目視注釈1本。99.8 px、注釈軸の絶対差分コントラスト5 DN |

Aは配布元リポジトリの同梱 RAW。B・Cはローカルの RAW で、注釈ファイル、入力の同定、チェックサム、CLI 手順は実験記録にある。CはAの終了後に撮影間隔が空いた後半区間で、同夜・同構図で画像の重複がない。B・Cは今回目視で確認できた流星を記録した。検出器の出力を見る前に座標と許容幅を固定し、消失像は出現元と同一事象として扱った。

同じ RAW ローダーと隣接ペアを用い、比較の本走行は全画面 ROI、フックなし、デバッグ画像保存なし。通常 CLI から検出器のエントリーポイントを切り替え、試作出力プラグイン `pair_report` に候補・非候補の判定、支持軸、時間を残した。別試行では注記フックへの結果受け渡し、2つの spawn ワーカーでの判定・幾何の一致、中断後の再開を確認した。分類用の航空機注記は候補判定の本走行から外した。[[プラグインアーキテクチャ|Technical Processing Overview Plugin System Architecture (日本語)]]。

### 4.2 評価指標

画像 $i$ の候補フラグを $Y_i$、注釈軸の長さを $L^\ast$ とする。検出軸のうち向きの差が15°以内の部分を、注釈軸の許容幅内で切り出し、注釈軸に投影した区間の和集合を $\mathcal U$ とする。軌跡被覆率は

```math
c=\frac{|\mathcal U\cap[0,L^\ast]|}{L^\ast}.
```

長さの重複を除いて集計し、画像が候補 $Y_i=1$ で、かつ $c\ge0.5$ の場合を軌跡一致と数える。フレーム候補数 $\sum_iY_i$、確認済み流星のある候補画像数、軌跡一致数は別の指標である。処理時間は1ワーカーで各条件を3回測り、検出器内の全ペア合計と、RAW読込・候補保存・診断出力を含むCLI全体について、それぞれ中央値を報告する。実測環境は macOS arm64、Python 3.14.10、OpenCV 5.0.0、NumPy 2.5.5。

## 5. 実測結果

### 5.1 同梱11ペアでの初期5方式

| 方式 | 候補 / 11 | 軌跡一致 / 2 | 長い流星の被覆 | 短い流星の被覆 | 検出器内 / CLI全体 |
| --- | ---: | ---: | ---: | ---: | ---: |
| Hough | 11 | 2 | 94.8% | 63.4% | 0.087 / 6.93 s |
| 初期領域ベース | 3 | 1 | 100.0% | 0.0% | 4.22 / 11.13 s |
| DoG＋LSD | 11 | 2 | 99.9% | 84.3% | 1.43 / 8.32 s |
| 白トップハット＋LSD | 11 | 2 | 78.3% | 51.1% | 3.81 / 10.92 s |
| 限定ラドン | 11 | 2 | 99.8% | 79.4% | 1.31 / 8.28 s |

DoG＋LSD と限定ラドンは、短い軌跡を比較的広く覆った。両 LSD とラドンの候補集合はこの設定で Hough の11枚と同じ。初期領域ベースは候補を11枚から3枚に減らした。短い流星は近接する残差画素と一成分になり、通常フィットの縦横比1.85とコントラスト10 DNで採用条件を満たさなかった。

![図2。短い流星の同じ画素に重ねたHough、初期領域、DoG＋LSD、白トップハット＋LSD、ラドン、最終RANSACの軌跡](https://raw.githubusercontent.com/wiki/shin3tky/detect_meteors/images/meteor-algorithm-comparison/bundled-short-trail-detectors.png)

**図2　`_C140344.ORF` の実際の検出ログ。** 黄色は注釈の許容幅、水色は Hough が返した線分と各方式の採用軸、薄紫は初期領域で棄却された軸。見出しの百分率は採用軸による被覆率。右下のみ後続実験の64領域・9 DN・正負75%・45 px設定である。

### 5.2 領域方式の改良と閾値依存性

同梱の短い流星の領域は面積順で86位、3指標順で3位だった。元の474画素のうち183画素が再推定軸を支え、縦横比14.39、コントラスト26 DN、軌跡被覆100%になった。面積順64領域ではこの短い流星を回復できず、面積順128領域または3指標順64領域で回復した。3指標順64領域・15 DNでは候補が7枚となり、再推定後20 DNで5枚に減った。符号付き差分で長短2本の消失像を除外すると3枚、正の差分75%以上を求めると2枚になった。

![図3。長い流星と短い流星の実測符号付き差分。左が出現、右が消失](https://raw.githubusercontent.com/wiki/shin3tky/detect_meteors/images/meteor-algorithm-comparison/bundled-appearance-disappearance.png)

**図3　同一軌跡の出現と消失。** 上段は `_C140338.ORF` と `_C140339.ORF`、下段は `_C140344.ORF` と `_C140345.ORF`。橙は正、青は負。表示範囲は各行の左右で共通。実装が支持軸上で測った負の画素率は、消失側で99.6%と89.1%だった。

2021GEMINIでは再推定を20 DNにすると、淡い流星と短く淡い流星が残らなかった。通常フィットの15 DNを再推定にも要求していた実装では、設定値を15 DN未満にしても有効下限が15 DNだった。通常と再推定の閾値を独立にした上で比較した。

| 再推定後の閾値 | Bの候補 / 35 | Bの軌跡一致 / 3 | Aの候補 / 11 | Aの軌跡一致 / 2 |
| --- | ---: | ---: | ---: | ---: |
| 20 DN | 27 | 1 | 2 | 2 |
| 11 DN | 30 | 2 | 6 | 2 |
| 9 DN | 31 | 3 | 9 | 2 |
| 9 DN・連続区間40 px以上 | 15 | 3 | 3 | 2 |
| 9 DN・連続区間45 px以上 | 14 | 3 | 2 | 2 |

9 DNで同梱の消失像ペアが候補に戻ったとき、流星の消失軸は符号条件で引き続き棄却され、同じ画像にある樹木付近の別の3軸が採用された。その連続区間は25.0〜35.0 pxで、40 pxで外れた。残った `_C140336.ORF` の2軸はそれぞれ42.15 pxと40.30 pxで、45 pxで外れた。表の最終条件では、設定の検討に使ったA・Bの5本をすべて維持し、設定選択後の評価は次節のCを用いた。

![図4。40 pxで採用され45 pxで棄却されたC140336の2領域。直前・現在・直後RAWと軸を重ねた符号付き差分](https://raw.githubusercontent.com/wiki/shin3tky/detect_meteors/images/meteor-algorithm-comparison/c140336-refits.png)

**図4　`_C140336.ORF` を候補にした2つの再推定軸。** 左3列は隣接する実RAWの切り出しで、右端は `現在 − 直前` と再推定軸。正の画素率は77.0%と89.1%、再推定後のコントラストは12 DNと14 DNだった。

### 5.3 固定した最終条件とHough

最終の領域条件は再評価上限64領域、再推定後9 DN、正負75%、再推定軸の最長連続区間45 px。A・BのHoughと最終領域の結果は同じ入力・判定設定の保存ログを照合した。Cは両方式を同一の比較実験で交互に計測した。

| 系列 | Hough → 領域の候補 | 流星のある候補画像 | 軌跡一致 | 検出器内 Hough → 領域 | CLI全体 Hough → 領域 |
| --- | ---: | ---: | ---: | ---: | ---: |
| A　開発用 | 11 → 2 / 11 | 2 → 2 / 2 | 2 → 2 / 2 | 0.087 → 4.495 s | 6.93 → 11.220 s |
| B　開発用 | 31 → 14 / 35 | 3 → 3 / 3 | 1 → 3 / 3 | 0.318 → 1.926 s | 18.879 → 20.518 s |
| C　閾値決定後 | 66 → 4 / 75 | 1 → 0 / 1 | 0 → 0 / 1 | 0.688 → 31.437 s | 43.929 → 74.831 s |

A・Bの時間は異なる実験機会の中央値で、同時計測の条件効果として扱わない。CのCLI全体の3回の範囲はHoughで43.497〜44.406秒、領域方式で74.399〜75.981秒であり、同一入力上の中央値の差は30.902秒だった。候補保存枚数も方式間で異なるため、CLIの差には保存と診断のコストも含まれる。

![図5。目視注釈前に使った連続7コマのRAWと時間差分。中央のC140521に短い光跡が写る](https://raw.githubusercontent.com/wiki/shin3tky/detect_meteors/images/meteor-algorithm-comparison/c140521-raw-review.png)

**図5　後半区間の淡い流星を目視で確認した画像。** 上段はRAWの同じ位置、下段は `現在 − max(直前, 直後)`。端のコマでは片側の隣接画像を使った。

![図6。C140521の全画面とHough線分504本、流星の注釈、RANSACで棄却された支持軸](https://raw.githubusercontent.com/wiki/shin3tky/detect_meteors/images/meteor-algorithm-comparison/c140521-detector-evidence.png)

**図6　`_C140521.ORF` の実測ログと拡大診断。** 黄色は拡大位置または注釈の許容幅、水色はHough線分または棄却された再推定軸。Houghの504線分による注釈軌跡の被覆は0%。領域方式では優先順6位の領域が再推定され、棄却前の軸は48.6%を覆った。コントラスト6 DNと最長連続区間44.0 pxはいずれも下限に届かず、符号判定に進む前に外れた。

## 6. 統計学的評価と限界

### 6.1 対応のある候補画像の比較

同じペアに対して二つの候補フラグがあるため、候補数の差を対応表から求める。$`b`$ を Hough のみ候補、$`c`$ を領域のみ候補とすると、候補率の差は $(b-c)/n$ である。以下は保存ログのフレーム番号と直前番号をそろえて集計した値。

| 系列 | 両方候補 | Houghのみ | 領域のみ | 両方非候補 | 候補率の差 |
| --- | ---: | ---: | ---: | ---: | ---: |
| A | 2 | 9 | 0 | 0 | 81.8ポイント |
| B | 13 | 18 | 1 | 3 | 48.6ポイント |
| C | 4 | 62 | 0 | 9 | 82.7ポイント |

Aでは所有者確認のラベルに基づき、候補画像中の流星画像割合はHoughで2/11、最終領域では2/2。B・Cの参照は確認した流星の注釈で、全候補の分類を終えていないため、候補率を適合率や偽陽性率に読み替えられない。隣接ペアはRAWを共有し、撮影条件や航空機の軌跡も連続する。独立なペアを仮定した通常のMcNemar検定や、3回の再実行を独立標本とする検定はここでは用いない。

Cの系列内変動の感度を見るため、$`d_i=Y_{i,\mathrm H}-Y_{i,\mathrm R}`$ を巡回ブロックで再標本化した。開始位置を復元抽出し、連続する $l$ 点のブロックをつなぎ、先頭 $n$ 点の平均を計算した。各20,000回、乱数種0での百分位区間は以下のとおりである。端を循環させることと局所的な系列構造が概ね保たれることを仮定する。別撮影への外挿や母集団に対する有意性の根拠には使えない。[Politis・Romano (1991)][blocks]。

| ブロック長 | Cの候補率差の95%百分位範囲 |
| ---: | ---: |
| 4ペア | 72.0〜92.0ポイント |
| 8ペア | 72.0〜92.0ポイント |
| 12ペア | 72.0〜93.3ポイント |

### 6.2 軌跡一致の標本数と外的妥当性

Cでの両方式の一致は0/1であった。1件を独立なベルヌーイ標本と仮定しても、Clopper–Pearson の両側95%区間は0〜97.5%となる。Aの2/2、Bの3/3について同じ計算を形式的に行うと、それぞれ15.8〜100%、29.2〜100%。A・Bは設定選択に用いた系列であり、これらは少数例での不確実性を示す参考値である。既知の陽性が6本に限られること、CがAと同夜・同構図であること、部分注釈であることから、一般的な感度、特異度、撮影夜をまたぐ再現率の比較には、撮影夜単位で分けた追加の検証標本が必要である。[Clopper・Pearson (1934)][cp]。

## 7. 結論

前処理と探索方法は、同じ差分画像でも短い軌跡の支持区間を異なる形で残した。同梱系列ではDoG＋LSDと限定ラドンが短い軌跡を広く覆い、RANSACを加えた領域方式は、領域の選択順、符号、連続区間を組み合わせることで開発用の5本を維持しつつ候補を減らした。後半区間では候補数が大きく減った一方、最終条件では6 DN・44.0 pxの弱い再推定軸が落ちた。後半区間の結果は、候補画像の削減だけでは流星の維持を判断できず、軌跡被覆と見逃し原因を併記する必要があることを示す。


## 付録A　素朴な実装例

以下は Python・NumPy・OpenCV による説明用コードである。2×2ビニング後の同形状のグレースケール `uint16` 画像を入力とし、コード片を上から順に実行できる。連結成分の走査、RANSAC の点対探索、ラドンの全画面回転を直接記述した。第5節の時間と判定は、実験プラグインの値である。

### A.1 符号付き差分、背景推定とフィルタ

```python
import cv2
import numpy as np


def preprocess(current, previous):
    signed = current.astype(np.int32) - previous.astype(np.int32)
    absolute = cv2.absdiff(current, previous)
    image = absolute.astype(np.float32)
    dog = cv2.GaussianBlur(image, (0, 0), 1.0) - cv2.GaussianBlur(image, (0, 0), 3.0)
    ellipse = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (9, 9))
    top_hat = cv2.morphologyEx(absolute, cv2.MORPH_TOPHAT, ellipse)
    return signed, absolute, dog, top_hat


def median_background(current, older_frames):
    background = np.median(np.stack(older_frames), axis=0)
    return current.astype(np.float32) - background


def to_lsd_input(response):
    return (np.clip(response, 0, 70) * (255.0 / 70.0)).astype(np.uint8)
```

### A.2 Hough の候補判定と LSD の線分判定

```python
def hough_candidate(absolute):
    mask = (absolute > 9).astype(np.uint8) * 255
    mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
    found = cv2.HoughLinesP(mask, 1, np.pi / 180, 10, minLineLength=15, maxLineGap=5)
    lines = np.empty((0, 4)) if found is None else found.reshape(-1, 4)
    score = np.linalg.norm(lines[:, 2:] - lines[:, :2], axis=1).sum()
    contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    for contour in contours:
        width, height = sorted(cv2.minAreaRect(contour)[1])
        if cv2.contourArea(contour) > 3 and width > 0 and height / max(width, 1) > 3:
            return bool(score >= 30), lines
    return False, lines


def band_values(image, points, normal, offsets):
    height, width = image.shape
    values = []
    for offset in offsets:
        for point in points:
            x, y = np.rint(point + offset * normal).astype(int)
            if 0 <= x < width and 0 <= y < height:
                values.append(image[y, x])
    return values


def profile_contrast(image, points, direction):
    dx, dy = direction
    normal = np.array([-dy, dx])
    center = band_values(image, points, normal, (-1, 0, 1))
    sides = band_values(image, points, normal, (-8, -7, -6, 6, 7, 8))
    if not center or not sides:
        return -np.inf
    return float(np.median(center) - np.median(sides))


def lsd_segments(response, absolute):
    found, _, _, _ = cv2.createLineSegmentDetector(cv2.LSD_REFINE_STD).detect(
        to_lsd_input(response)
    )
    if found is None:
        return []
    accepted = []
    for x0, y0, x1, y1 in found.reshape(-1, 4):
        a, b = np.array([x0, y0]), np.array([x1, y1])
        length = np.linalg.norm(b - a)
        if length < 15:
            continue
        points = np.linspace(a, b, int(np.ceil(length)) + 1)
        if profile_contrast(absolute, points, (b - a) / length) >= 15:
            accepted.append((a, b))
    return accepted
```

この例の線分判定は全画面ROIを前提とする。処理領域を狭める場合は、サンプル位置と背景帯に対するROIの扱いも実装する。

### A.3 回転して加算するラドン投影

次の例はタイルを選ばず、画像全体から最も強い1ピークを探す。回転画像を囲む正方形を用意し、ゼロ埋めする。3行帯の支持点から最大3画素の穴を許して区間を復元する。大きなRAWでは作業量が大きいため、仕組みの確認には小さな切り出しを使える。

```python
def radon_segment(dog):
    signal = np.clip(dog.astype(np.float32) - 6, 0, 70)
    height, width = signal.shape
    side = int(np.ceil(np.hypot(height, width)))
    center = np.array([(width - 1) / 2, (height - 1) / 2])
    peak = 0.0
    for angle in range(0, 180, 2):
        matrix = cv2.getRotationMatrix2D(tuple(center), angle, 1.0)
        matrix[:, 2] += (side - 1) / 2 - center
        rotated = cv2.warpAffine(signal, matrix, (side, side))
        sums = np.pad(rotated.sum(axis=1), 1)
        projection = sums[:-2] + sums[1:-1] + sums[2:]
        row = int(projection.argmax())
        if projection[row] > peak:
            peak = projection[row]
            best = matrix, rotated, row
    if peak == 0:
        return None
    matrix, rotated, row = best
    band = rotated[max(0, row - 1) : row + 2]
    support = np.flatnonzero(band.max(axis=0) >= 6)
    if support.size == 0:
        return None
    groups = np.split(support, np.flatnonzero(np.diff(support) > 4) + 1)
    run = max(groups, key=lambda group: group[-1] - group[0])
    if run[-1] - run[0] < 15:
        return None
    inverse = cv2.invertAffineTransform(matrix)
    return np.array([[run[0], row, 1], [run[-1], row, 1]]) @ inverse.T
```

### A.4 連結成分、RANSAC、連続支持と符号

```python
def components(absolute):
    mask = (absolute > 9).astype(np.uint8)
    count, labels, stats, _ = cv2.connectedComponentsWithStats(mask, connectivity=8)
    for label in range(1, count):
        _, _, width, height, area = stats[label]
        if area >= 24 and np.hypot(int(width) - 1, int(height) - 1) >= 15:
            y, x = np.where(labels == label)
            yield np.column_stack((x, y)).astype(np.float32)


def perpendicular_distance(points, origin, direction):
    dx, dy = direction
    return np.abs((points - origin) @ np.array([-dy, dx]))


def fit_axis(points):
    vx, vy, x, y = cv2.fitLine(points, cv2.DIST_L2, 0, 0.01, 0.01).ravel()
    return np.array([x, y]), np.array([vx, vy])


def ransac_refit(points, rng, trials=64):
    if len(points) < 24:
        return None
    best = np.zeros(len(points), dtype=bool)
    best_key = (0, -np.inf)
    for _ in range(trials):
        i, j = rng.choice(len(points), 2, replace=False)
        vector = points[j] - points[i]
        direction = vector / np.linalg.norm(vector)
        distances = perpendicular_distance(points, points[i], direction)
        inliers = distances <= 2
        key = (int(inliers.sum()), -float(distances[inliers].sum()))
        if key > best_key:
            best, best_key = inliers, key
    if best.sum() < 24 or best.mean() < 0.2:
        return None
    origin, direction = fit_axis(points[best])
    refined = perpendicular_distance(points, origin, direction) <= 2
    if refined.sum() < 24 or refined.mean() < 0.2:
        return None
    return origin, direction, points[refined]


def measure_refit(absolute, signed, refit):
    origin, direction, points = refit
    along = (points - origin) @ direction
    across = (points - origin) @ np.array([-direction[1], direction[0]])
    bins = np.unique(np.floor(along[np.abs(across) <= 1.5] + 0.5).astype(int))
    if bins.size == 0:
        return False, []
    spans = []
    for run in np.split(bins, np.flatnonzero(np.diff(bins) > 1) + 1):
        lo = max(along.min(), run[0] - 0.5)
        hi = min(along.max(), run[-1] + 0.5)
        if hi > lo:
            spans.append((origin + lo * direction, origin + hi * direction))
    if not spans:
        return False, []
    longest = max(np.linalg.norm(b - a) for a, b in spans)
    contrast = profile_contrast(absolute, origin + bins[:, None] * direction, direction)
    height, width = signed.shape
    coordinates = set()
    for a, b in spans:
        for x, y in np.rint(np.linspace(a, b, int(np.ceil(np.linalg.norm(b - a))) + 1)).astype(int):
            if 0 <= x < width and 0 <= y < height:
                coordinates.add((x, y))
    if not coordinates:
        return False, spans
    values = np.array([signed[y, x] for x, y in coordinates])
    aspect = np.ptp(along) / max(1, np.ptp(across))
    accepted = (
        np.ptp(along) >= 15 and aspect >= 3 and contrast >= 9 and longest >= 45
        and np.mean(values < 0) < 0.75 and np.mean(values > 0) >= 0.75
    )
    return bool(accepted), spans


def all_refits(current, previous):
    signed, absolute, _, _ = preprocess(current, previous)
    rng = np.random.default_rng(0)
    detections = []
    for points in components(absolute):
        refit = ransac_refit(points, rng)
        if refit is not None:
            accepted, support = measure_refit(absolute, signed, refit)
            if accepted:
                detections.extend(support)
    return detections
```

投影位置がちょうど半画素の場合、この例では大きい方の整数ビンへ入れる。この説明用の `all_refits` は全測定領域で再推定する。実験プラグインでは通常フィットで採用した領域を先に保持し、不採用領域だけに優先順と64領域上限を適用する。さらに符号判定は両方の採用軸にかける。

### A.5 実RAWの小領域での実行例

本体リポジトリのルートで、同梱の短い流星のペアから図1と同じ領域を取り出す。コードはこの領域だけを入力にして各方式を実行する。

```python
from meteor_core.image_io import load_and_bin_raw_fast

raw_dir = "rawfiles/2024GEMINI_AIRCRAFT"
crop = np.s_[160:280, 1510:1610]
previous = load_and_bin_raw_fast(f"{raw_dir}/_C140343.ORF")[crop]
current = load_and_bin_raw_fast(f"{raw_dir}/_C140344.ORF")[crop]
signed, absolute, dog, top_hat = preprocess(current, previous)

print("Hough candidate", hough_candidate(absolute)[0])
print("DoG and top-hat LSD", len(lsd_segments(dog, absolute)),
      len(lsd_segments(top_hat, absolute)))
print("Radon peak yielded a segment", radon_segment(dog) is not None)
print("Accepted refit spans", len(all_refits(current, previous)))
```

実測環境で実行すると、Houghの候補判定は真、LSDはDoGと白トップハットで各1線分、ラドンは1区間、領域再推定は1支持区間だった。ヒストグラム、連結成分、線分候補は切り出しの境界に依存する。図2と第5節の被覆率の再現には、本体CLIの全画面実行と保存した判定ログを使う。


## 付録B　集計と図の再現

実験記録は本体リポジトリの `feature/2_0_1` のコミット `817c831` にある。そこから `docs/detector_comparison_2.0.1_ja.md` の手順、`experiments/region_comparison` の検出器・注釈・集計スクリプトを参照する。同梱以外の2系列は元のローカルRAWが必要。ROIやフック、ワーカー数、線分の照合基準も記録とそろえる。

```bash
git show 817c831:docs/detector_comparison_2.0.1_ja.md
```

Aの図1〜3は、Wikiの `scripts/render_meteor_algorithm_figures.py` を本体リポジトリのルートから実行して再生成する。入力はRAWディレクトリ、Aの注釈、出力先、初期5方式と最終領域方式の順に6つの `pairs.jsonl`。下例の `region-final` は、記録にある領域方式の設定で `ransac_min_contrast=9` と `ransac_min_contiguous_support_px=45` を指定して実行した保存先とする。図4〜6は調査・比較時に作った画像もWiki内に保存した。図5・6の再生成には本体の `render_2024_gemini_late.py` を使う。

```bash
wiki_dir=../detect_meteors.wiki
PYTHONPATH="$PWD:$PWD/experiments/region_comparison" .venv/bin/python \
  "$wiki_dir/scripts/render_meteor_algorithm_figures.py" \
  rawfiles/2024GEMINI_AIRCRAFT experiments/region_comparison/meteor_labels.json \
  "$run_root/figures" \
  "$run_root/hough/pairs.jsonl" "$run_root/region/pairs.jsonl" \
  "$run_root/lsd_dog/pairs.jsonl" "$run_root/lsd_tophat/pairs.jsonl" \
  "$run_root/radon/pairs.jsonl" "$run_root/region-final/pairs.jsonl"
```

次の例は同じペアの判定を照合し、6.1節の対応表と循環ブロックの百分位範囲を計算する。候補フラグの入力は実測ログを使う。

```python
import json
from pathlib import Path


def compare_candidates(hough_path, region_path):
    reports = []
    for path in (hough_path, region_path):
        rows = [json.loads(line) for line in Path(path).read_text().splitlines()]
        reports.append(sorted(rows, key=lambda row: row["frame_index"]))
    hough, region = reports
    keys = ("frame_index", "prev_frame_index", "current")
    if [tuple(r[k] for k in keys) for r in hough] != [tuple(r[k] for k in keys) for r in region]:
        raise ValueError("Pair order or input frame differs")
    a = np.array([r["is_candidate"] for r in hough], dtype=bool)
    b = np.array([r["is_candidate"] for r in region], dtype=bool)
    table = [(a & b).sum(), (a & ~b).sum(), (~a & b).sum(), (~a & ~b).sum()]
    return tuple(int(value) for value in table), a.astype(int) - b.astype(int)


def block_interval(delta, block_size, draws=20_000):
    n = len(delta)
    blocks = (n + block_size - 1) // block_size
    rng = np.random.default_rng(0)
    starts = rng.integers(n, size=(draws, blocks))
    indices = (starts[:, :, None] + np.arange(block_size)) % n
    samples = delta[indices.reshape(draws, -1)[:, :n]]
    return np.quantile(samples.mean(axis=1), [0.025, 0.975])
```

## 参考文献

1. R. O. Duda, P. E. Hart (1972), “Use of the Hough Transformation to Detect Lines and Curves in Pictures,” *Communications of the ACM*, 15(1), 11–15. [著者の技術報告][duda]。
2. D. G. Lowe (2004), “Distinctive Image Features from Scale-Invariant Keypoints,” *International Journal of Computer Vision*, 60, 91–110. [論文][lowe]。
3. R. Grompone von Gioi, J. Jakubowicz, J.-M. Morel, G. Randall (2012), “LSD: a Line Segment Detector,” *Image Processing On Line*, 2, 35–55. [論文と実装][lsd]。
4. A. C. Kak, M. Slaney (1988), *Principles of Computerized Tomographic Imaging*, IEEE Press. [SIAM再版][kak]。
5. G. Nir, B. Zackay, E. O. Ofek (2018), “Optimal and Efficient Streak Detection in Astronomical Images.” [論文][nir]。
6. M. A. Fischler, R. C. Bolles (1981), “Random Sample Consensus,” *Communications of the ACM*, 24(6), 381–395. [論文][ransac]。
7. Y. LeCun, L. Bottou, Y. Bengio, P. Haffner (1998), “Gradient-Based Learning Applied to Document Recognition,” *Proceedings of the IEEE*, 86(11), 2278–2324. [論文][cnn]。
8. C. J. Clopper, E. S. Pearson (1934), “The Use of Confidence or Fiducial Limits Illustrated in the Case of the Binomial,” *Biometrika*, 26(4), 404–413. [DOI][cp]。
9. D. N. Politis, J. P. Romano (1991), “A Circular Block-Resampling Procedure for Stationary Data,” Stanford University Technical Report EFS NSF 370. [技術報告][blocks]。
10. OpenCV, [Image Filtering][ocv-filter]、[Feature Detection][ocv-hough]、[Structural Analysis and Shape Descriptors][ocv-shape]。

[duda]: https://comp-eng.binus.ac.id/files/2012/04/R.O.-Duda-Use-of-the-hough-transformation-to-detect-lines-and-curves-in-pictures1.pdf
[lowe]: https://doi.org/10.1023/B:VISI.0000029664.99615.94
[lsd]: https://www.ipol.im/pub/art/2012/gjmr-lsd/
[kak]: https://epubs.siam.org/doi/10.1137/1.9780898719277
[nir]: https://arxiv.org/abs/1806.04204
[ransac]: https://www.sri.com/wp-content/uploads/2021/12/ransac-publication.pdf
[cnn]: https://bottou.org/papers/lecun-98h
[cp]: https://doi.org/10.1093/biomet/26.4.404
[blocks]: https://statistics.stanford.edu/technical-reports/circular-block-resampling-procedure-stationary-data
[ocv-filter]: https://docs.opencv.org/4.x/d4/d86/group__imgproc__filter.html
[ocv-hough]: https://docs.opencv.org/4.x/dd/d1a/group__imgproc__feature.html
[ocv-shape]: https://docs.opencv.org/4.x/d3/dc0/group__imgproc__shape.html
