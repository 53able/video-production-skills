# video-production-skills

Claude CodeとCodex向けの動画制作スキル集です。企画、撮影準備、当日の撮影、編集・公開前の確認を支援します。撮影計画だけ、手元素材の編集だけといった依頼にも使えます。

## インストール

インストール方法は2通りあります。どちらでも同じ6本のスキルが入ります。

### プラグインとして入れる（推奨）

6本をまとめてインストール・更新・削除できます。Claude Codeでは `video-production:video-director` のようにプラグイン名の名前空間が付くため、他のスキルと名前が衝突しません。

Claude Code:

```sh
claude plugin marketplace add 53able/video-production-skills
claude plugin install video-production@video-production-skills
```

更新は `claude plugin update video-production@video-production-skills` で行います。Claude Code内では `/plugin install video-production --marketplace 53able/video-production-skills` でもインストールできます（2.1.275以降）。

Codex:

```sh
codex plugin marketplace add 53able/video-production-skills
codex plugin add video-production@video-production-skills
```

更新は `codex plugin marketplace upgrade video-production-skills` を実行してから、`codex plugin add video-production@video-production-skills` をもう一度実行します。

### Skills CLIで入れる

Node.js 22.20以降が必要です。動画制作で使うプロジェクトのルートで、[VercelのSkills CLI](https://github.com/vercel-labs/skills)を実行してください。

```sh
npx skills add 53able/video-production-skills --skill '*' -a claude-code -a codex -y
```

6本すべてを現在のプロジェクトにインストールします。Claude Codeだけで使うなら `-a claude-code`、Codexだけなら `-a codex` を指定します。複数のプロジェクトで使う場合は `-g` を追加してください。この方法では名前空間は付かず、スキル名は `video-director` などのままです。

インストール前に対象スキルを確認できます。

```sh
npx skills add 53able/video-production-skills --list
```

## スキル一覧

| スキル | 主な用途 |
| --- | --- |
| [`video-director`](skills/video-director/SKILL.md) | 依頼と手元素材を整理し、必要な工程と担当スキルを選ぶ |
| [`video-concept`](skills/video-concept/SKILL.md) | 視聴者、映像と音の流れ、目標尺を決めて企画にまとめる |
| [`video-preproduction`](skills/video-preproduction/SKILL.md) | 企画を台本、構成表、撮影順のショットリストに落とす |
| [`video-stage-setup`](skills/video-stage-setup/SKILL.md) | 試し撮り・試し録りで、場所、人員、機材の条件を確認する |
| [`video-shoot-direction`](skills/video-shoot-direction/SKILL.md) | カメラ位置、収録する音、録画の開始・終了、撮れない場合の代替を決める |
| [`video-edit-review`](skills/video-edit-review/SKILL.md) | 素材を計測し、カット指示、下書きの書き出し、試写を進める |

## ワークフロー

`video-director` が依頼と手元の素材を確認し、必要な工程だけを選びます。選ばれた工程は上から順に進み、矢印のラベルの情報を次の工程に渡します。企画が決まっていれば台本・撮影計画から、撮影済みの素材があれば編集から始められます。

<p align="center">
  <img src="docs/workflow.png" width="302" alt="video-director が依頼と手元の素材から始める工程を選ぶ。工程は企画、台本・撮影計画、試し撮り・試し録り、当日の撮影指示、編集・公開前の確認の順に進み、それぞれ意図・視聴者・話の流れ・目標尺、ピッチ・構成・台本・撮影順ショットリスト、試した結果と撮り方の変更、撮影済みの素材を次の工程へ渡す。最後に完成版と公開を判断する。">
</p>

図のソースは [docs/workflow.mmd](docs/workflow.mmd) です。更新したら `npx @mermaid-js/mermaid-cli -i docs/workflow.mmd -o docs/workflow.png -s 2 -b white` で画像を書き出し直してください。

複数の工程にまたがる場合、受け渡す情報は一つのMarkdownファイル（例「撮影計画.md」）にまとめ、各スキルが担当する欄を更新します。書式は [制作ノートの書式](skills/video-director/references/handoff.md) を参照してください。1工程だけの相談なら、`video-director` を通さず各スキルを直接使えます。

## 使い方

インストール先のプロジェクトでClaude CodeまたはCodexを開き、使いたいスキル名と依頼を伝えます。プラグインとして入れたClaude Codeでは、スラッシュコマンドとして `/video-production:video-director` のように呼び出すこともできます。

> video-director を使って、スマホ1台で撮る結婚式の撮影計画を作ってください。二次会で5分間上映します。

`video-edit-review` で同梱スクリプトによる素材計測を行うには、`python3`、`ffmpeg`、`ffprobe` がパスに通っている必要があります。

## 開発者向け

リポジトリ直下がプラグインのルートを兼ねており、`skills/` をClaude Code、Codex、Skills CLIで共有しています。

| ファイル | 用途 |
| --- | --- |
| `.claude-plugin/plugin.json` | Claude Code用のプラグイン定義 |
| `.claude-plugin/marketplace.json` | Claude Code用のマーケットプレイス定義 |
| `.codex-plugin/plugin.json` | Codex用のプラグイン定義 |
| `.agents/plugins/marketplace.json` | Codex用のマーケットプレイス定義 |

リリース時は、`.claude-plugin/plugin.json` と `.codex-plugin/plugin.json` の `version` を同じ値に上げてください。Claude Codeの定義は `claude plugin validate .` で検証できます。

## ライセンス

[MIT](LICENSE)
