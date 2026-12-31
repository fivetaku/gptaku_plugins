[English](README.md) | [한국어](README.ko.md) | [中文](README.zh.md) | 日本語 | [Español](README.es.md)

<div align="center">

# GPTaku Plugins

**やりたいことを説明するのはもう終わり — Claude Code に丸ごとやらせましょう。**

ブロックされたサイトを突破し、あらゆる URL からデザインシステムを抜き取り、
コードをレビューし、ざっくりしたアイデアを PRD に変える — それを全部 Claude Code の中でやる 24 個のプラグインです。

<p>
  <a href="#-全プラグイン一覧カテゴリ別"><img src="https://img.shields.io/badge/plugins-24-6E56CF" alt="24個のプラグイン"></a>
  <a href="https://docs.anthropic.com/en/docs/claude-code"><img src="https://img.shields.io/badge/platform-Claude_Code-D97757?logo=claude" alt="Claude Code"></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-MIT-3FB950" alt="MIT"></a>
  <a href="https://github.com/fivetaku/insane-search/stargazers"><img src="https://img.shields.io/github/stars/fivetaku/insane-search?style=flat&color=F0B72F" alt="stars"></a>
</p>

<!-- Purpose-first hero banner with light/dark theme support -->
<picture>
  <source media="(prefers-color-scheme: dark)" srcset="assets/hero-purpose-wallbreak-codex.png">
  <source media="(prefers-color-scheme: light)" srcset="assets/hero-purpose-wallbreak-codex.png">
  <img src="assets/hero-purpose-wallbreak-codex.png" width="980" alt="プラグインのドリルが Claude Code と Codex の限界を突き破る GPTaku Plugins のシネマティックなヒーローバナー">
</picture>

<sub><a href="#-インストール">インストール</a> · <a href="#-まずはここから--insane-シリーズ">まずはここから</a> · <a href="#-全プラグイン一覧カテゴリ別">全プラグイン</a> · <a href="#-信頼性とセットアップ">信頼性</a></sub>

</div>

---

## ⚡ インストール

Claude Code の中で次のコマンドを実行します。

```bash
# 1) Add the marketplace once
/plugin marketplace add https://github.com/fivetaku/gptaku_plugins.git

# 2) Start with the lowest-friction flagship
/plugin install insane-search@gptaku-plugins

# 3) Apply without restarting the whole app
/reload-plugins
```

**自動アップデートを有効に:** サードパーティのマーケットプレイスは既定で自動更新がオフです — `/plugin` → **Marketplaces** → `gptaku-plugins` → **Turn on auto-update** で一度だけオンにしてください。（手動: `/plugin marketplace update gptaku-plugins`）

**Codex を使っていますか?** 同じプラグインがこのリポジトリからそのまま入ります。ターミナルで次を実行し、Codex のセッションを新しく開いてください。

```bash
codex plugin marketplace add https://github.com/fivetaku/gptaku_plugins.git
codex plugin add insane-search@gptaku-plugins
```

後からの更新は `codex plugin marketplace upgrade gptaku-plugins`。Claude Code 専用の機能はいくつか Codex で動きが変わります — たとえば playmaker はサイドパネルの代わりに Web ボードを開きます。Bungee は Claude Code 専用のため、Codex マーケットには含まれません。

