# Codex Delegation Skills

[English](README.md)

外部AIアシスタントやローカルエージェントブリッジへ、Codex から安全に範囲を絞って委譲するための実験的な Codex スキル集です。

最初に含めているスキルは `delegate-to-gemini-agent-bridge` です。このスキルは、Codex が [`gemini-agent-bridge`](https://github.com/daraddara/gemini-agent-bridge) 経由で Gemini に限定された読み取り専用の第二意見を依頼できるようにします。

## 含まれるスキル

- `delegate-to-gemini-agent-bridge`: `gemini-agent-bridge` 経由で、レビュー、計画、診断、ドキュメント確認などを Gemini に読み取り専用で委譲します。

## 構成

```text
skills/
  <skill-name>/
    SKILL.md
    agents/
    scripts/
scripts/
  install.ps1
  validate.ps1
```

## 対応状況

このリポジトリは現時点では Windows / PowerShell first です。含まれる Python wrapper は原理的には移植可能な作りですが、インストールと検証のスクリプトは PowerShell で提供しています。

## 前提条件

- ローカルスキルに対応した Codex
- インストール・検証スクリプト用の PowerShell
- 補助スクリプト用の Python 3.11 以上
- `delegate-to-gemini-agent-bridge` を使う場合は `uv` が `PATH` にあること
- `gemini-agent-bridge` v0.2.0 以上のローカル checkout
- bridge 側で Gemini API key mode または Vertex AI / ADC が設定済みであること。`.env` や認証情報はローカルだけに置いてください。

Codex は以下に置かれたスキルを検出します。

```text
$HOME\.codex\skills
```

## インストール

このリポジトリを clone したあと、以下のコマンドで管理対象スキルをインストールします。現在このリポジトリに含まれるスキルは `delegate-to-gemini-agent-bridge` のみで、インストール先は `$HOME\.codex\skills` です。

```powershell
pwsh -File .\scripts\install.ps1
```

インストール先に既存スキルがある場合、`-Force` を付けたときだけ置き換えます。

詳細オプション: 現在このリポジトリに含まれるスキルは1つですが、インストールスクリプトはフォルダ名でスキルを指定できます。特定スキルだけを再インストール・更新したい場合や、今後委譲系スキルが追加された場合に `-Skill` を使えます。

```powershell
pwsh -File .\scripts\install.ps1 -Skill delegate-to-gemini-agent-bridge
```

## Gemini Agent Bridge の設定

`delegate-to-gemini-agent-bridge` は、ローカルの `gemini-agent-bridge` checkout を必要とします。

1. 先に `gemini-agent-bridge` をインストール・設定し、bridge リポジトリの場所を明示的に設定してください。この設定は wrapper に必須です。

   ```powershell
   $env:GEMINI_BRIDGE_REPO = "<path-to-gemini-agent-bridge>"
   ```

2. bridge 用の `.env` ファイルは、`GEMINI_BRIDGE_REPO` に指定した `gemini-agent-bridge` リポジトリのルート直下に作成します。

   この `codex-delegation-skills` リポジトリ側には `.env` を作成・コミットしないでください。また、API key、token、private key、credential store もコミットしないでください。

   Vertex AI mode の例:

   ```env
   VERTEX_AI=true
   GOOGLE_CLOUD_PROJECT=your-project-id
   GOOGLE_CLOUD_LOCATION=global
   ```

   Gemini API key mode の例:

   ```env
   VERTEX_AI=false
   GEMINI_API_KEY=your-api-key
   ```

3. 最後に self-check を実行します。

   ```powershell
   python "$HOME\.codex\skills\delegate-to-gemini-agent-bridge\scripts\run_gemini_bridge.py" --self-check
   ```

## 検証

リポジトリの検証を実行します。

```powershell
pwsh -File .\scripts\validate.ps1
```

この検証では、必須ファイル、同梱 Python スクリプトの構文、生成物の混入を確認します。

## 安全性

このスキルは、範囲を絞った委譲を前提にしています。外部AI呼び出しでは、選択したファイル内容がローカルワークスペース外に送信される可能性があります。送信範囲を小さく保ち、private repository のデータを送る場合は明示承認を取り、secret は絶対に送らないでください。

ユーザーが明示承認していても、Codex またはテナントポリシーが private workspace data export を wrapper 実行前にブロックする場合があります。その場合、そのファイルに対する Gemini 委譲は使えません。Codex のローカル分析に切り替えるか、外部送信が許可される公開済み/匿名化済みの最小サブセットを用意してください。

`delegate-to-gemini-agent-bridge` は Codex から見て読み取り専用です。Gemini には助言を求めるだけで、ファイル変更は依頼しません。Codex は、返ってきた指摘をローカルのソースファイルやテストで検証する責任を持ちます。

## ライセンス

このリポジトリは MIT License で公開しています。詳細は [LICENSE](LICENSE) を参照してください。
