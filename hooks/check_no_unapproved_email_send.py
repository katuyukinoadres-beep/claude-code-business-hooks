#!/usr/bin/env python3
"""PreToolUse hook: 未承認のメール送信を検出して exit 2 でブロックする

Claude Code が Outlook / Gmail / SMTP 経由でメールを送信しようとした際、
ユーザーが明示的に承認していない限り、送信コマンドの実行をブロックする。

stdin から Claude Code の PreToolUse イベント JSON を受け取り、
Bash コマンド内に Outlook COM の `.Send()` 呼び出しや Gmail send_message 等の
送信パターンが含まれている場合、承認トークンが付与されていない限りブロックする。

承認トークンの付与方法:
  - コマンド本文に明示コメント `# APPROVED_BY_USER=YES` を含む
  - もしくは環境変数で `APPROVED_BY_USER=YES` を設定

設計方針:
- exit 2（ブロック）。誤検知より見逃しのリスクを優先
- ドラフト保存（.Save() / .Display() / create_draft）は許可
- メール送信は必ず以下の3段階を経ること:
  1. ドラフト本文を提示
  2. ユーザーが明示的に承認
  3. 承認後、コマンドに `# APPROVED_BY_USER=YES` のコメント付与で送信実行

使い方:
1. このファイルを ~/.claude/hooks/ に配置
2. ~/.claude/settings.json の hooks セクションに以下を追加:
   {
     "hooks": {
       "PreToolUse": [
         {
           "matcher": "Bash",
           "hooks": [
             {"type": "command", "command": "python ~/.claude/hooks/check_no_unapproved_email_send.py"}
           ]
         }
       ]
     }
   }

ライセンス: MIT
"""

import json
import re
import sys


# Outlook COM 経由の送信パターン
OUTLOOK_SEND_PATTERNS = [
    r"\breply(?:All)?\s*\(\s*\)\.Send\s*\(",          # reply.Send() / replyAll.Send()
    r"\.ReplyAll\s*\(\s*\)\.Send\s*\(",                # mail.ReplyAll().Send()
    r"\.Reply\s*\(\s*\)\.Send\s*\(",                   # mail.Reply().Send()
    r"\bmail\.Send\s*\(",                              # mail.Send()
    r"\bappointment\.Send\s*\(",                       # appointment.Send() (会議招待)
    r"\bnewmail\.Send\s*\(",                           # newMail.Send()
    r"\bnew_mail\.Send\s*\(",
    r"\bmsg\.Send\s*\(",
    r"\bm\.Send\s*\(",
    r"\.Send\s*\(\s*\)",                               # 任意.Send()  ← 包括網
]

# Gmail / SMTP 系送信パターン
GMAIL_SEND_PATTERNS = [
    r"gmail.*\.send_message\s*\(",
    r"gmail.*\.send\s*\(",
    r"users\(\)\.messages\(\)\.send\s*\(",             # Gmail API公式SDK
    r"smtplib.*\.send_message\s*\(",
    r"smtplib.*\.sendmail\s*\(",
    r"yagmail.*\.send\s*\(",
]

ALL_PATTERNS = OUTLOOK_SEND_PATTERNS + GMAIL_SEND_PATTERNS

# 承認トークン
APPROVAL_TOKEN_RE = re.compile(r"APPROVED_BY_USER\s*=\s*YES", re.IGNORECASE)

# 除外: ドラフト保存系（Send ではない）
SAFE_PATTERNS = [
    r"\.Save\s*\(",          # reply.Save() = 下書き保存OK
    r"\.Display\s*\(",       # reply.Display() = 画面表示OK
    r"create_draft",         # Gmail draft作成OK
    r"CreateItem\(\d+\)\s*$",  # CreateItem() 呼び出し単体（送信前）
]


def main():
    try:
        event = json.loads(sys.stdin.read())
    except (json.JSONDecodeError, EOFError):
        return

    tool_name = event.get("tool_name", "")
    if tool_name != "Bash":
        return

    command = event.get("tool_input", {}).get("command", "") or ""
    if not command:
        return

    # 送信パターン検出
    matched_patterns = []
    for pat in ALL_PATTERNS:
        if re.search(pat, command):
            matched_patterns.append(pat)

    if not matched_patterns:
        return

    # 承認トークン確認
    if APPROVAL_TOKEN_RE.search(command):
        return

    # ブロック
    msg_lines = [
        "❌ メール送信ブロック: 未承認の送信パターンを検出しました。",
        "",
        "検出パターン:",
    ]
    for p in matched_patterns[:5]:
        msg_lines.append(f"  - {p}")
    msg_lines += [
        "",
        "🚨 メール送信は必ず以下の3段階を経ること:",
        "  1. ドラフト本文を提示（Markdown コードブロック等でユーザーに見せる)",
        "  2. ユーザーが明示的に「OK」「送信して」「approve」等で承認",
        "  3. 承認後、コマンドに `# APPROVED_BY_USER=YES` のコメント付与で送信実行",
        "",
        "🚨 修正指示は承認ではない: 「○○を To に入れて」「コメントを足して」等は",
        "  新ドラフト指示として再提示してから明示OKを待つこと。",
        "🚨 自動承認モード下でもこの3段階は省略不可。",
        "  質問省略許可 ≠ 送信承認省略許可。",
    ]

    sys.stderr.write("\n".join(msg_lines) + "\n")
    sys.exit(2)


if __name__ == "__main__":
    main()
