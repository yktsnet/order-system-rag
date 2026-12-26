@context/conventions.md
@context/structure.md

## コマンド

サンプル PDF 生成（reportlab）:
```
nix-shell -p python3Packages.reportlab --run "python3 src/generate_samples.py"
```

PDF 抽出（Azure Document Intelligence — 課金あり）:
```
nix-shell -p 'python3.withPackages (ps: with ps; [ azure-ai-documentintelligence python-dotenv ])' \
  --run "python3 src/ingest/extract.py"
```

インデックス登録（Gemini embedding + Azure AI Search — 課金あり）:
```
nix-shell -p 'python3.withPackages (ps: with ps; [ google-genai azure-search-documents python-dotenv ])' \
  --run "python3 src/search/index.py"
```

SQLite テーブル登録:
```
nix-shell -p python3 --run "python3 src/search/sqlite_load.py"
```

RAG API 起動:
```
nix-shell -p 'python3.withPackages (ps: with ps; [
  google-genai azure-search-documents python-dotenv fastapi uvicorn langgraph
])' --run "uvicorn src.api.main:app --reload --port 8002"
```

## アーキテクチャの要点

パイプライン:
1. **抽出**: `src/ingest/extract.py` — Azure Document Intelligence で PDF → JSON（`src/ingest/extracted/`）
2. **インデックス**: `src/search/index.py` — Gemini embedding → Azure AI Search（次元数 3072）／`src/search/sqlite_load.py` — 同じJSONをSQLite（`documents`/`items`）に登録
3. **ルーティング・検索・生成**: `src/generate/rag.py` — LangGraph StateGraphで`sql`/`rag`を判定し、SQL経路（`generate_sql → execute_sql → format_sql_answer`）またはRAG経路（ベクトル検索、スコア閾値0.70）を実行

依存管理は nix-shell の使い捨て環境。pip install 不要。環境変数は `.env`（`.env.example` 参照）。

## 検証手段

バックエンド（構文チェック）:
```
nix-shell -p python3 --run "python3 -m py_compile src/api/main.py src/generate/rag.py src/ingest/extract.py src/search/index.py src/search/sqlite_load.py src/generate_samples.py"
```

フロントエンド（型チェック / ビルド）:
```
cd src/web && npm ci && npm run build
```

## 保証

`src/api/main.py` が公開する FastAPI エンドポイント（`POST /rag`、`GET /files`、`GET /files/{filename}`、`GET /pdf/{filename}`、`GET /health`）の HTTP レベルの入出力契約は、それを守るテストの直前に `# Guarantee: <英文1文>` で書く。一覧は `docs/guarantees.md` で、`docs/design-decisions.md` と同格の位置づけとする。**一覧に載っていない振る舞いは約束ではなく、予告なく変わりうる。**

載せないもの:

- `src/generate/rag.py`（`_is_safe_select` 等のアンダースコア始まり関数群、`check_relevance` / `RELEVANCE_THRESHOLD` を含むルーティング・検索・生成ロジック全般）と `src/ingest/extract.py`（`extract_field` / `extract_currency` / `extract_item` 等）。外部から直接呼び出されない内部実装であり、`tests/test_rag_logic.py`・`tests/test_extract.py` はそのユニットテスト
  - 例外: `_is_safe_select` が担う「SELECT 以外の SQL を実行しない」という性質は API の安全保証として載せる。実装の置き換えは自由だが、性質の放棄は不可
- `DIST_DIR` が存在する場合のみ有効になる静的ファイル配信（`/` および SPA アセット）

保証の扱い:

- 追加・変更・廃止の前に、英文とその日本語訳を Issue の保証節に置いて user の承認を受ける
- コメントを直したら `python3 .claude/scripts/guarantees.py list --write` で `docs/guarantees.md` を書き出す。手で直さない
- commit の前に `python3 .claude/scripts/guarantees.py changed` を実行し、承認に無い既存の保証が出たら user に聞く
