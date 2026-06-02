#!/usr/bin/env python3
"""PreToolUse hook: 既存スキルとの重複を検出する

Claude Code が新しいスキルやスクリプトを書こうとした際、
.claude/skills/ または scripts/ 配下に類似機能が既に存在しないか確認する。

stdin から Claude Code の PreToolUse イベント JSON を受け取り、
Write/Edit ツールで .claude/skills/ 配下や scripts/ 配下への新規ファイル作成を
検知した場合、既存ファイルの名前リストを additionalContext で警告する。

設計方針:
- exit 0（additionalContext 警告のみ）。AI に既存資産を再確認させる
- ファイル名の類似度ではなく、ディレクトリ内の全ファイル名を提示
  → AI が「あ、これ既にある」と気づける構造
- ブロックはしない。新規追加の正当な理由がある場合もあるため

使い方:
1. このファイルを ~/.claude/hooks/ に配置
2. ~/.claude/settings.json の hooks セクションに以下を追加:
   {
     "hooks": {
       "PreToolUse": [
         {
           "matcher": "Write|Edit",
           "hooks": [
             {"type": "command", "command": "python ~/.claude/hooks/check_existing_skills.py"}
           ]
         }
       ]
     }
   }

ライセンス: MIT
"""

import json
import os
import sys
from pathlib import Path


# 監視対象ディレクトリ（プロジェクト直下からの相対パス）
WATCH_DIRECTORIES = [
    ".claude/skills",   # Claude Code カスタムスキル
    "scripts",          # 業務スクリプト
]


def find_project_root(start_path: str) -> Path:
    """指定パスから上に向かって .claude/ ディレクトリを探し、プロジェクトルートを返す。

    見つからない場合は start_path 自体を返す。
    """
    current = Path(start_path).resolve()
    for parent in [current] + list(current.parents):
        if (parent / ".claude").is_dir():
            return parent
    return current


def list_existing_files(project_root: Path, watch_dir: str) -> list:
    """監視対象ディレクトリ内の既存ファイル一覧を返す。"""
    target_dir = project_root / watch_dir
    if not target_dir.is_dir():
        return []

    files = []
    for entry in sorted(target_dir.iterdir()):
        if entry.name.startswith("_") or entry.name.startswith("."):
            continue
        if entry.is_file() and entry.suffix in (".py", ".md", ".js", ".ts"):
            files.append(entry.name)
        elif entry.is_dir():
            # スキルはディレクトリ単位の場合あり
            files.append(f"{entry.name}/")
    return files


def main():
    try:
        event = json.loads(sys.stdin.read())
    except (json.JSONDecodeError, EOFError):
        return

    tool_name = event.get("tool_name", "")
    if tool_name not in ("Write", "Edit"):
        return

    tool_input = event.get("tool_input", {}) or {}
    target_path = tool_input.get("file_path", "") or ""
    if not target_path:
        return

    # 監視対象ディレクトリへのファイル作成かチェック
    matched_watch_dir = None
    for watch_dir in WATCH_DIRECTORIES:
        if watch_dir in target_path.replace("\\", "/"):
            matched_watch_dir = watch_dir
            break

    if not matched_watch_dir:
        return

    # 既存ファイルが既に target_path にあるなら（編集の場合）スキップ
    if os.path.exists(target_path):
        return

    # プロジェクトルートを特定
    project_root = find_project_root(os.path.dirname(target_path) or ".")

    # 既存ファイル一覧
    existing_files = list_existing_files(project_root, matched_watch_dir)

    if not existing_files:
        return

    target_filename = os.path.basename(target_path)
    warning_lines = [
        f"⚠️ {matched_watch_dir}/ への新規ファイル作成を検出: {target_filename}",
        "",
        "新しく書く前に、既存ファイルで同等の機能を実現できないか確認してください:",
        "",
    ]
    for fname in existing_files[:30]:  # 多すぎる場合は30件まで
        warning_lines.append(f"  - {fname}")
    if len(existing_files) > 30:
        warning_lines.append(f"  ... (他 {len(existing_files) - 30} 件)")
    warning_lines += [
        "",
        "もし既存ファイルで対応できるなら、新規作成ではなくそちらを再利用してください。",
        "新規作成が正当な場合は、既存と機能が重複しないことを確認してから進めてください。",
    ]

    print(json.dumps(
        {"additionalContext": "\n".join(warning_lines)},
        ensure_ascii=False,
    ))


if __name__ == "__main__":
    main()
