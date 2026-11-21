# 連続星景写真における流星光跡検出の比較 ― 前処理と検出手法の評価

**技術報告｜Detect Meteors 2.0.1 開発実験｜2026年11月20日**

[[English|Meteor Detection Algorithm Comparison]]

全露光の目視ラベルを用いた[[追試と再評価|Meteor Detection Evaluation with Reviewed Labels (日本語)]]に、適合率・再現率、線分の共通検証、時間方向の中央値背景、疑似光跡の回収試験をまとめた。以下には比較の経緯と当初の実測値を残した。

## 要旨

連続撮影した星景写真の RAW データを用い、フレーム間差分に基づく流星光跡の検出手法を比較した。比較対象は、確率的ハフ変換、連結成分解析、ガウシアン差分またはホワイトトップハットと線分検出器（LSD）を組み合わせた2方式、および探索窓を限定したラドン変換である。領域方式には、RANSAC による直線の再推定、差分の符号による選別、再推定軸に沿って画素の支持が途切れない区間の長さによる判定を段階的に加えた。同梱の11ペアと 2021GEMINI の35ペアでは、最終設定で参照光跡5本すべてに一致した。設定の決定後に評価した同夜・同構図の別区間75ペアでは、基準のハフ方式が66枚、最終設定の領域方式が4枚を候補に選んだ。この区間で目視により確認した淡く短い流星1本について、ハフ方式は流星が写ったフレームを候補に含めたが、両方式とも光跡を検出できなかった。候補判定、参照光跡との一致、処理時間を分けて評価し、目視確認の対象を減らす効果と、淡い流星を含むフレームを維持する上での限界を示した。

**キーワード**　流星光跡、フレーム間差分、モルフォロジー、線分検出、ラドン変換、連結成分、RANSAC

## 1. 研究目的と観測モデル

流星は露光中の短い時間に発光し、星景写真には細長い光跡として記録される。人工衛星や航空機の光跡、風で動く樹木の輪郭にも直線に近い形状が現れる。検出処理には、目視確認に回すフレームを選ぶことと、画像上で光跡の位置と範囲を求めることの二つの役割がある。本報告では、前処理が画素値と形状に与える影響を調べ、検出手法ごとに候補判定と光跡の検出結果を比較する。用語と記号は、プロジェクトの[[技術用語・記号の統一規約|Technical Terminology (日本語)]]に従う。

第 $t$ フレームの解析画像における座標 $(x,y)$ の画素値を $I_t(x,y)$ とする。露光時間にわたって積分された背景成分 $B_t$、流星の信号 $M_t$、その他の変動成分 $U_t$ と雑音 $\epsilon_t$ を用いて、次のように近似する。

```math
I_t(x,y)=B_t(x,y)+M_t(x,y)+U_t(x,y)+\epsilon_t(x,y)
```

ここで $\mathbf x=(x,y)$ と表す。点像分布関数（PSF）$`h`$ が局所的に位置によらないと仮定する。時刻 $s$ における流星の像面位置を $\mathbf p(s)$、信号の強さを $a(s)$ とすると、流星による画素値の増分は露光区間 $E_t$ 上の積分 $`M_t(\mathbf x)=\int_{s\in E_t} a(s)h(\mathbf x-\mathbf p(s))\,ds`$ で表される。発光強度の変化や PSF による広がりがあるため、目視で確認できる光跡の長さ、像の幅、閾値を超える画素が連なる区間の長さは一般に異なる。

RAW ローダはモザイク配列の $2\times2$ ブロックごとに画素値を平均し、小数部を切り捨てて単一チャネルの `uint16` 解析画像を出力する。DN（digital number）は解析画像とその差分における画素値の単位である。空間量はビニング後の画素を基準とし、座標 $x$ は右向き、座標 $y$ は下向きに取る。位置合わせと画素値の正規化は行わず、全画面を関心領域（ROI）とした。恒星像が微小変位 $\boldsymbol\delta$ だけ移動すると、背景の差分には一次近似で $-\boldsymbol\delta\cdot\nabla B$ の残差が生じる。[[基準検出器と RAW 処理|Technical Processing Overview (日本語)]]。

## 2. 前処理

### 2.1 フレーム間差分と時間方向の背景推定

現在フレームと直前フレームの符号付き差分を $\Delta_t$、絶対値差分を $D_t$ とする。前景を表す指示関数 $F_t$ は、差分閾値 $\tau$ と ROI によって定める。

```math
\Delta_t=I_t-I_{t-1},\qquad D_t=|\Delta_t|,\qquad
F_t(x,y)=\mathbf 1[D_t(x,y)>\tau]\,\mathbf 1[(x,y)\in\mathrm{ROI}].
```

対象が第 $t$ フレームだけに写ると、その光跡は $`\Delta_t`$ で正、$`\Delta_{t+1}`$ で負の差分として現れる。絶対値差分ではどちらも正になるため、光跡が出現したフレームとその次のフレームの両方が候補になり得る。場面を固定し、各フレームの雑音を平均ゼロ、分散 $\sigma_\epsilon^2$ の独立な確率変数と仮定すると、差分の雑音分散は $2\sigma_\epsilon^2$ である。フレーム間の雑音に相関がある場合は、分散の和に共分散項を加味する。

```math
\mathrm{Var}(\Delta_t)=
\mathrm{Var}(\epsilon_t)+\mathrm{Var}(\epsilon_{t-1})
-2\,\mathrm{Cov}(\epsilon_t,\epsilon_{t-1}).
```

ここでの分散は、場面を固定したときの画素値のばらつきを指す。

時間方向の中央値を用いる場合は、直前の $m$ フレームについて同じ座標の画素値を集め、その中央値 $`\widehat B_t(x,y)=\mathrm{median}_{1\le j\le m}\,I_{t-j}(x,y)`$ を背景の推定値とする。対象が写るフレームが窓内の半数未満であれば、一過性の高い画素値の影響を抑えられる。恒星像の移動や雲の明るさの変化がある場合は、窓長と位置合わせが推定誤差を左右する。空間メディアンフィルタは単一フレーム内の近傍に適用する。孤立した異常値の除去に有効だが、近傍内の少数の画素しか占めない細い光跡も弱め得る。メディアンを用いる手法は今回の比較に含めていない。目視注釈の際には前後のフレームを用いた $I_t-\max(I_{t-1},I_{t+1})$ も参照した。検出器が入力とするのは、現在と直前の2フレームである。[OpenCV の画像フィルタ仕様][ocv-filter]。

