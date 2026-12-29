# mgmt-kit

採用・育成・評価を1つの評価基準で回すためのリポジトリ。何があるかは `README.md` にある。

| 置き場 | 先に読むもの |
|---|---|
| `ladder/` | `ladder/docs/ladder.md` |
| `usage/` | `usage/tools/usage/claude-code/README.md` |
| `board/` | `board/docs/internals.md` |

## 作業の進め方

- 作業は Issue から始め、ブランチと PR を経由する。PR の件名は英語、本文は日本語で書く
- board の方針は `board/docs/decisions.md` にある。方針を変えるときは、そこを書き換えてから進める
- 画面に出る変更は、先に画面を作って Crit で見てもらい、形が決まってから画面のテストを書く。画面に出ない部分は先にテストを書いてよい
- テストは CI に任せる。board のテストと、usage の作り直した生成物とコミットされたもののずれは `.github/workflows/` が PR で確かめる。CI が動かない変更（文書だけなど）では、PR の本文に通ったテストの件数を書かなくてよい。手元での回し方は `board/README.md` にある
- 文書は日本語の、である調で書く。コードのコメントは英語で、WHY が非自明なときだけ書く
- Board が約束する振る舞いは、それを守るテストの直前に `# Guarantee: <英語の1文>` で書く。Issue の保証節に同じ英文と日本語訳を置き、訳を読んで承認を受けてから書く。足す・直すときは `python3 .claude/scripts/guarantees.py list --write` で `docs/guarantees.md` を書き出し直す。commit の前に `gh issue view <N> --json body --jq .body | python3 .claude/scripts/guarantees.py changed --approved` を流し、出た約束は承認の無い変更なので聞く。約束を変えずにテストに触れただけのものは、Issue の保証節に `- 触れただけの保証:` として理由を添えて挙げる。Issue が無ければ `changed` だけを流す
