# もしも恋愛！ 制作と投稿の手順書（RUNBOOK）

Instagram「もしも恋愛！」（mosimorenai）に投稿する、恋愛×「もしも〇〇だったら」のローポリ3Dアニメーション・ショートドラマを作る手順。
撮影素材は使わず、人物・背景・動き・字幕・音声・効果音・BGMをすべてプログラムで作る。

## フォルダ構成

- `videos/<番号>.mp4` … 投稿用の完成動画（公開URLで Instagram が読み込む）
- `posts.json` … 投稿ストック。`no`・`title`・`video`・`url`・`caption`。投稿の作業はここから順に使う
- `ideas.md` … 使用済みネタ一覧。新しいネタは重ならないようにする
- `studio/` … 制作道具一式（ここが制作のルート）
  - `engine/scene.html` … three.js の描画エンジン。`setT(秒)` でその時刻の1コマを描く
  - `engine/build.py` … `台本データ.yaml` → 音声生成（Open JTalk）→ 字幕分割 → `進行表.json` → BGM・効果音・セリフのミックス（`mix.wav`）
  - `engine/render.mjs` … 127.0.0.1 のローカルサーバー＋ヘッドレス Chrome で1コマずつ書き出し、ffmpeg で MP4（1080×1920・30fps・H.264・yuv420p・AAC）にする
  - `engine/add_post.py` … 完成動画を `posts.json` に追加する
  - `engine/verify.py`・`engine/yomi_check.py` … 数値確認と読み間違いの確認
  - `three/build/` … three.js（three.module.js と three.core.js）
  - `voices/htsvoice-tohoku-f01/` … 女性の声（CC BY 4.0。キャプションにクレジット必須）
  - `制作/<番号>_<題>/台本データ.yaml` … 各話の台本データ
- `旧ストック/` … 2026-12-12 に投稿ストックから外した旧05〜旧24（未投稿）。`旧ストック/制作/` の yaml も書式の見本として読んでよい

## 1. 準備（新しいセッションでは毎回）

```bash
sudo -n true 2>/dev/null; apt-get update -qq && apt-get install -y -qq --no-install-recommends open-jtalk open-jtalk-mecab-naist-jdic hts-voice-nitech-jp-atr503-m001
pip install --break-system-packages -q numpy scipy pyyaml pillow
which ffmpeg ffprobe google-chrome   # どれも入っているはず
ls /opt/npm-tools/node_modules/playwright >/dev/null && echo playwright-ok
```

## 2. 新しい1本の作り方

1. **番号**：`posts.json` のいちばん大きい `no` ＋1（2桁以上。例 22）。
2. **ネタ**：`ideas.md` と重ならない「もしも〇〇だったら」の恋愛ネタを1つ考える。次のジャンルが偏らないように回す：学校・青春・胸キュン／浮気・嫉妬・三角関係・修羅場／切ない恋愛・失恋／魔法・超能力・タイムリープ／AI・未来・非現実／恋愛コメディ／大逆転・どんでん返し／恋愛ホラー・ミステリー／SNS・LINE・Instagram／お金持ち・貧乏・格差。直前の数本とジャンル・結末の型（胸キュン・感動・失恋・衝撃・大逆転・笑い・ホラー・考察）をかぶらせない。
3. **台本データ**：`studio/制作/<番号>_<題>/台本データ.yaml` を書く。題のフォルダ名は文字・数字だけ（、「」？！は除く）。`studio/制作/` と `旧ストック/制作/` の yaml を見本にする（書式は下の「台本データの書式」）。
   - **70〜90秒（1分10秒以上。2026-12-23 持ち主の希望：将来の収益化のため1分以上が必要）**。30秒の話を引きのばすのではなく、場面・会話・すれ違い・小さなどんでん返しを足して、中だるみしない1本にする（目安 28〜36 行）。登場人物は基本2人（3人目・声だけのAIは可）。説明ではなく会話・表情・行動で進める。
   - 冒頭3秒で指を止める（衝撃的なセリフ・異常現象・意味深なメッセージ・修羅場の途中など）。タイトルだけの画面や長い説明から始めない。
   - セリフは若者が実際に使う自然な言葉。AIっぽい説明口調にしない。
   - 実在の人物・企業の虚偽エピソード、過度な性的表現、グロテスクな描写は入れない。