### 2.2 ガウシアン差分

標準偏差 $\sigma$ の二次元ガウス核を $G_\sigma(x,y)=(2\pi\sigma^2)^{-1}\exp[-(x^2+y^2)/(2\sigma^2)]$ とする。絶対値差分に対し、標準偏差の異なるガウス核で平滑化した画像の差を求めた。

```math
R_{\mathrm{DoG}}=(G_{\sigma_1}-G_{\sigma_2})*D_t,\qquad
\sigma_1=1\ \mathrm{px},\quad \sigma_2=3\ \mathrm{px}
```

ガウシアン差分（DoG）では、二つの平滑化で共通に残る直流成分が相殺され、高い空間周波数成分も両方の核で減衰する。そのため、中間の周波数帯が強調される。光跡の幅がその帯域に対応していれば、緩やかに変化する背景と分離しやすい。$`\sigma_2=k\sigma_1`$ とおく。$`k`$ が1に近いとき、$`\partial_\sigma G_\sigma=\sigma\nabla^2G_\sigma`$ から、一次近似 $`G_\sigma-G_{k\sigma}\simeq -(k-1)\sigma^2\nabla^2G_\sigma`$ を得る。この式はスケール正規化ラプラシアンとの関係を示す。実験では $k=3$ とし、ガウス平滑化の差を直接計算した。[Lowe (2004)][lowe]。

### 2.3 オープニングとホワイトトップハット

平坦な構造要素 $K$ に対し、グレースケール画像の収縮を $(D\ominus K)(\mathbf x)=\min_{\mathbf k\in K}D(\mathbf x+\mathbf k)$、膨張を $(D\oplus K)(\mathbf x)=\max_{\mathbf k\in K}D(\mathbf x-\mathbf k)$ と定める。収縮に続けて同じ構造要素で膨張するとオープニングになる。ホワイトトップハットの応答は、入力とオープニング後の画像との差である。

```math
D\circ K=(D\ominus K)\oplus K,\qquad R_{\mathrm{TH}}=D-(D\circ K).
```

オープニングで除かれやすい細い明部は、差し引き後に正の応答として残る。ホワイトトップハットには $9\times9$ px の楕円形構造要素を用いた。基準のハフ方式では、絶対値差分を二値化した後に $3\times3$ px の正方形でオープニングを行う。この処理では孤立点とともに、構造要素を内包できない細い光跡も消えることがある。LSD では、各フィルタの応答を0〜70 DNに制限し、$`Q(R)=\lfloor255\,\mathrm{clip}(R,0,70)/70\rfloor`$ により8ビットに量子化した。上限の70 DNは、同梱系列の最初のペアにおける両応答の99.9パーセンタイルをもとに設定し、全ペアに共通とした。[OpenCV の画像フィルタ仕様][ocv-filter]。

