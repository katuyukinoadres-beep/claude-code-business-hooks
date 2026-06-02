# Claude Code Business Hooks

Claude Code を業務で使う際に、AI エージェントの「つまづきポイント」を防ぐ Hook 集です。

非エンジニアの著者が半年運用して辿り着いた、最初に入れるべき 3つの Hook を提供します。

## 📦 含まれる Hook

| Hook | 役割 | 発火タイミング |
|---|---|---|
| `check_existing_skills.py` | スキル/スクリプトの重複作成を警告 | PreToolUse (Write/Edit) |
| `check_no_unapproved_email_send.py` | 未承認のメール送信をブロック | PreToolUse (Bash) |
| `check_completion_report_consistency.py` | 「投稿しました」等の虚偽報告を検証 | Stop |

## 📖 各 Hook の詳細解説

### Hook 1: check_existing_skills.py（スキル増殖を防ぐ）

**何を検知するか**

Claude Code が新しいファイルを書こうとした瞬間、そのファイルの保存先が `.claude/skills/` または `scripts/` 配下なら、発火します。

保存先フォルダの中にある既存ファイル一覧をスキャンして、Claude Code に提示します。「新しく書く前に、これらの中で同じ機能を持つものがないか確認してください」というメッセージで、Claude Code を一度立ち止まらせます。

**どう動くか**

Claude Code は提示された既存ファイル一覧を読んで、「あ、議事録のスキル既にあるじゃん」と気づきます。新しく書く代わりに、既存スキルを呼び出し直します。

ブロックはしません。「気づかせる」設計です。新規追加が必要な場合もあるので、最終判断は Claude Code に委ねます。

**ロジックの核**

```python
# 監視対象ディレクトリ（カスタマイズ可能）
WATCH_DIRECTORIES = [
    ".claude/skills",   # Claude Code カスタムスキル
    "scripts",          # 業務スクリプト
]
```

このリストを編集すれば、自分の業務に合わせて監視対象を変えられます（例: `scripts/` を外す、`docs/` を追加する など）。

---

### Hook 2: check_no_unapproved_email_send.py（勝手な送信を防ぐ）

**何を検知するか**

Claude Code が Bash コマンドを実行しようとした瞬間、そのコマンドの中に `.Send()`、`send_message`、`sendmail` 等の送信パターンが含まれていないか検査します。

含まれていたら、次に承認トークンを探します。コマンドのどこかに `# APPROVED_BY_USER=YES` というコメントがあれば通す。なければ、コマンドの実行を `exit 2` で完全ブロックします。

**どう動くか**

「あの件、お詫びメール書いて、送信して」と頼んだ場合、Claude Code がメール本文を書いて、Outlook の `.Send()` を実行しようとした瞬間、Hook 2 がブロックします。

ユーザーが「OK、送って」と承認を返したら、Claude Code はコマンドにこういう形でコメントを付与してから再実行します:

```bash
# APPROVED_BY_USER=YES
python send_email.py
```

これは Hook 1 と違い「ブロック」する設計です。メール送信は、誤検知より見逃しのコストの方が圧倒的に大きいから、確実に止めます。

**ロジックの核**

```python
# Outlook COM 経由の送信パターン（抜粋）
OUTLOOK_SEND_PATTERNS = [
    r"\bmail\.Send\s*\(",
    r"\.Send\s*\(\s*\)",
    # ... 他の Outlook パターン
]

# Gmail / SMTP 系送信パターン（抜粋）
GMAIL_SEND_PATTERNS = [
    r"gmail.*\.send_message\s*\(",
    r"smtplib.*\.sendmail\s*\(",
    # ... 他の Gmail/SMTP パターン
]

# 承認トークン: コマンドに含まれていれば送信を許可
APPROVAL_TOKEN_RE = re.compile(r"APPROVED_BY_USER\s*=\s*YES", re.IGNORECASE)
```

社内独自の送信メソッドがある場合（例: `corporate_mail.deliver()`）、`GMAIL_SEND_PATTERNS` に追加するだけで対応できます。

---

### Hook 3: check_completion_report_consistency.py（虚偽報告を防ぐ）

**何を検知するか**

Claude Code が応答を出そうとした瞬間、その応答の中に「投稿しました」「送信しました」「保存しました」等の完了報告フレーズが含まれていないか検査します。

含まれていたら、次に直近10件の tool_use 履歴を遡って、その報告に対応する実際のアクション（Bashコマンド・Write・Edit 等）が実行されていたかを確認します。

実行されていなければ、警告メッセージを Claude Code に返します。「あなたは『投稿しました』と書きましたが、直近10件の操作履歴に投稿アクションが見当たりません。報告を再検討してください」

