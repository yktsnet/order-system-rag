/// <reference types="vite/client" />

interface ImportMetaEnv {
  /** Base URL of the RAG API (e.g. http://localhost:8002) */
  readonly VITE_RAG_API_BASE?: string
  /** Base URL of the Text-to-SQL API (a service of another repo, order-system-migration; e.g. http://localhost:5153) */
  readonly VITE_SQL_API_BASE?: string
}

interface ImportMeta {
  readonly env: ImportMetaEnv
}
