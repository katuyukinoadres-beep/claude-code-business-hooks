# Claude Code Business Hooks

Claude Code を業務で使う際に、AI エージェントの「つまづきポイント」を防ぐ Hook 集です。

非エンジニアの著者が半年運用して辿り着いた、最初に入れるべき 3つの Hook を提供します。

## 📦 含まれる Hook

| Hook | 役割 | 発火タイミング |
|---|---|---|
| `check_existing_skills.py` | スキル/スクリプトの重複作成を警告 | PreToolUse (Write/Edit) |
| `check_no_unapproved_email_send.py` | 未承認のメール送信をブロック | PreToolUse (Bash) |
| `check_completion_report_consistency.py` | 「投稿しました」等の虚偽報告を検証 | Stop |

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