**はじめてですか? まずは `insane-search` から入れてください。** ほとんどのプラグインは起動中の Claude Code セッションさえあれば動きます — 一部だけ外部サービスへの接続が必要です（[信頼性とセットアップ](#-信頼性とセットアップ)を参照）。

---

## 🔥 まずはここから — insane-* シリーズ

> 旗艦の 4 本。ほかのすべてが行き詰まる壁を、こいつらは突き破ります。

### 🔎 insane-search · <a href="https://github.com/fivetaku/insane-search/stargazers"><img src="https://img.shields.io/github/stars/fivetaku/insane-search?style=flat&color=F0B72F" alt="stars"></a>
**Claude Code がブロックされたページを読めないとき、こいつはとにかく中に入ります。**
WAF、403、CAPTCHA、ログイン壁にぶつかった? パブリック API リーダー、シンジケーションゲートウェイ、TLS なりすまし、本物のヘッドレスブラウザへと段階的にエスカレートし、どれかが通るまで順に試します。API キーは不要です。

```bash
/plugin install insane-search@gptaku-plugins
```
> **試してみる:** *「Reddit で Claude Code について話されていることを探して、上位スレッドを要約して。」*

### 🎨 insane-design
**どんなサイトからでもデザインシステムを抜き取ります。コマンド 1 つで。**
本物の CSS を読み込み、肝心なものを引き出します — 色、タイポグラフィ、スペーシング、角丸、シャドウ、フォント。出てくるのはきれいなトークンセット、`design.md` の仕様書、そしてクリックでコピーできる HTML レポートです。

```bash
/plugin install insane-design@gptaku-plugins
```
> **試してみる:** *「https://stripe.com からデザインシステムを抽出して」*

### 🧠 insane-review
**GPT-5.5 Pro には API がありません。それでもこのプラグインは Claude Code の中から使います。**
関係するコードを `repomix` でパッケージングし、ログイン済みの ChatGPT Pro ウェブセッションを通して走らせ、行単位のレビューを持ち帰ります。

```bash
/plugin install insane-review@gptaku-plugins
```
> **試してみる:** *「src/auth の認証フローを GPT-5.5 Pro にレビューさせて。」*

### 📚 insane-research
**質問を 1 つ放り込む。出てくるのは引用付きのマルチエージェント・リサーチレポート。**
7 フェーズのパイプライン — 質問のスコープを定め、専門のリサーチエージェントを立ち上げ、すべてのソースを採点・クロスチェックし、構造化された Markdown レポートにまとめ上げます。

```bash
/plugin install insane-research@gptaku-plugins
```
> **試してみる:** *「2026 年の RAG 向けベストなベクトルデータベースを、引用付きで調べて。」*

---

## 🧭 ぶつかった壁で選ぶ

<div align="center">
  <img src="assets/flow-transform.png" width="980" alt="Claude Code の壁を GPTaku Plugins 経由でルーティングし、ロック解除されたウェブ、プロのレビュー、AI 対応 PRD、軽量コンテキスト、エージェントチームへと変換する Before-After マップ">
</div>

<table width="100%">
<tr>
  <td><strong>Claude Code が行き詰まるのは…</strong></td>
  <td width="25%"><strong>これを入れる</strong></td>
</tr>
<tr>
  <td>ブロックされた公開ページ、空っぽの HTML、プラットフォーム固有のウェブコンテンツ</td>
  <td><code>insane-search</code></td>
</tr>
<tr>
  <td>もう 1 つの強力なモデルが必要なコードレビュー</td>
  <td><code>insane-review</code></td>
</tr>
<tr>
  <td>正確に再利用したいウェブサイトのスタイル</td>
  <td><code>insane-design</code></td>
</tr>
<tr>
  <td>引用が必要な広範なリサーチ課題</td>
  <td><code>insane-research</code></td>
</tr>
<tr>
  <td>製品仕様のない、ぼんやりしたアプリのアイデア</td>
  <td><code>show-me-the-prd</code></td>
</tr>
<tr>
  <td>検証済みの <code>/goal</code> 実行契約が必要な PRD</td>
  <td><code>goaljaby</code></td>
</tr>
<tr>
  <td>アイデアや PRD を検証・改善まで完成するまで回し切りたいとき</td>
  <td><code>insane-loop</code></td>
</tr>
<tr>
  <td>一日中人が選んでいる仕事を Jev に任せたい</td>
  <td><code>golla-jev</code></td>
</tr>
<tr>
  <td>Claude Code・Codex・Paseo に散らばった AI コーディングセッションを Ovis や Herdr に集めてそのまま続けたいとき</td>
  <td><code>herdin</code></td>
</tr>
<tr>
  <td>Pickle アシスタントに任せる仕事を、条件の整理から結果の確認まで Claude Code で済ませたいとき</td>
  <td><code>oheasy</code></td>
</tr>
<tr>
  <td>Mac の公式 Skydive アプリに作業を任せ、受け付けられたかまで Claude Code で確認したいとき</td>
  <td><code>bungee</code></td>
</tr>
<tr>
  <td>複数のワーカーに分割すべき大規模なビルド</td>
  <td><code>pumasi</code> または <code>kkirikkiri</code></td>
</tr>
<tr>
  <td>売れる商品詳細ページ（画像カットシート）が必要な商品</td>
  <td><code>sangse</code></td>
</tr>
<tr>
  <td>スクリーンショット、長いログ、コピーしたリファレンス</td>
  <td><code>dd</code></td>
</tr>
<tr>
  <td>公式ドキュメントが必要なライブラリ/API の疑問</td>
  <td><code>docs-guide</code></td>
</tr>
<tr>
  <td>Gmail、カレンダー、ドライブ、ドキュメント、スプレッドシート、スライド、チャット、ToDo、Meet</td>
  <td><code>nopal</code></td>
</tr>
<tr>
  <td>GitHub が外国語みたいに感じる</td>
  <td><code>git-teacher</code></td>
</tr>
<tr>
  <td>Claude Code との付き合い方そのものを良くしたい</td>
  <td><code>vibe-sunsang</code></td>
</tr>
<tr>
  <td>自分だけのプラグイン/スキル/エージェントを作りたい</td>
  <td><code>skillers-suda</code></td>
</tr>
</table>

---

## 🔒 信頼性とセットアップ

ほとんどのプラグインは起動中の Claude Code セッションさえあれば動きます — **追加の API キーは不要です。** 外部サービスに接続する数少ない例外は、最初からその旨をはっきり示しています。

<table width="100%">
<tr>
  <td width="25%"><strong>Google Workspace OAuth</strong></td>
  <td><code>nopal</code>（Google アカウントと、<code>gws</code> CLI を通じた一度きりのログイン検証が必要）</td>
</tr>
<tr>
  <td width="25%"><strong>ログイン済みブラウザセッション</strong></td>
  <td><code>insane-review</code>（ログイン状態でアクティブな ChatGPT Plus/Pro のウェブセッションが必要。API キーは不要）</td>
</tr>
<tr>
  <td width="25%"><strong>外部 CLI</strong></td>
  <td><code>pumasi</code>（ホストシステムに Codex CLI がインストールされている必要あり）</td>
</tr>
<tr>
  <td width="25%"><strong>TypeSafe API キー</strong></td>
  <td><code>golla-jev</code>（設計した Jev の質問や同梱ベンチマークを実際に動かすときだけ。設計案だけならキー不要）</td>
</tr>
<tr>
  <td width="25%"><strong>Pickle アカウントのログイン</strong></td>
  <td><code>oheasy</code>（Kakao または SMS ログイン、ブラウザでクリックするだけ。非公式連携のため Pickle の規約に注意）</td>
</tr>
<tr>
  <td width="25%"><strong>公式 Skydive アプリ（macOS）</strong></td>
  <td><code>bungee</code>（Mac に公式 Skydive アプリのインストールが必要。Claude Code 専用）</td>
</tr>
</table>

すべてのプラグインはオープンソースです。各サブモジュールの README に、正確なコマンドの境界、スキル、依存関係が記載されています。

---

## 📦 全プラグイン一覧（カテゴリ別）

### 🔎 リサーチ & ウェブ
<table width="100%">
<tr>
  <td width="25%"><strong><a href="https://github.com/fivetaku/insane-search">insane-search</a></strong></td>
  <td>ブロックされたウェブサイトを自動突破 — WAF/403/CAPTCHA、API キー不要。</td>
</tr>
<tr>
  <td width="25%"><strong><a href="https://github.com/fivetaku/insane-research">insane-research</a></strong></td>
  <td>マルチエージェントによる深掘りリサーチ — ソース三角測量・引用裏付き。</td>
</tr>
<tr>
  <td width="25%"><strong><a href="https://github.com/fivetaku/docs-guide">docs-guide</a></strong></td>
  <td>公式ドキュメントに根ざした回答 — llms.txt + 68 ライブラリ。</td>
</tr>
</table>

### 🎨 デザイン & 品質
<table width="100%">
<tr>
  <td width="25%"><strong><a href="https://github.com/fivetaku/insane-design">insane-design</a></strong></td>
  <td>どんな URL でも → デザイントークン + <code>design.md</code> + インタラクティブな HTML レポート。</td>
</tr>
<tr>
  <td width="25%"><strong><a href="https://github.com/fivetaku/insane-review">insane-review</a></strong></td>
  <td>Claude Code の中から GPT-5.5 Pro でコードレビュー（API 不要）。</td>
</tr>
</table>

### 🚀 計画 & 出荷
<table width="100%">
<tr>
  <td width="25%"><strong><a href="https://github.com/fivetaku/show-me-the-prd">show-me-the-prd</a></strong></td>
  <td>一文 → 4 つの設計ドキュメント（PRD、データモデル、フェーズ、プロジェクト仕様）。</td>
</tr>
<tr>
  <td width="25%"><strong><a href="https://github.com/fivetaku/goaljaby">goaljaby</a></strong></td>
  <td>PRD → レビュー済みの <code>/goal</code> ワークフロー実行契約。</td>
</tr>
<tr>
  <td width="25%"><strong><a href="https://github.com/fivetaku/golla-jev">golla-jev</a></strong></td>
  <td>業務の中の「選ぶ瞬間」を見つけて Jev（TypeSafe System One）のワークフローに設計 — 質問 JSON・文書プレビュー・テスト計画（<code>/golla-jev</code>）。</td>
</tr>
<tr>
  <td width="25%"><strong><a href="https://github.com/fivetaku/playmaker">playmaker</a></strong></td>
  <td>goaljaby のゴール進行ボード — いま答えてほしいことと、どこまで進んだかをやさしい言葉で先に表示し、答えを押すとそのままセッションに届く。待機・進行中・完了の作業ボードは隣のタブ(Paseo と Codex はウェブボード)。</td>
</tr>
<tr>
  <td width="25%"><strong><a href="https://github.com/fivetaku/insane-loop">insane-loop</a></strong></td>
  <td>アイデア → PRD → ゴール → 検証 → 改善を、文書の完成基準(DoD)を満たすまでゴールの中で回し続けるループ。行き詰まったら止まらずにアプローチを変える (<code>/insane-loop</code>)。</td>
</tr>
<tr>
  <td width="25%"><strong><a href="https://github.com/fivetaku/pumasi">pumasi</a></strong></td>
  <td>Claude Code を PM に、Codex CLI を並列の開発チームに。</td>
</tr>
<tr>
  <td width="25%"><strong><a href="https://github.com/fivetaku/kkirikkiri">kkirikkiri</a></strong></td>
  <td>一文から AI エージェントチームを組み上げる。</td>
</tr>
</table>

### 🌱 学んで、もっと上手に作る
<table width="100%">
<tr>
  <td width="25%"><strong><a href="https://github.com/fivetaku/git-teacher">git-teacher</a></strong></td>
  <td>クラウドサービスのたとえで Git/GitHub をオンボーディング。</td>
</tr>
<tr>
  <td width="25%"><strong><a href="https://github.com/fivetaku/vibe-sunsang">vibe-sunsang</a></strong></td>
  <td>AI メンター — 会話分析 + 成長レポート。</td>
</tr>
<tr>
  <td width="25%"><strong><a href="https://github.com/fivetaku/skillers-suda">skillers-suda</a></strong></td>
  <td>4 人の専門エージェントがあなたのアイデアを議論し、動くスキルに仕上げる。</td>
</tr>
</table>

### ⚙️ ワークスペース
<table width="100%">
<tr>
  <td width="25%"><strong><a href="https://github.com/fivetaku/nopal">nopal</a></strong></td>
  <td>Google Workspace のオーケストレーション — 9 サービス。</td>
</tr>
<tr>
  <td width="25%"><strong><a href="https://github.com/fivetaku/dd">dd</a></strong></td>
  <td>クリップボードのテキスト/画像を Claude Code に放り込む（<code>/dd</code>、<code>/ㅇㅇ</code>）。</td>
</tr>
<tr>
  <td width="25%"><strong><a href="https://github.com/fivetaku/gaseo">gaseo</a></strong></td>
  <td>いま話している Claude Code セッションを Paseo へ送る (<code>/gaseo</code>).</td>
</tr>
<tr>
  <td width="25%"><strong><a href="https://github.com/fivetaku/herdin">herdin</a></strong></td>
  <td>Claude Code・Codex・Paseo・OMO・Grok・agy のセッションを Ovis アプリ・Herdr アプリ・herdr に移して同じ会話を再開する — いまのセッション1つ、またはまとめて選んで（<code>/herdin</code>）。</td>
</tr>
<tr>
  <td width="25%"><strong><a href="https://github.com/fivetaku/oheasy">oheasy</a></strong></td>
  <td>Oheasy — 足りない条件を Claude が短くヒアリングして Pickle アシスタントに依頼し、返信と確認リクエストをメッセンジャー風パネルに表示（<code>/oheasy</code>）。</td>
</tr>
<tr>
  <td width="25%"><strong><a href="https://github.com/fivetaku/bungee">bungee</a></strong></td>
  <td>Bungee — Claude がガイドをまとめ、Bungee CLI で macOS の公式 Skydive アプリに作業を任せ、受け付けられたかを確認（<code>/bungee</code>）。Claude Code 専用。</td>
</tr>
<tr>
  <td width="25%"><strong><a href="https://github.com/fivetaku/tikeytaka">tikeytaka</a></strong></td>
  <td>散らばった .env の API キーを暗号化クラウドボルトに統合 — 登録・配線・死活検証まで会話で完結。</td>
</tr>
<tr>
  <td width="25%"><strong><a href="https://github.com/fivetaku/ddiring">ddiring</a></strong></td>
  <td>マルチセッション完了通知 — どのフォルダ・どのターミナル・何の作業かを 1 つの通知で表示、クリックでそのアプリへジャンプ。</td>
</tr>
<tr>
  <td width="25%"><strong><a href="https://github.com/fivetaku/sangse">sangse</a></strong></td>
  <td>商品情報から検証済みの画像カットシート型商品詳細ページを生成（Kurly・Coupang・スマートストア形式）。コンプライアンスフィルター + 3 段ゲート QA（<code>/sangse</code>）。</td>
</tr>
</table>

---

## 動作要件

- マーケットプレイスは **[Claude Code](https://docs.anthropic.com/en/docs/claude-code)** 向けです。Pumasi は別途 [OMO などからの直接 Node 実行](plugins/pumasi/docs/host-workers.md)に対応しますが、プラグイン形式の移植ではありません。
- OS とターミナルの対応範囲はプラグインごとに異なるため、インストール前に各 README を確認してください。**ddiring** の通知は macOS と実験的な Windows Git Bash に対応し、Linux/WSL の通知には対応していません。
- 一部のプラグインは、必要に応じてオプションの CLI ツール（`gh`、`yt-dlp`、Playwright MCP）を自動でインストールします。

## なぜ GPTaku?

各プラグインは、AI でものづくりを学ぶ過程でぶつかる、ある特定の壁を 1 つずつ取り除きます — ブロックされたページ、真っ白な PRD、リバースエンジニアできないデザイン。韓国語ファースト、バイリンガルで出荷、組み合わせ自在、サインアップのループもなし。

## ライセンス

MIT

---

<div align="center">

**壁を 1 つずつ越えて、AI ネイティブになろう。**

</div>