![図1。同梱の短い流星に対する実際のRAW、符号付き差分、絶対差分、ハフ方式の入力、DoG、ホワイトトップハット](https://raw.githubusercontent.com/wiki/shin3tky/detect_meteors/images/meteor-algorithm-comparison/bundled-preprocessing.png)

**図1　`_C140343.ORF` と `_C140344.ORF` のフレーム間差分と前処理結果。** 全パネルで解析画像の同じ範囲を示す。B では橙を正、青を負の差分に割り当てた。C・E・F の表示範囲は0〜70 DNで共通とし、E の負値は0で表示した。D は閾値9 DNと正方形のオープニングを適用した二値マスクである。

## 3. 検出器と候補判定

### 3.1 確率的ハフ変換と外部輪郭

直線の法線角を $\theta$、原点からの符号付き距離を $\rho$ とすると、直線は $\rho=x\cos\theta+y\sin\theta$ で表せる。二値マスクの前景画素ごとに、離散化した各角度 $\theta_j$ について距離を求め、対応するビンに投票する。同一直線上の画素は、その直線の法線角で同じ距離ビンに投票する。基準検出器では `cv2.HoughLinesP` を用いた。距離の刻みは1 px、角度の刻みは1°、投票閾値は10、線分長の下限は15 px、連結を許す間隔の上限は5 pxである。[Matas ほか (2000)][ppht]。

ROI 内で返された線分の長さの総和をハフ線分スコア $S$（px）とする。重複する線分もそれぞれ加算する。外部輪郭については、輪郭面積 $A_c$（px²）と最小面積外接矩形のアスペクト比 $R_c$ を計測する。矩形の辺長がいずれも正である場合に、長辺を短辺で割った値を用いる。ただし分母の短辺には1 pxの下限を設ける。候補と判定するのは、$`S\ge30`$ を満たし、かつ $A_c>3$ と $R_c>3$ の両方を満たす輪郭が少なくとも一つある場合である。線分スコアと輪郭条件はフレーム全体で判定するため、候補に選ばれたフレームでも、条件を満たした線分や輪郭が流星光跡に由来するとは限らない。[Duda・Hart (1972)][duda]、[OpenCV の線分検出仕様][ocv-hough]。

### 3.2 LSD と光跡に直交する画素値プロファイル

線分検出器（Line Segment Detector, LSD）は、勾配 $\nabla Q$ に直交する等画素値線の接線方向を求める。接線の向きが近い画素をまとめて支持領域とし、その領域に矩形を当てはめて線分の端点を求める。原論文の *a contrario* 法では、各画素の向きが独立かつ一様という帰無モデルを置く。矩形内の $n$ 画素のうち少なくとも $`k`$ 画素の方向が許容範囲に入る確率を二項分布で求め、検定数 $N_{\text{tests}}$ を掛けて、偶然に検出される線分数の指標（NFA）を得る。

```math
\mathrm{NFA}=N_{\text{tests}}\Pr[\mathrm{Bin}(n,p_0)\ge k]
```

ここで、$`p_0`$ は帰無モデルの下で1画素の向きが許容範囲に入る確率である。NFA は方向の整合に関する指標である。今回用いた OpenCV の `LSD_REFINE_STD` は標準の精緻化モードであり、NFA を計算する `LSD_REFINE_ADV` は比較対象に含めなかった。[Grompone von Gioi ほか (2012)][lsd]、[OpenCV の LSD 仕様][ocv-hough]。

線分の採否は、フィルタ処理前の絶対値差分 $D_t$ 上で評価する。推定軸に沿った幅3 pxの中央帯を $\mathcal C$、軸に直交する方向に6〜8 px離れた左右の帯を合わせて $\mathcal B$ とし、両者の画素値の中央値の差を局所コントラスト $C$ とする。

```math
C=\mathrm{median}_{\mathcal C}\,D_t-\mathrm{median}_{\mathcal B}\,D_t
```

両 LSD 方式とラドン方式では、長さが15 px以上で、線分に沿うサンプル点がすべて ROI に含まれ、$`C\ge15`$ DN を満たす線分を採用した。光跡との照合にはサブピクセル精度の端点を用いた。領域方式でも、連結成分に画素の支持がある軸上の位置で同じコントラストを測る。

### 3.3 探索窓を限定したラドン変換

応答画像を $f(x,y)$ とすると、法線角 $\theta$、原点からの符号付き距離 $\rho$ で指定した直線に沿うラドン投影は、次の積分で表される。

```math
\mathcal R f(\theta,\rho)=\int_{\mathbb R} f(\rho\cos\theta-s\sin\theta,\ \rho\sin\theta+s\cos\theta)\,ds
```

離散画像では、応答画像を回転させて行方向に加算し、直線に沿った積分を近似した。ハフ変換が二値マスクの前景画素を数えるのに対し、この方式は非負の応答値を足し合わせる。投影値のピークから直線の向きと位置を求め、ピークに対応する帯の中で応答が連なる範囲を線分とした。

DoG 応答から6 DNを引いて0〜70 DNに制限し、256 px角のタイルを応答値の総和で順位付けした。上位8タイルの周囲に32 pxの余白を加え、0°から178°まで2°刻みで回転した。各窓について、隣接3行の和から最大6個の局所ピークを選んだ。ピークの帯で応答が6 DN以上となる列を求め、欠落が3列以内なら同じ区間にまとめた。各ピークから最長の2区間までを残し、逆変換で元の座標に戻した。探索上限は1ペアにつき720投影、96線分である。応答の総和が小さい窓は探索から外れるため、淡い流星がその中にある場合は見逃し得る。[Kak・Slaney (1988)][kak]、[Nir ほか (2018)][nir]。

### 3.4 連結成分、直交回帰、RANSAC

領域方式では、絶対値差分が9 DNを超える前景画素を8近傍でラベル付けする。画素数が24以上で、座標軸に平行な外接矩形の対角長が15 px以上となる連結成分を計測対象とした。成分内の画素中心を $\mathbf p_i$、画素数を $N$、重心を $\bar{\mathbf p}$ とすると、画素中心の共分散行列は次式で表される。

```math
\Sigma=\frac1N\sum_i(\mathbf p_i-\bar{\mathbf p})(\mathbf p_i-\bar{\mathbf p})^\mathsf T
```

画素中心と直線の垂直距離の二乗和を最小にする直線は、重心を通り、$`\Sigma`$ の最大固有値に対応する単位ベクトル $`\mathbf u`$ を方向とする。成分画素を直線方向と法線方向に投影し、それぞれの投影の広がりを $L$ と $W$ とすると、アスペクト比は $`r=L/\max(W,1)`$ である。初回の直線当てはめでは $L\ge15$ px、$`r\ge3`$、$`C\ge15`$ DN を採用条件とした。成分の面積は画素数で数える。第3.1節の輪郭面積 $A_c$ は輪郭多角形の面積である。[OpenCV のラベル付けと `fitLine`][ocv-shape]。

RANSAC（Random Sample Consensus）では、初回の当てはめで棄却された成分を対象に、互いに異なる2点から直線の仮説を作る。直線から2 px以内の支持点が最も多い仮説を選び、同数なら支持点の垂直距離の合計が小さい方を優先する。仮説の評価には1成分あたり最大1,024点を使い、試行数は64回を上限とした。選んだ仮説について成分の全画素から支持点を求め、`cv2.fitLine` の `DIST_L2` で直線を再推定する。再推定後に求め直した支持点は24点以上、かつ成分の画素数の20%以上でなければならない。支持点の割合を $w$、試行数を $T$ とすると、点の総数が十分に多く各試行が独立である場合、2点とも支持点である試行が少なくとも1回生じる確率は、近似的に $1-(1-w^2)^T$ である。初めの二値化で消えた画素や、別の成分に分かれた画素は再推定の対象に入らない。[Fischler・Bolles (1981)][ransac]。

再推定の順序は、連結成分の画素数 $A$、初回の当てはめで求めた局所コントラスト $C$ とアスペクト比 $r$ から算出する。$`C`$ を計測できない成分では、コントラストの重みを0とする。

```math
q=\log(1+A/24)\,\mathrm{clip}(C/15,0,1)\min(r/3,1).
```

優先度の高い順に最大64成分を再評価する。再推定軸のコントラスト閾値は、初回の当てはめとは別に設定できる。軸から1.5 px以内の支持点を軸上に投影し、1 px刻みのビンに丸める。画素が入ったビンが連なる区間ごとに長さを求め、最長連続支持区間の長さを $\ell_{\max}$ とする。最終設定では、再推定軸に限り、この長さが45 px以上であることを求めた。

### 3.5 符号付き差分による選別と対象の分類

軸の支持区間に沿って抽出した ROI 内の画素から重複を除き、その集合を $P$ とする。負と正の差分を示す画素の割合をそれぞれ $p_-$、$`p_+`$ とすると、最終設定の符号条件は次のように表せる。

```math
p_-=\frac{|\{\mathbf x\in P:\Delta_t(\mathbf x)<0\}|}{|P|}<0.75,\qquad
p_+=\frac{|\{\mathbf x\in P:\Delta_t(\mathbf x)>0\}|}{|P|}\ge0.75
```

符号条件は、形状とコントラストの条件を満たした軸に適用する。分母には差分が0の画素も含む。負の差分が75%以上を占める軸を除外し、さらに正の差分が75%以上の軸を採用することで、消失像や正負が混在する残差を抑える。雲や樹木にも正の差分は生じる。流星、航空機、人工衛星を区別するには、複数フレームにわたる持続や点滅、軸に直交する画素値プロファイルなども手掛かりになり得る。畳み込みニューラルネットワーク（CNN）で光跡を含む小領域を分類する方法も考えられる。例えばロジット $`z_k`$ からソフトマックス $`p_k=e^{z_k}/\sum_j e^{z_j}`$ でクラス別スコアを得る。その評価には流星以外のクラスも注釈し、学習用と評価用のデータを撮影夜単位で分ける必要がある。今回の実験では学習・推論は行わなかった。[LeCun ほか (1998)][cnn]。

### 3.6 計算量と測定時間の解釈

前景画素数を $F$、走査する角度数を $K$ とすると、全前景画素から各角度に投票する素朴なハフ変換の計算量は $O(FK)$ である。面積 $N$ 画素の画像を各角度で回転させて加算するラドン投影は、おおむね $O(KN)$ の計算を要する。実装では、ハフ方式に確率的ハフ変換を用い、ラドン方式では回転する範囲を探索窓に絞った。領域方式では連結成分のラベル付けに加えて、各成分の形状と画素値プロファイルを計測する。再推定の負荷は、対象成分数、試行数、仮説の評価に使う点数に依存する。第5節の処理時間は、これらの実装条件と、入出力や診断結果の書き出しを含む計測条件の下で得た値である。

## 4. 実験方法

### 4.1 RAW 系列、設定と実装

| 系列 | フレーム範囲 | ペア数 | 参照となる流星 |
| --- | --- | ---: | --- |
| A　[2024GEMINI_AIRCRAFT](https://github.com/shin3tky/detect_meteors_assets/tree/4825b9256adc68452f9ce1efa47548742e921bff/rawfiles/2024GEMINI_AIRCRAFT) | `_C140335.ORF`〜`_C140346.ORF` | 11 | 所有者確認の2本。全RAWに航空機も写る |
| B　[2021GEMINI](https://github.com/shin3tky/detect_meteors_assets/tree/4825b9256adc68452f9ce1efa47548742e921bff/rawfiles/2021GEMINI) | `_C150295.ORF`〜`_C150330.ORF` | 35 | 目視注釈3本。明るい1本、淡い1本、短く淡い1本 |
| C　[2024GEMINI後半](https://github.com/shin3tky/detect_meteors_assets/tree/4825b9256adc68452f9ce1efa47548742e921bff/rawfiles/2024GEMINI) | `_C140452.ORF`〜`_C140527.ORF` | 75 | 目視注釈1本。99.8 px、注釈軸の絶対差分コントラスト5 DN |

3系列の RAW データは `detect_meteors_assets` から Git LFS で取得できる。実験記録では系列Aを「同梱系列」と呼ぶ。各系列の入力範囲、チェックサム、注釈ファイルは実験記録に示した。系列Cは、系列Aと同じ夜に同じ構図で撮影された後半の区間である。入力に重複はなく、系列A・Bで領域方式の設定を決めた後に評価した。光跡の中心線と許容幅は、各比較の検出出力を参照せず、目視で定めた。流星が写ったフレームの次に生じる消失像は、元の流星と同一事象として扱った。

全方式に同じ RAW ローダとフレームペアを使った。比較時は全画面を ROI とし、パイプラインフックとデバッグ画像の保存を無効にした。CLI で検出プラグインを切り替え、出力プラグイン `pair_report` に、全ペアの候補判定、線分または軸の支持区間、処理時間を記録した。別の試行では、判定を変えずに注記をフックから出力へ渡せること、2つのワーカプロセス（`spawn`）で逐次処理と同じ判定と検出軸が得られること、中断後に再開できることを確認した。[[プラグインアーキテクチャ|Technical Processing Overview Plugin System Architecture (日本語)]]。

### 4.2 評価指標

ペア $i$ の現在フレームを候補として採用したときに1を取る指示変数を $Y_i$ とする。検出線分のうち参照中心線との角度差が15°以内のものを、注釈で定めた帯の内側に切り詰め、中心線に投影する。角度差は端点の順序によらない。投影した区間の和集合を $\mathcal U$、参照中心線の長さを $L^\ast$ とすると、光跡の被覆率 $c$ は次式で与えられる。

```math
c=\frac{|\mathcal U\cap[0,L^\ast]|}{L^\ast}.
```

被覆率は参照中心線の範囲に限って計算し、重複する区間は一度だけ数える。候補判定が $Y_i=1$ であり、かつ $c\ge0.5$ の場合を光跡一致とする。候補フレーム数 $`\sum_iY_i`$、参照光跡が写った候補フレーム数、光跡一致数をそれぞれ集計した。

時間の計測は1ワーカで条件ごとに3回行った。検出器内の所要時間は全ペア分の合計、CLI 全体の経過時間は RAW の読み込み、候補フレームの保存、診断と進捗の書き出しを含む。表にはそれぞれ3回の中央値を示す。実測環境は macOS（arm64）、Python 3.14.10、OpenCV 5.0.0、NumPy 2.5.5 である。

流星の出現ペアと、同じフレームを直前画像に使う次のペアは、同一事象の二つの観測として扱う。第6.3節では出現ペアだけの一致と、出現・次ペアのいずれかで一致した事象数を併記する。後者も分母は注釈した流星の本数であり、両ペアが一致した場合は1件と数える。次ペアでは同じ参照軸と許容帯を用いる。流星が写った元のフレームを候補にできたかは、引き続き出現側の指標で評価する。

## 5. 実測結果

### 5.1 同梱11ペアでの初期5方式

| 方式 | 候補 / 11 | 光跡一致 / 2 | 長い流星の被覆 | 短い流星の被覆 | 検出器内 / CLI全体 |
| --- | ---: | ---: | ---: | ---: | ---: |
| 確率的ハフ変換 | 11 | 2 | 94.8% | 63.4% | 0.087 / 6.93 s |
| 初期領域ベース | 3 | 1 | 100.0% | 0.0% | 4.22 / 11.13 s |
| DoG＋LSD | 11 | 2 | 99.9% | 84.3% | 1.43 / 8.32 s |
| ホワイトトップハット＋LSD | 11 | 2 | 78.3% | 51.1% | 3.81 / 10.92 s |
| 探索窓付きラドン | 11 | 2 | 99.8% | 79.4% | 1.31 / 8.28 s |

DoG＋LSD とラドン方式は、短い参照光跡を基準のハフ方式より広く覆った。両 LSD 方式とラドン方式が候補に選んだ11枚は、ハフ方式の候補と同じであった。初期の領域方式では候補が3枚に減った。短い流星の光跡は近傍の残差画素と同じ連結成分に入り、初回の当てはめでアスペクト比1.85、局所コントラスト10 DNとなったため、いずれの採用条件も満たさなかった。

![図2。短い流星の同じ画素に重ねた確率的ハフ変換、初期領域、DoG＋LSD、ホワイトトップハット＋LSD、ラドン、最終RANSACの軌跡](https://raw.githubusercontent.com/wiki/shin3tky/detect_meteors/images/meteor-algorithm-comparison/bundled-short-trail-detectors.png)

**図2　`_C140344.ORF` に対する各方式の出力。** 黄色は注釈の許容帯、水色はハフ変換が返した線分または各方式で採用した線分・支持区間、薄紫は初期の領域方式で棄却した軸を示す。百分率は参照光跡の被覆率である。右下には、後続の実験で用いた64成分、再推定後9 DN、符号条件75%、連続支持45 pxの結果を示す。

### 5.2 領域方式の改良と閾値依存性

同梱系列の短い光跡を含む連結成分は、画素数では86位、3指標による優先度では3位であった。RANSAC の再推定を画素数上位64成分に限ると、この成分は対象外となった。上限を128成分に広げるか、3指標で上位64成分を選ぶと再推定に進んだ。再推定後は成分内の474画素のうち183画素が軸を支持し、アスペクト比14.39、コントラスト26 DN、被覆率100%となった。

3指標で上位64成分を選び、再推定後の閾値を15 DNとすると候補は7枚になった。閾値を20 DNに上げると5枚に減少した。負の差分による選別で2本の流星の消失像を除外すると3枚になり、正の差分が75%以上という条件を加えると2枚になった。

![図3。長い流星と短い流星の実測符号付き差分。左が出現、右が消失](https://raw.githubusercontent.com/wiki/shin3tky/detect_meteors/images/meteor-algorithm-comparison/bundled-appearance-disappearance.png)

**図3　同じ流星の出現と消失に伴う差分。** 上段は `_C140338.ORF` と `_C140339.ORF`、下段は `_C140344.ORF` と `_C140345.ORF` の差分画像である。橙は正、青は負を示し、各行の左右で表示範囲をそろえた。消失像の支持区間における負の差分の割合は、上段で99.6%、下段で89.1%であった。

系列Bでは、再推定後のコントラスト閾値を20 DNにすると、淡い光跡と淡く短い光跡の2本を検出できなかった。初期実装では再推定にも初回の15 DN条件が適用されており、再推定用の設定値を15 DN未満に下げても採用条件は変わらなかった。両者の閾値を独立して設定できるようにした上で、表の条件を比較した。

| 再推定後の閾値 | Bの候補 / 35 | Bの光跡一致 / 3 | Aの候補 / 11 | Aの光跡一致 / 2 |
| --- | ---: | ---: | ---: | ---: |
| 20 DN | 27 | 1 | 2 | 2 |
| 11 DN | 30 | 2 | 6 | 2 |
| 9 DN | 31 | 3 | 9 | 2 |
| 9 DN・連続区間40 px以上 | 15 | 3 | 3 | 2 |
| 9 DN・連続区間45 px以上 | 14 | 3 | 2 | 2 |

閾値を9 DNにすると、同梱系列で流星の消失像が写った2枚が再び候補に入った。消失像に対応する軸は符号条件で棄却され、候補判定の根拠は同じ画像内の樹木付近で採用された別の3軸であった。最長連続支持区間は25.0〜35.0 pxであり、下限40 pxで3軸とも除外された。`_C140336.ORF` では42.15 pxと40.30 pxの2軸が残り、下限45 pxで除外された。系列Bでも、43.01 pxの再推定軸が残っていた `_C150315.ORF` が候補から外れた。40 pxと45 pxのいずれでも、系列A・Bの参照光跡5本の被覆率は変化しなかった。

![図4。40 pxで採用され45 pxで棄却されたC140336の2領域。直前・現在・直後RAWと軸を重ねた符号付き差分](https://raw.githubusercontent.com/wiki/shin3tky/detect_meteors/images/meteor-algorithm-comparison/c140336-refits.png)

**図4　`_C140336.ORF` の候補判定の根拠となった2本の再推定軸。** 左の3列は直前・現在・直後の RAW フレームの同じ範囲を示す。右端は符号付き差分に再推定軸を重ねたものである。行順に、正の差分の割合は77.0%と89.1%、局所コントラストは12 DNと14 DNであった。

### 5.3 最終設定による基準のハフ方式との比較

領域方式の最終設定では、3指標による優先順位を用い、再推定は64成分まで、コントラストは9 DN以上、最長連続支持区間は45 px以上とした。符号条件は第3.5節のとおりである。系列A・Bでは、同じフレームペアに対する保存済みの判定ログを照合した。系列Cでは、両方式の実行順を入れ替えながら同一の実験で計測した。

| 系列 | ハフ → 領域の候補 | 流星のある候補画像 | 光跡一致 | 検出器内 ハフ → 領域 | CLI全体 ハフ → 領域 | 時間の計測条件 |
| --- | ---: | ---: | ---: | ---: | ---: | --- |
| A　開発用 | 11 → 2 / 11 | 2 → 2 / 2 | 2 → 2 / 2 | 0.087 → 4.495 s | 6.93 → 11.220 s | 方式ごとに別の開発試行の中央値 |
| B　開発用 | 31 → 14 / 35 | 3 → 3 / 3 | 1 → 3 / 3 | 0.318 → 1.926 s | 18.879 → 20.518 s | 方式ごとに別の開発試行の中央値 |
| C　閾値決定後 | 66 → 4 / 75 | 1 → 0 / 1 | 0 → 0 / 1 | 0.688 → 31.437 s | 43.929 → 74.831 s | 同じ比較実験で実行順を入れ替え、各3回の中央値 |

系列A・Bは同じフレームペアに対する結果だが、処理時間は開発中の別々の試行から採った参考値であり、同時期に実行順を管理した方式間の時間差としては扱わない。系列Cの CLI 全体の経過時間は、3回の実行でハフ方式が43.497〜44.406秒、領域方式が74.399〜75.981秒であり、中央値の差は30.902秒であった。各方式とも3回の候補判定と検出結果は一致した。CLI 全体の経過時間には、方式によって枚数が異なる候補フレームの保存時間も含まれる。

![図5。目視注釈前に使った連続7コマのRAWと時間差分。中央のC140521に短い光跡が写る](https://raw.githubusercontent.com/wiki/shin3tky/detect_meteors/images/meteor-algorithm-comparison/c140521-raw-review.png)

**図5　後半区間の流星の目視注釈に用いた画像。** 上段は連続する7フレームの同じ範囲、下段は現在フレームから前後フレームの画素ごとの最大値を引いた画像である。両端では片側の隣接フレームを用いた。中央の `_C140521.ORF` に見える斜めの光跡を注釈した。

![図6。C140521の全画面とハフ線分504本、流星の注釈、RANSACで棄却された支持軸](https://raw.githubusercontent.com/wiki/shin3tky/detect_meteors/images/meteor-algorithm-comparison/c140521-detector-evidence.png)

**図6　`_C140521.ORF` の検出結果と診断画像。** 黄枠は拡大範囲、黄色い平行線は注釈の許容帯を表す。水色で、全体図にはハフ方式の出力線分を、拡大図には棄却された再推定軸の支持区間を示す。階調補正と平滑化は表示のために適用した。

ハフ方式は当該フレームを候補に含めた。出力した504本の線分による参照光跡の被覆率は0%であった。領域方式では、診断出力の上限を広げて確認したところ、優先順位6位の成分で再推定した軸が棄却前に参照光跡の48.6%を覆っていた。コントラスト6 DN、最長連続支持区間44.0 pxはいずれも閾値に届かず、符号の判定に進む前に棄却された。

## 6. 統計学的評価と限界

### 6.1 対応のある候補判定の比較

両方式の判定は同じフレームペアに対して得られるため、ペアごとに採否を照合した。ハフ方式のみが候補に選んだ枚数を $b_H$、領域方式のみが選んだ枚数を $b_R$、ペア数を $n$ とすると、候補率の減少幅は $(b_H-b_R)/n$ である。表は保存ログの現在・直前フレームを照合して集計した。

| 系列 | 両方候補 | ハフ方式のみ | 領域のみ | 両方非候補 | 候補率の減少幅 |
| --- | ---: | ---: | ---: | ---: | ---: |
| A | 2 | 9 | 0 | 0 | 81.8ポイント |
| B | 13 | 18 | 1 | 3 | 48.6ポイント |
| C | 4 | 62 | 0 | 9 | 82.7ポイント |

系列Aでは撮影者が確認したラベルに基づき、候補フレームのうち流星が写っていたのはハフ方式で11枚中2枚、最終設定の領域方式で2枚中2枚であった。候補率は目視確認の作業量を表す指標である。当初の軸注釈は確認済み光跡に限った。全露光のラベルに基づく適合率と再現率は6.4節に示す。また、連続するペアは同じフレームを共有し、航空機などの残差も時系列で続く。ペア間の独立性を仮定した通常の McNemar 検定は用いなかった。

系列Cの候補率差が系列内の時間変動にどの程度影響されるかを、循環ブロック・ブートストラップで調べた。ペアごとの候補判定の差を $`d_i=Y_{i,\mathrm H}-Y_{i,\mathrm R}`$ とする。ブロックの開始位置を復元抽出し、系列の末尾から先頭へ戻ることを許して、連続する $l$ ペアのブロックを作った。ブロックをつなぎ、先頭の $n$ ペアについて $d_i$ の平均を求めた。乱数シードを0とし、ブロック長ごとに20,000回再標本化した。表は得られた分布の2.5および97.5パーセンタイルを示す。定常性を仮定した系列C内の探索的評価である。[Politis・Romano (1991)][blocks]。

| ブロック長 | Cの候補率の減少幅の95%百分位範囲 |
| ---: | ---: |
| 4ペア | 72.0〜92.0ポイント |
| 8ペア | 72.0〜92.0ポイント |
| 12ペア | 72.0〜93.3ポイント |

### 6.2 光跡一致の標本数と外的妥当性

系列Cで目視注釈した1本の光跡は、両方式とも照合基準を満たさなかった。独立なベルヌーイ試行を仮定した場合、0/1に対する Clopper–Pearson の両側95%信頼区間は0〜97.5%である。同じ計算を系列Aの2/2と系列Bの3/3に適用すると、それぞれ15.8〜100%、29.2〜100%となる。系列A・Bは設定の選択に用いたため、これらの区間は少数例での推定の幅を示す参考値である。軸を注釈した流星は全系列で計6本である。系列Cは当初の設定決定に使わなかった区間だが、系列Aと撮影夜・構図を共有する。別夜・別機材・別露光条件への外的妥当性はこの比較では検証していない。撮影条件をまたいだ再現率や偽陽性率を評価するには、撮影夜単位で独立に確保し、正負のラベルを付けた検証データが必要となる。[Clopper・Pearson (1934)][cp]。

### 6.3 流星事象単位の集計

同じ11・35・75ペアを再実行した後続比較（本体コミット `e612cab`）の保存ログから、ハフ、DoG＋LSD、領域方式の最終設定を再集計した。候補判定と被覆50%以上の両方を各ペアに要求した。6事象すべてで出現ペアと次ペアを確認できた。表は「出現ペアで一致した事象数 → どちらかのペアで一致した事象数」。分子は事象ごとに一度だけ数えた。

| 系列 | ハフ | DoG＋LSD | 領域方式・最終設定 |
| --- | ---: | ---: | ---: |
| A（2事象） | 2/2 → 2/2 | 2/2 → 2/2 | 2/2 → 2/2 |
| B（3事象） | 1/3 → 1/3 | 1/3 → 1/3 | 3/3 → 3/3 |
| C（1事象） | 0/1 → 0/1 | 0/1 → 0/1 | 0/1 → 0/1 |

出現・次ペアの両方で一致した事象は、ハフで3件、DoG＋LSDで2件、領域方式で0件だった。次ペアだけで一致した事象はなかった。事象単位の集計は消失像による重複を除くためのもので、各方式が流星の写った元画像を保存できたかは第5.3節の候補画像数で確認する。[ペア別の被覆率と判定](https://raw.githubusercontent.com/wiki/shin3tky/detect_meteors/data/meteor-algorithm-comparison/event-coverage.json)。

### 6.4 全露光の目視ラベルによる再評価

撮影者がBと2024GEMINI全系列を確認し、淡い光跡の `_C140521.ORF` を含めて流星の有無を確定した。Cでハフだけが選んだ62枚は陰性61枚と陽性1枚だった。陰性の確認対象は65枚から4枚に減ったが、露光単位の再現率はハフの1/1から領域方式の0/1に下がり、光跡の被覆は両方式とも0%だった。2024GEMINI全327ペアの露光単位の再現率は、ハフが11/12、領域方式が6/12だった。A〜Cについては6方式を同じ手順で再測定した。[[混同行列、検出器内時間と再現手順|Meteor Detection Evaluation with Reviewed Labels (日本語)]]。

## 7. 考察と次の比較

### 7.1 全画面の線分積算で淡い光跡を探す

一定の信号 $a$ DN を含む $L$ 個の独立な標本を足し合わせると、信号の和は $La$、標本あたりの雑音標準偏差が $\sigma$ の場合、和の雑音標準偏差は $\sigma\sqrt L$ となる。したがって積算の信号対雑音比は $a\sqrt L/\sigma$ である。例えば各標本に5 DNの信号があり、100個が独立なら、信号対雑音比は単一標本の10倍になる。系列Cの5 DNは注釈軸に沿って計測した中央帯と側帯の**中央値の差**であり、100個の独立標本に一様な5 DNを観測したという意味ではない。実際の利得は、光跡に沿う信号の変動や雑音の相関に依存する。[Nir ほか (2018)][nir]。

現行ラドン方式は応答の総和で選んだ上位8タイルだけを探索する。淡い光跡が選外のタイルにあれば、その位置には投影を計算しない。追試では、全画面ROIを応答順位で事前に絞らず、長さを変えた有限区間を探索する高速ラドン変換（FRT）を試した。`_C140521.ORF` の被覆は100%となり、Cの75枚すべてが候補になった。必要なら点像分布関数に対応する幅で平滑化し、各線分の積算値をその雑音標準偏差で割る。探索位置・角度・長さが増えると雑音だけでも大きな最大値が出やすくなるため、正規化後の採用閾値は背景区間の最大値分布または所定の候補数に基づいて調整用データで決める。追試の検出器内時間と適合率は、[[全露光の目視ラベルによる再評価|Meteor Detection Evaluation with Reviewed Labels (日本語)]]に示す。[Nir ほか (2018)][nir]。

### 7.2 線分の探索と検証をそろえて比較する

本報告は、RANSAC再推定・符号条件・連続支持区間を加えた領域方式の最終設定と、各方式で実際に使った構成を比較した。符号と連続支持の効果は、領域方式の結果だけから他方式と比較できない。追試では候補線分を共通の座標形式で取得し、各方式固有の採否と共通の検証による採否を比較した。符号付き差分を各線分の中央帯から標本化し、同じ正負の割合、支持画素の定義、投影ビン幅、連続区間の下限で検証する。RANSACは成分点から軸を作り直す領域方式固有の段階として記録する。ハフのフレーム全体の条件を使う結果と、共通の線分検証から候補判定を作る結果も別に示す。

優先する比較対象は、同梱の短い光跡を84.3%覆ったDoG＋LSDと79.4%覆ったラドン方式である。検出器内の全11ペアの時間はそれぞれ1.43秒と1.31秒だった。検証後の候補数と光跡の一致は、[[線分の共通検証の実測|Meteor Detection Evaluation with Reviewed Labels (日本語)]]に示す。今回の結果から言えるのは、比較した設定での候補削減と光跡一致である。

### 7.3 雑音尺度で正規化した閾値と外的妥当性

9 DNや15 DNの判定閾値と、LSDの入力を8ビット化するための70 DNのクリップ上限は、今回の解析画像で使った値である。撮影条件が変われば雑音や残差の分布も変わる。まず空の局所タイルで背景残差 $r$ の中央値を引き、中央値絶対偏差（MAD）の1.4826倍を雑音標準偏差 $\widehat\sigma$ の推定値とする。1.4826は正規雑音に対する換算係数である。例えば正の画素を選ぶ場合、中央値を引いた応答が $`k\widehat\sigma`$ を超えるかで判定する。対象にする処理段階ごとに尺度を推定し、画素値やフィルタ応答の判定と、LSDの8ビット量子化のためのクリップを区別して比較する。線分の積算には、画素単位の閾値を流用せず、積算値のばらつきに対応する尺度を用いる。

雑音で割るとDNの尺度への依存を弱められる。恒星像や前景の構造、フィルタ後の相関、タイルあたりの探索数によって候補の出方は変わるため、同じ係数 $k$ で同じ候補率になるかは実測で確認する。閾値とノイズ推定手順を固定してから、撮影夜を分離し、機材・ISO・露光時間・空の明るさの異なる系列で、候補数、出現ペアの光跡一致、事象単位の一致、処理時間を評価する。

### 7.4 時間方向の背景推定と疑似光跡による評価

追試では、直前3枚の中央値背景を隣接差分と同じ露光で比較した。また、実RAWにガウス型の点像分布関数でぼかした線分を加え、長さと積算S/Nに対する回収率を測った。どちらも元の露光の目視ラベルと、線分が参照光跡を覆う割合を区別して評価した。[[中央値背景、疑似光跡の実測と図|Meteor Detection Evaluation with Reviewed Labels (日本語)]]。

## 8. 結論

同梱系列では、DoG＋LSD と探索窓を限定したラドン変換が、短い流星光跡を基準のハフ方式より広く覆った。領域方式では、再推定する成分の選び方、符号条件、最長連続支持区間の条件を組み合わせることで、開発に用いた参照光跡5本すべてへの一致を保ったまま候補数を減らした。設定を固定した後の別区間では候補を66枚から4枚に減らしたが、唯一注釈した淡い流星のフレームは候補から外れた。基準のハフ方式はそのフレームを候補に含めたものの、出力線分は流星光跡を覆わなかった。本比較が示す候補削減の効果を評価するには、光跡の一致数と、見逃しが生じた判定段階を併せて確認する必要がある。

## 付録A　素朴な実装例

以下に Python、NumPy、OpenCV を用いた説明用の実装例を示す。入力は2×2のビニングを施した、同じ形状の単一チャネル `uint16` 解析画像である。コード片は上から順に実行できる。RANSAC の点対の評価やラドン投影は処理手順を追えるように直接記述した。第5節の数値は本体の実験プラグインを使って計測した。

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

### A.2 ハフ方式の候補判定と LSD の線分判定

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

投影位置が隣り合うビンのちょうど中間にあるとき、この例は大きい方の整数ビンに割り当てる。`all_refits` では計測した全成分を再推定する。実験プラグインでは、初回の当てはめで採用した軸を保持し、棄却した成分に限り優先順位を付けて最大64成分を再推定した。符号条件は、初回と再推定のいずれで得た軸にも適用した。

### A.5 実RAWの小領域での実行例

[本体リポジトリの隣に `detect_meteors_assets` をクローンして系列Aを取得する](https://github.com/shin3tky/detect_meteors/blob/4c61810064956e5d5de3d55a7862640b436cdc99/docs/INSTALL_ja.md#サンプル-raw-画像)。本体リポジトリのルートで、系列Aの短い流星のペアから図1と同じ領域を取り出す。コードはこの領域だけを入力にして各方式を実行する。

```python
from meteor_core.image_io import load_and_bin_raw_fast

raw_dir = "../detect_meteors_assets/rawfiles/2024GEMINI_AIRCRAFT"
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

この切り出しでの実行結果は、ハフ方式が候補、LSD が DoG とホワイトトップハットで各1線分、ラドン方式が1線分、領域方式の再推定が1支持区間であった。ヒストグラム、連結成分、線分候補は切り出し境界の影響を受ける。図2および第5節の被覆率を再現するには、CLI で全画面を処理し、判定ログを用いる。

## 付録B　集計と図の再現

実験手順は本体リポジトリの `feature/2_0_1` のコミット `817c831` にある `docs/detector_comparison_2.0.1_ja.md` を参照されたい。検出器、注釈、集計スクリプトは `experiments/region_comparison` にある。系列B・Cを再現するには、`detect_meteors_assets` から `2021GEMINI` と `2024GEMINI` を取得する。ROI、フックの有無、ワーカ数、光跡の照合基準は実験記録に合わせる。

```bash
git show 817c831:docs/detector_comparison_2.0.1_ja.md
```

図1〜3を再生成するには、本体リポジトリのルートから Wiki の `scripts/render_meteor_algorithm_figures.py` を実行する。入力は RAW ディレクトリ、系列Aの注釈、出力先と6つの `pairs.jsonl` である。ログは、ハフ方式、初期の領域方式、DoG＋LSD、ホワイトトップハット＋LSD、ラドン方式、最終設定の領域方式の順に指定する。下例の `region-final` には `ransac_min_contrast=9` と `ransac_min_contiguous_support_px=45` を含む最終設定のログを置く。図4〜6には実験時の画像を収録した。図5・6は本体の `render_2024_gemini_late.py` でも再生成できる。

```bash
wiki_dir=../detect_meteors.wiki
PYTHONPATH="$PWD:$PWD/experiments/region_comparison" .venv/bin/python \
  "$wiki_dir/scripts/render_meteor_algorithm_figures.py" \
  ../detect_meteors_assets/rawfiles/2024GEMINI_AIRCRAFT experiments/region_comparison/meteor_labels.json \
  "$run_root/figures" \
  "$run_root/hough/pairs.jsonl" "$run_root/region/pairs.jsonl" \
  "$run_root/lsd_dog/pairs.jsonl" "$run_root/lsd_tophat/pairs.jsonl" \
  "$run_root/radon/pairs.jsonl" "$run_root/region-final/pairs.jsonl"
```

次のコードは各ペアの判定を照合し、第6.1節の対応表と循環ブロック・ブートストラップの百分位範囲を、実測ログから再計算する。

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

第6.3節の事象単位の集計には、コミット `e612cab` の `docs/ridge_beamlet_evaluation_2.0.1_ja.md` に従って再実行した比較ログを使う。次のコマンドは後続比較の保存先を読み、出現ペアと次ペアの候補判定・被覆率をJSONに出力する。

```bash
PYTHONPATH=experiments/region_comparison .venv/bin/python \
  ../detect_meteors.wiki/scripts/summarize_meteor_events.py "$work_dir/benchmark"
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
10. J. Matas, C. Galambos, J. Kittler (2000), “Robust Detection of Lines Using the Progressive Probabilistic Hough Transform,” *Computer Vision and Image Understanding*, 78(1), 119–137. [論文][ppht]。
11. OpenCV, [Image Filtering][ocv-filter]、[Feature Detection][ocv-hough]、[Structural Analysis and Shape Descriptors][ocv-shape]。

[ppht]: https://doi.org/10.1006/cviu.1999.0831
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