4. **ビルド**：`cd studio && python3 engine/build.py 制作/<番号>_<題>`。尺は自動で70.5〜90秒に寄せる（読み上げ速度・無言の間。`engine/build.py` の `MIN_LEN, MAX_LEN`）。ただし自動の調整にたよらず、台本の段階で 72〜85 秒くらいになる分量にする。長さが表示される。
5. **読み確認**：`python3 engine/yomi_check.py 制作/<番号>_<題>`。名前・数字・誤読しそうな語は yaml の `yomi:`（作品全体）か各セリフの `yomi:` でひらがなを指定して、ビルドし直す。
   - さらに `python3 engine/yomi_check.py --all 制作/<番号>_<題>` で**全セリフの読み（カタカナ）を1行ずつ読み通す**。漢字の続き方で読みが変わることがある（例：「好きな人いんの」→スキナジンインノ、「教えてよ。8年後」→ヨ・ワチネンゴ）。おかしい所はセリフの `yomi:` で直す（ひらがなと漢字を混ぜて区切りを変える。例：`好きなひといんの`、`教えてよ。八年後`）。
6. **プレビュー**：`node engine/render.mjs 制作/<番号>_<題> preview '[1.0, 6.0, 12.0, 18.0, 24.0, 29.0]'`（秒は尺に合わせる）。`プレビュー/` の画像を並べて自分の目で見る。下の「見直すところ」を確認し、だめならカメラや配置を直してビルドからやり直す。
7. **書き出し**：`node engine/render.mjs 制作/<番号>_<題> full ../videos/<番号>.mp4`（70〜90秒の動画で約8〜15分）。終わると `コマ一覧.jpg`（1秒ごとのコマ）と `品質チェック.json` ができる。コマ一覧を見て、もう一度「見直すところ」を確認する。
8. **数値確認**：`python3 engine/verify.py ../videos/<番号>.mp4`。1080×1920・30/1・h264・yuv420p・aac・**70〜90秒**・LUFS がおよそ -22〜-16・ピーク -0.5 dB 以下を確かめる。
9. **キャプション**：300文字以内・ハッシュタグ5個・結末をネタバレしない・Z世代に自然な文章・コメントしたくなる問いかけ。最後に必ず次の2行を入れる（間に空行）：
   ```
   ※AI生成のフィクションです（音声：tohoku-f01 CC BY 4.0 / nitech-jp-atr503-m001）

   #AIドラマ #ショートドラマ #〇〇 #もしもシリーズ #〇〇
   ```
10. **ストックに追加**：リポジトリのいちばん上で `python3 studio/engine/add_post.py <番号> "<題>" caption.txt`。`ideas.md` に1行足す。
11. **commit と push**：`videos/<番号>.mp4`・`posts.json`・`ideas.md`・`studio/制作/<番号>_<題>/台本データ.yaml`（と `進行表.json`）を commit して main に push。ぶつかったら pull --rebase してからやり直す。

## シリーズの決まり（05 から）

フォロワーにつなげるため、05 からは「続編でつながるシリーズ」にする。投稿は番号順で、2026-12-13 からは毎日 **朝6時と夜19時の1日2本**（12/12 は19時の05番だけ）。