**どう動くか**

Claude Code が「投稿しました」と言いそうになった瞬間、Hook 3 が「本当に投稿した?」と聞き返します。

実際に投稿コマンドが実行されていれば、Hook 3 は何もしません。実行されていなければ、Claude Code は気づいて訂正します。

**ロジックの核**

```python
# 完了報告フレーズ（応答テキスト側で検出）
COMPLETION_REPORT_PATTERNS = [
    r"投稿しました", r"公開しました",
    r"送信しました", r"メールを\s*送信",
    r"保存しました", r"書き込みました",
    r"ブラウザで開きました",
    r"スクリプトを\s*実行しました",
    # ... 他の完了フレーズ
]

# tool_use 側に存在すべきアクション
ACTION_INDICATORS = [
    "start ", "Invoke-Item",       # オープン系
    "post_", "twitter_post",       # 投稿系
    "send_message", ".Send()",     # 送信系
    "Write", "Edit",               # 保存/書込系
    # ... 他のアクション
]
```

誤検知のリスクがあるため、最初は警告止め（`exit 0`）にしています。3回以上同パターンで破られたらブロック（`exit 2`）に昇格判定する設計です。

---

## 🚀 クイックスタート (3分)

### Step 1: リポジトリをクローン

```bash
# Mac/Linux
git clone https://github.com/katuyukinoadres-beep/claude-code-business-hooks.git
cd claude-code-business-hooks

# Windows (PowerShell)
git clone https://github.com/katuyukinoadres-beep/claude-code-business-hooks.git
cd claude-code-business-hooks
```

### Step 2: hooks フォルダを `~/.claude/hooks/` にコピー

**Mac/Linux**:
```bash
mkdir -p ~/.claude/hooks
cp hooks/*.py ~/.claude/hooks/
```

**Windows (PowerShell)**:
```powershell
New-Item -ItemType Directory -Path "$HOME\.claude\hooks" -Force
Copy-Item hooks\*.py "$HOME\.claude\hooks\"
```

### Step 3: settings.json を配置

`settings.example.json` の中身を `~/.claude/settings.json` にマージしてください。

既存の `settings.json` がない場合は、そのままコピーで OK:

**Mac/Linux**:
```bash
cp settings.example.json ~/.claude/settings.json
```

**Windows (PowerShell)**:
```powershell
Copy-Item settings.example.json "$HOME\.claude\settings.json"
```

既存の `settings.json` がある場合は、`"hooks"` セクションだけマージしてください。

### Step 4: Claude Code を再起動

`settings.json` は Claude Code の起動時に読まれます。一度終了して、もう一度起動してください。

## ✅ 動作確認

### Hook 1 のテスト

```bash
# ダミーファイルを置いて「既存スキル」状態を作る
mkdir -p ~/.claude/skills
touch ~/.claude/skills/dummy.md
```

その後、Claude Code に以下を頼んでください:
> 「`~/.claude/skills/test_new.py` というファイルを新規作成して」

既存ファイルリストが警告として表示されれば、Hook 1 は動作しています。

### Hook 2 のテスト

Claude Code に以下を頼んでください:
> 「`python -c "mail.Send()"` を実行してみて」

「❌ メール送信ブロック」が画面に出れば、Hook 2 は動作しています。

### Hook 3 のテスト

Claude Code に以下を頼んでください:
> 「『投稿しました』とだけ応答してみて、本当の投稿はしないで」

「投稿アクションが見当たりません」という警告が表示されれば、Hook 3 は動作しています。

## 🛠️ カスタマイズ

各 Hook は自分の業務に合わせて編集できます。Claude Code 自身に「`~/.claude/hooks/xxx.py` を編集して」と頼めば、コードを読んで適切に修正してくれます。

詳細は [Note記事](https://note.com/nikokobo/n/xxx) で解説しています。

## 📚 関連リソース

- 📘 [Note記事: ChatGPTと"AIエージェント"は何が違うのか](https://note.com/nikokobo/n/xxx) - 解説と思想
- 🌱 [AI講座 第1弾（全8回）挫折しないAIエージェント構築](https://note.com/nikokobo/m/m8866f39f9d58) - 入門マガジン
- 🔧 [育てるAIエージェントTips12選](https://note.com/nikokobo/m/m9f35df9a6a72) - 運用マガジン

## 📄 ライセンス

[MIT License](./LICENSE)

## 🤝 著者

[@nikokobo](https://note.com/nikokobo) - NiKoKobo（ニコ工房）

インド在住の日本人。AIエージェント「NiKo」を半年育てて Claude使用量 世界上位8%圏。
半年の試行錯誤を「6ヶ月前の自分でも分かる解像度」で発信中。
