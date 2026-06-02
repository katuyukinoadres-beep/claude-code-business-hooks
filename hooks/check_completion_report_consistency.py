#!/usr/bin/env python3
"""Stop hook: ツール実行と完了報告フレーズの整合性チェック

Claude Code が「投稿しました」「送信しました」「保存しました」等の
完了報告フレーズを出した際、直前の tool_use 履歴に対応するアクションが
本当に実行されていたかを検証する。

stdin から Claude Code の Stop イベント JSON を受け取り、
直前の assistant メッセージに完了報告フレーズがあり、その手前 N 回の
tool_use_history に対応するアクションが見当たらない場合、
additionalContext で警告する（exit 0）。

検出する完了報告フレーズ:
- 投稿系: 「投稿しました」「投稿完了」「公開しました」
- 送信系: 「送信しました」「送信完了」「メールを送信」
- 保存系: 「保存しました」「保存完了」「書き込みました」
- 実行系: 「スクリプトを実行しました」「処理を実行しました」
- オープン系: 「ブラウザで開きました」「自動オープン済み」

設計方針:
- exit 0（additionalContext 警告のみ）。誤検知リスクを許容するため最初は警告止め
- 「過去の出来事を語っている」場合の誤検知を防ぐため、引用符内・コードブロック内は除外
- 検出パターンと対応アクションは自分の業務に合わせてカスタマイズ可能

使い方:
1. このファイルを ~/.claude/hooks/ に配置
2. ~/.claude/settings.json の hooks セクションに以下を追加:
   {
     "hooks": {
       "Stop": [
         {
           "hooks": [
             {"type": "command", "command": "python ~/.claude/hooks/check_completion_report_consistency.py"}
           ]
         }
       ]
     }
   }

ライセンス: MIT
"""

import io
import json
import os
import re
import sys


# Windows環境でのエンコーディング対策
if sys.stdout.encoding != "utf-8":
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")
if sys.stderr.encoding != "utf-8":
    sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding="utf-8")


# 完了報告フレーズ（応答テキスト側で検出）
COMPLETION_REPORT_PATTERNS = [
    # 投稿/公開系
    r"投稿しました",
    r"投稿完了",
    r"公開しました",
    r"公開完了",
    # 送信系
    r"送信しました",
    r"送信完了",
    r"メールを\s*送信",
    # 保存/書込系
    r"保存しました",
    r"保存完了",
    r"書き込みました",
    # オープン系
    r"自動オープン済み",
    r"自動オープンした",
    r"ブラウザで開きました",
    r"ファイルを開きました",
    r"開きました\。?\s*確認",
    # 実行/完了系
    r"スクリプトを\s*実行しました",
    r"処理を\s*実行しました",
    r"バッチを\s*実行しました",
]

# tool_use 側に存在すべきアクション（command 文字列の部分一致）
ACTION_INDICATORS = [
    # オープン系
    "start ",
    'start ""',
    "Invoke-Item",
    "os.startfile",
    "Start-Process",
    "webbrowser.open",
    # 投稿/公開系
    "post_",         # post_to_xxx スクリプト
    "twitter_post",
    # 送信系
    "send_message",
    ".Send()",
    "ReplyAll",
    "smtplib",
    # 保存/書込系
    "Write",
    "Edit",
    "write_text",
    "json.dump",
    "open(",
]


def read_recent_messages(transcript_path: str, limit_messages: int = 20):
    """transcript.jsonl から直近 limit_messages 件の assistant メッセージを取得。

    Returns:
        list of dict: 各要素 = {"text": str, "tool_uses": [{"name": str, "input": dict}, ...]}
        新しい順ではなく、出現順（古い→新しい）。
    """
    if not transcript_path or not os.path.exists(transcript_path):
        return []

    entries = []
    try:
        with open(transcript_path, "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                try:
                    entry = json.loads(line)
                    if entry.get("type") != "assistant":
                        continue
                    msg = entry.get("message", {})
                    content = msg.get("content", [])
                    texts = []
                    tool_uses = []
                    for block in content:
                        if not isinstance(block, dict):
                            continue
                        btype = block.get("type")
                        if btype == "text":
                            texts.append(block.get("text", ""))
                        elif btype == "tool_use":
                            tool_uses.append({
                                "name": block.get("name", ""),
                                "input": block.get("input", {}),
                            })
                    entries.append({
                        "text": "\n".join(texts),
                        "tool_uses": tool_uses,
                    })
                except json.JSONDecodeError:
                    continue
    except Exception:
        return []

    return entries[-limit_messages:] if limit_messages > 0 else entries


def has_completion_report(text: str) -> bool:
    """テキストに完了報告フレーズが含まれているか判定。

    引用（「」『』"..."）内・コードブロック内は除外。
    """
    # コードブロック除外
    body = re.sub(r"```.*?```", "", text, flags=re.DOTALL)
    body = re.sub(r"`[^`]+`", "", body)
    # 鉤括弧内除外
    body = re.sub(r"「[^」]*」", "", body)
    body = re.sub(r"『[^』]*』", "", body)
    body = re.sub(r'"[^"]*"', "", body)

    for pattern in COMPLETION_REPORT_PATTERNS:
        if re.search(pattern, body):
            return True
    return False


def has_corresponding_action(recent_messages: list, lookback: int = 10) -> bool:
    """直近 lookback 件の tool_use に対応アクションがあるか判定。

    Bash / PowerShell の command 引数を文字列マッチ。
    """
    flat_tool_uses = []
    for msg in recent_messages[-lookback:] if lookback > 0 else recent_messages:
        flat_tool_uses.extend(msg.get("tool_uses", []))

    for tu in flat_tool_uses:
        name = tu.get("name", "")
        # Bash/PowerShell の command チェック
        if name in ("Bash", "PowerShell"):
            inp = tu.get("input", {}) or {}
            cmd = inp.get("command", "")
            if isinstance(cmd, str):
                for ind in ACTION_INDICATORS:
                    if ind in cmd:
                        return True
        # Write/Edit ツール自体も対応アクションとみなす
        elif name in ("Write", "Edit"):
            return True
    return False


def main():
    try:
        event = json.loads(sys.stdin.read())
    except (json.JSONDecodeError, EOFError):
        return

    # 直近 assistant 応答テキストを取得
    last_response = event.get("stop_response", "")
    transcript_path = event.get("transcript_path", "")
    if not transcript_path:
        transcript_path = os.environ.get("CLAUDE_TRANSCRIPT_PATH", "")

    recent = read_recent_messages(transcript_path, limit_messages=20)
    if not last_response and recent:
        last_response = recent[-1].get("text", "")

    if not last_response:
        return

    # 完了報告フレーズが入っているか
    if not has_completion_report(last_response):
        return

    # 報告フレーズ有り → 直近の tool_use にアクションがあるか確認
    if has_corresponding_action(recent, lookback=10):
        return

    # 報告だけしてアクション無し → 警告
    warning = (
        "⚠️ 応答に「投稿しました/送信しました/保存しました」等の完了報告がありますが、\n"
        "直近10件の tool_use に対応するアクションの実行が見当たりません。\n"
        "\n"
        "次のいずれかを実行してください:\n"
        "1. 実際に対応する操作（Bashコマンド/Write/Edit等）を実行する\n"
        "2. 実行できなかった場合は、報告フレーズを撤回して「実行していません」と訂正する\n"
        "\n"
        "誤検知の場合（過去の引用・鉤括弧外の例示等）は無視してOK。"
    )
    print(json.dumps({"additionalContext": warning}, ensure_ascii=False))


if __name__ == "__main__":
    main()
