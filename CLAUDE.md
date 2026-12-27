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

## データフロー

```
src/samples/*.pdf
    ↓ ingest/extract.py  (Azure Document Intelligence prebuilt-invoice)
src/ingest/extracted/*.json
    ↓ search/index.py  (Gemini gemini-embedding-001 → Azure AI Search HNSW)
    ↓ search/sqlite_load.py  (documents/items テーブル)
Azure AI Search: order-system-rag-index（ベクトル次元 3072）／ src/search/order_system_rag.db
    ↓ generate/rag.py  LangGraph StateGraph:
        route_query
          ├─ (route=sql)  generate_sql → execute_sql → format_sql_answer
          └─ (route=rag)  extract_filters → embed_query → search_docs → check_relevance → generate_answer / refuse
FastAPI POST /rag → RagResponseModel
```

`route_query`はLLM構造化出力で`sql`/`rag`を判定する。分類結果は常にstateに残るが、リクエストに`force_route`があれば実行経路はそちらを優先する（SearchTab.tsxの2カラム比較はRAG/SQL経路を強制指定して2回呼び出す）。

## 無回答ポリシー

- RAG経路: `RELEVANCE_THRESHOLD = 0.70`。スコアがすべて閾値未満の場合は`refused: true`をセットする決定的分岐（`check_relevance`→`conditional_edges`）は変わらないが、`refuse`ノードはLLMに理由を推論させて返す（検索したフィルタ条件・最高スコア・ルーティング理由のみを根拠にし、文書内容は渡さない）。Gemini呼び出しが失敗した場合のみ固定文言にフォールバックする。
- SQL経路: 生成したSQLが`SELECT`文でない・禁止キーワードを含む・schema外のカラムを参照する場合は実行せず、実行結果が0件の場合も含めて`sql_error`経由で無回答扱いにする（`_is_safe_select`）。`format_sql_answer`は同様にLLMへ`sql_error`・ルーティング理由・（SQL生成自体に失敗した場合は）`sql_generation_reason`を渡して理由を推論させる。
- 「根拠が無ければ断定しない」原則は維持したまま、理由の言語化のみLLMに委ねる設計（README.md「安全境界」参照）。

## 規約

- 各スクリプトの先頭 docstring に実行コマンドを書く

### 型ヒント

Python 3.10+ 記法を使う: `list[float]`、`float | None`（`Optional[float]` は使わない）

### データ構造

- ビジネスロジックを持たない純データは `@dataclass` を使う（`SearchResult`、`RagResponse`）
- API の入出力は `pydantic.BaseModel` を使う

### 環境変数

- `python-dotenv` で `PROJECT_ROOT / ".env"` を読み込む（各スクリプトの先頭で `load_dotenv` 呼び出し）
- 必須キー: `os.environ["KEY"]`（値がなければ KeyError で即落ち）
- 省略可能キー: `os.environ.get("KEY", default)`

### エラーハンドリング

- バッチスクリプト（`extract.py`）: ファイルごとに try/except し、エラー件数をカウントして続行
- FastAPI エンドポイント: 例外処理は framework のデフォルトに委ねる（追加ハンドラを書かない）

### 外部クライアント

- `AzureKeyCredential` で認証
- クライアントは毎リクエスト初期化する（シングルトンなし）
- embedding / 生成モデル名は UPPER_SNAKE_CASE 定数で管理する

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