- **投稿される時刻は番号で決まる**：06 以上の**偶数番号は朝6時**、**奇数番号は夜19時**に投稿される（06=12/13朝、07=12/13夜、08=12/14朝…）。
  - **例外（2026-12-16 持ち主の希望）：12/22 夜と 12/26 朝は投稿を休む。** そのため **25〜30番だけは時刻が逆**になる：25=12/23朝、26=12/23夜、27=12/24朝、28=12/24夜、29=12/25朝、30=12/25夜。31番（12/26夜）からは、また**奇数＝夜19時・偶数＝朝6時**にもどる（31=12/26夜、32=12/27朝、33=12/27夜…）。
  - 投稿の番号の出し方：日数 = 今日 − 2026-12-12、枠 = 朝0・夜1、基本の番号 = 日数×2＋枠＋4。12/22朝まではそのまま、12/22夜は休み、12/23朝〜12/25夜は「基本の番号−1」、12/26朝は休み、12/26夜からは「基本の番号−2」。

- **2話セット（前編→後編）が基本**。前編と後編は続けた番号にして、次の投稿で後編が出るようにする。人気が出たシリーズは3話以上にしてよい。
- **1話ずつでも楽しめる**こと。各話の冒頭3秒で指を止める決まりはそのまま。後編は最初の数秒で前回の状況が分かるようにする（`caption` テロップで「前回：〜」など短く）。
- **後編には、前回の軽いふり返りを入れる**（2026-12-23 持ち主の希望）。冒頭3秒のインパクトのあと、5〜10秒ほどで前編の大事な場面（設定・いちばん気になった一言・頭の上の表示など）を短くふり返る（`tint: sepia` や `caption: 前回` などで回想と分かるように）。ふり返りは長くしすぎず、すぐ今の続きにもどる。
- **前編の終わりと後編の始まりをつなげる**：後編の最初のセリフは、前編の最後のセリフ・状況（誰が何を言った直後か、表情・動作・立ち位置）の**すぐ続き**にする。前編の途中の話題に戻らない。後編を書く前に前編の yaml の最後の数行を読み、後編の1行目がその返事になっているか確かめる。
- **前編（つづく回）の終わり**：いちばん気になる所で切る（新しい事実・問いかけ・カウントダウンなど）。最後に `card`（例：`つづく`）を出す。結末はぜったいに前編で見せない。
- **後編（完結回）の終わり**：ちゃんと結末を見せる。次のシリーズへの小さな予告はなくてよい。
- **題**：`もしも〇〇だったら` の形のまま。後編は題の終わりに「（後編）」「第2話」などを付けて、画面上のタイトル（2行目）にも入れる。
- **キャプション**：前編（つづく回）には、次の投稿の時刻を書いた1行を入れる。前編が**夜19時に投稿される回なら「続きは明日の朝6時に投稿🔔 フォローして待っててね」**、**朝6時に投稿される回なら「続きは今夜19時に投稿🔔 フォローして待っててね」**（ふつうは奇数＝夜・偶数＝朝。**25・27・29番の前編は朝6時に投稿されるので「続きは今夜19時に投稿」**）。後編は1行目近くに「〇〇の後編」と書き、「前編はプロフィールから見てね」を入れる。どちらも300文字以内・ハッシュタグ5個・最後の2行（AI表記とハッシュタグ）の決まりはそのまま。ハッシュタグの1つはシリーズ名（例：#月額制の恋人）にしてよい。
- **同じシリーズ**では人物の見た目（髪・服・色）と名前を変えない。前の話の yaml の `chars` をそのまま写す。
- **ideas.md** の「シリーズ」の列に「シリーズ名 第N話（つづく/完結）」を書く。
- **1回の作業は4本（2シリーズ＝前編→後編を2組）で、必ず後編（完結回）で終える**（2026-12-12 持ち主の希望）。前編だけ作って終えない。番号は前編→後編を続けた番号にする。
  - 前編を作ったあと後編が作れないときは、別の話を作らずに後編を作り直す。どうしても後編ができないときは、その前編もストックに追加しない（commit しない）で止め、持ち主に知らせる。
  - 時間や問題で4本そろわないときは、2本（1シリーズ）で止めてよい。3本目（2つ目の前編）だけで終えることはしない。
  - 万一、ideas.md に「つづく」のまま後編が無いシリーズが残っていたら、次の作業では**まず後編から**作る。前編のすぐ次の番号は、必ずその後編にする（あいだに別の話を入れない）。
