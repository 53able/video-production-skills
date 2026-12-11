# video-production-skills

Claude CodeとCodex向けの動画制作スキル集です。企画、撮影準備、当日の撮影、編集・公開前の確認を支援します。撮影計画だけ、手元素材の編集だけといった依頼にも使えます。

## インストール

Node.js 22.20以降が必要です。動画制作で使うプロジェクトのルートで、[VercelのSkills CLI](https://github.com/vercel-labs/skills)を実行してください。

```sh
npx skills add 53able/video-production-skills --skill '*' -a claude-code -a codex -y
```

6本すべてを現在のプロジェクトにインストールします。Claude Codeだけで使うなら `-a claude-code`、Codexだけなら `-a codex` を指定します。複数のプロジェクトで使う場合は `-g` を追加してください。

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

## 使い方

インストール先のプロジェクトでClaude CodeまたはCodexを開き、使いたいスキル名と依頼を伝えます。

> video-director を使って、スマホ1台で撮る結婚式の撮影計画を作ってください。二次会で5分間上映します。

`video-edit-review` で同梱スクリプトによる素材計測を行うには、`python3`、`ffmpeg`、`ffprobe` がパスに通っている必要があります。

## ライセンス

[MIT](LICENSE)