- 直前のシリーズとジャンル・結末の型・背景をかぶらせない（シリーズの中では同じ背景でよい）。

## 季節ネタ（クリスマス）— 2026-12-16 持ち主の希望

- **12/23・12/24・12/25 に投稿される動画は、クリスマスに関係したネタにする。** 12/22 夜と 12/26 朝は投稿を休むので、**25〜30番の3シリーズ**がちょうど3日に入る（前編が朝6時、後編が同じ日の夜19時）。
  - 25・26 … 12/23 朝6時 → 12/23 夜19時
  - 27・28 … 12/24 朝6時 → 12/24 夜19時（クリスマスイブ）
  - 29・30 … 12/25 朝6時 → 12/25 夜19時（クリスマス当日）
  - 31番（12/26 夜）からは、ふつうのネタにもどす。
- **持ち主が決めたクリスマスの3シリーズ（2026-12-16）。この内容で作る：**
  1. 25・26（12/23）「もしも好きな人の"イブの予定"が頭の上に見えたら」… 夕方の教室・学校・青春・胸キュン。1秒目に彼の頭の上「12/24：告白する（相手：？？？）」→前編は「相手：み…」でつづく（私も友だちも「み」で始まる名前）→後編は相手が私。彼が文字に気づく前に自分の言葉で「イブ、空けといて」→表示が「予定：確定」で終わる。問いかけ「誘われたい→💌 自分から誘う→🙋」。（2026-12-16 作成ずみ）
  2. 27・28（12/24）「もしもイルミネーションが、彼の"会いたい"の数だけ光ったら」… 夜の街（雪）・切ない→大逆転・胸キュン。1秒目、待ち合わせの街じゅうのイルミネーションが消えている「…うそ。会いたい度、0？」→前編は彼が「今日、大事な話がある」と言うと残りの光もふっと消える（別れ話…？）でつづく→後編は、消えていたのは緊張で頭が真っ白だったから。「来年のイブも、その次も、一緒にいたい」で街じゅうが一気に光る。問いかけ「イブは会う派→🎄 当日派→🎅」。（2026-12-16 作成ずみ）
  3. 29・30（12/25）「もしもプレゼントの箱に、相手のリアクションが先に出たら」… 彼の部屋のふたりだけのクリスマス会・恋愛コメディ→胸キュン。1秒目、手編みマフラーの箱に「彼のリアクション：『…重っ』」→「待って待って、渡せない！」→前編は隠そうとしたら表示が「彼のリアクション：泣く」に変わってつづく→後編は、好きな人から初めてもらったプレゼントだったから泣いた。マフラーをふたりで一緒に巻いてキュンのまま終わる。問いかけ「手作りのプレゼント、うれしい→🧣 ちょっと重い→😅」。（2026-12-16 作成ずみ）
- 25・27・29番（前編）のキャプションは「続きは今夜19時に投稿🔔 フォローして待っててね」にする。動画の中に次の投稿時刻を入れるときも「今夜19時」にする。
- クリスマスのネタどうしでも、ジャンル・結末の型・背景は前のシリーズとかぶらせない（例：イルミネーションの夜の街、雪の駅、部屋でのクリスマス会、バイト先のケーキ売り場、プレゼント交換、イブの予定、サンタ など）。雪は `particles: snow` で出せる。
- 「もしも〇〇だったら」の形と、分析ノートの「次のネタ作りで活かすこと」（1秒目に不思議を見せる・身近な願い・キュンのまま終える など）はそのまま守る。
- 既存のクリスマスソングの歌詞やメロディ、実在のキャラクター・お店・ブランドは使わない（サンタやトナカイなど、ふつうの言葉はよい）。
- キャプションのハッシュタグ1つを #クリスマス などにしてよい。ideas.md のジャンル列に「クリスマス」と書く。

## 見直すところ（プレビューとコマ一覧で毎回）

- 冒頭3秒にインパクトがあるか。最後のオチが伝わるか。
- 字幕・タイトル・カードがはみ出していない／重なっていない。字幕は1行12文字・最大2行。
- 手前の物（木・柱・長椅子・棚・ソファの背もたれ・通行人・傘）が人物を隠していない。
  - `ots`（肩越し）と `back`（背後から）は物にふさがれやすい。ふさがれたら `close` や `two` に替える。
  - 室内の `wide` や `drone` は壁にぶつかりやすい。
- 人物の顔が暗くない。外見が途中で変わらない。表情とセリフが合っている。
- 何もない空間が広がっていない（背景セットは小物入り）。
- 空中に出す文字（`words`）が顔にかからない。人物の頭上に出すときは `above: true`。

## 台本データの書式（yaml）

```yaml
id: '22'
title: [もしも〇〇の, △△だったら]     # 画面上部のタイトル。2行、各14文字くらいまで
genre: 学校・青春・胸キュン × 超能力
mood: kyun        # BGM: kyun / sad / tense / horror / comedy / sf / mystery / warm / stop
set: classroom:time=sunset   # 背景（下の一覧）。:key=value で変種
yomi: {蒼: あお}             # 読み替え（作品全体）
chars:
  hiyori: {name: 白石ひより, sex: F, age: 17, h: 1.52, build: petite, hair: bob, hc: '#1e1612', skin: '#f6d6c2',
           top: {c: '#1f2b4d', len: hip, open: true, in: '#ffffff'}, bottom: {t: skirt, c: '#6d717c'},
           shoes: '#f2f2f2', socks: '#1f2b4d', acc: ['ribbon #c62835'], eyes: big, face: [],
           persona: 性格, rel: 関係性, voice: {base: f, fm: 1.0, r: 1.12}, pos: [-0.5, -1.4]}
beats:            # 1行＝1場面。セリフ（s,t）か、映像だけ（d: 秒）
- {d: 1.0, cam: close hiyori, hiyori: normal lookdown, ao: hide, sfx: [door], fx: [{float: hiyori, h: 0.12, keep: true}]}
- {s: hiyori, t: うそ、また…！, e: surprise, hiyori: surprise backstep, cam: zoom hiyori, sfx: [boing_up]}
tail: 0.1         # 最後のセリフの後の余韻（秒）。基本 0.1、結末に必要なら長くして memo に理由
```

- **人物**：`sex` F/M、`h` 身長(m)、`build` petite/slim/normal/sturdy、`hair` short/center/mush/messy/undercut/bald/bob/long/ponytail/halfup/wolf/curly/bun、`hc` 髪色、`top.c` 上着の色、`top.len` hip/knee、`top.open`（前開き・`in` は中の色）、`top.hood`、`top.short`（半袖）、`top.t: dress`、`bottom.t` skirt/longskirt/pants、`acc` ribbon/tie/glasses/scarf/necklace/earrings/ring/bandage/cap/headphones/apron/umbrella（後ろに色）、`eyes` big/tare/tsuri、`face` stubble/mole/freckles、`alts`（別衣装 `{名前: {top, bottom, hat: kabuto/tiara/crown/witch/veil}}`）、`shadowOnly: true`（影だけの存在）、`voice.base` f（女性・4感情）/ m（男性）、`fm` 声の高さ（半音）、`r` 速さ、`a` 声質、`pos` [x, z, 高さ]。ソファに座る人は高さ 0.08。
- **場面の人物指定**（`<id>: "表情 動作 …"`、指定は次に変えるまで続く）
  - 表情：normal smile shy surprise angry jealous sad confused fear relief smug cry smilecry blank closed
  - 動作：idle talk phone sitphone phoneshow wave backstep lookdown holdhand holdhandL hug cry wipe float kneel offer point reach touch arms tilt lookaway sit sittalk shrug facepalm jump cheer bow hunch fear turnback umbrella grab lie flail clap broom（移動は `pos` を変えると自動で歩く。`run` で走る）
  - そのほか：`hide`/`show`、`look:<id>`/`look:cam`、`prop:phone|umbrella|box|broom|flower|ticket|ringbox|cup|wand|none`、`face:<角度>`（体の向き、0=手前）、`neck:<角度>`、`warp`（瞬間移動）、`frozen`/`unfrozen`（時間停止中に固まる）
- **セリフ**：`s` 話者、`t` セリフ（音声と字幕）、`sub` 字幕だけ変える、`yomi` 読み、`e` 声の感情（表情と同じ名前）、`v: {fm, r, g}` 声の微調整、`hl: [語]` 黄色にする重要語、`red: true` 衝撃のセリフ（赤・拡大）、`pre` 前の間、`gap` 後の間（基本0.1）。
- **カメラ** `cam`：`two [id id]`（2人）／`close id`（寄り）／`face id`（顔のアップ）／`zoom id`（急なズーム）／`slow id`（ゆっくり寄る）／`ots A B`（Aの肩越しにB）／`pov A B`（主観）／`full id`／`back id`／`wide`／`orbit`（回り込み）／`drone`（引いていく）／`top id`（真上）／`low id`（あおり）／`at x y z lx ly lz`（位置指定）。付け足し：`shake`（揺れ）、`dutch`、`headroom`（頭上に余白）、`yaw=角度`（向きを回す。座席に前を向いて座る教室などは `yaw=180`）。
- **特殊演出** `fx`（`keep: true` で続ける、`{stop: 種類, who: id}` で止める、`at` 開始秒、`dur` 長さ）：float(h) scale(s) fade(op) handfade(op) glow(i,color) outfit(alt) age(a) / holo（頭上の表示。text・count・zeroScene・x,y）/ card（6文字以内の強調カード）/ caption（タイトル下のテロップ帯）/ words（空中の文字。who・above・parts・fall・pos）/ wordrain（文字の雨。texts・pair）/ phone（スマホ画面。kind: chat/photos/live/screen）/ notify（通知）/ particles（hearts petals sparkle gold code paper confetti dark snow rain）/ magic / tint（mono sepia dark cold warm bright red）/ flash / glitch / vignette / fadeout / lightning / timestop / wire / train / prop（name・show）/ notitle / fiction。
- **効果音** `sfx`（`名前@秒`）：pop whoosh float boing_up boing_down bonk notify ping heartbeat thump shutter glitch crack click boom sparkle scratch tick beep whiteout rain wind door step steps magic thunder buzz chime cheer kira stinger gasp train kiss swing coin drop fall paper freeze resume laugh。
- **背景** `set`：classroom（time=day/sunset, noFront）・apartment（variant=couple/boy/future, noodles）・bedroom（time=day/night）・campus・riverbank・station（雨の夜）・park（夕方）・wedding・street（夕方。shadows: true で長い影）・cafe（time=day/night）・schoolyard（桜）・office（未来の窓口）・platform（駅のホーム）・city（夜の街）・conbini・rooftop・amusement（夜の遊園地）・train。同じ背景を続けて使わない。
- 画面右下・下部は Instagram のボタンで隠れるので、エンジン側で字幕・タイトルの位置は安全な範囲に固定してある（字幕は下から1/3付近、タイトルは上から250px以下）。最後の約2秒に「※この物語はフィクションです」が自動で出る。

## 守ること

- 毎回、Instagram の AI 生成ラベル（is_ai_generated=true）を付ける。キャプションにも AI 生成のフィクションであることを書く。
- 既存の楽曲・実在の人物の顔や声・他社のキャラクターは使わない（BGM・効果音はすべてプログラム生成）。
- 再生回数やバズを保証する言い方はしない。
