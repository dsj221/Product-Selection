# GlobalScout AI

面向跨境电商的本地选品研究与市场洞察工作台。当前版本提供 Dashboard、数据样例和基础设施健康检查。真实商品、评论和研究任务的数据链路将按项目计划逐周接入。

## 环境

- Python 3.12.16、uv 0.13.12、Node.js 24.22.3、npm 11.16.0。
- 完整本地环境使用 Docker Engine 和支持 `include` 的 Docker Compose 2.20.3 或以上版本。Windows 使用 Linux 容器模式。
- 启动容器需要可用的 3306、6379、19530 端口。可在根目录的 `.env` 中调整端口。Milvus 的资源要求见 [官方安装前提](https://milvus.io/docs/v2.6.x/prerequisite-docker.md)。

## 本地启动

在项目根目录复制环境模板，在 `.env` 中填写 MySQL 普通用户和 root 的不同密码，以及 MinIO 的用户名和密码。`DATA_MODE=api` 从 MySQL 读取已导入版本，空库显示空态。`DATA_MODE=fixture` 提供 W1 离线 Dashboard 构造样例。

```powershell
Copy-Item .env.example .env
# 编辑 .env 后启动容器
docker compose up -d --wait --wait-timeout 180
```

在项目根目录打开一个终端，启动 API。

```powershell
cd backend
uv sync --locked --all-groups
uv run --locked uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

在项目根目录打开另一个终端，启动前端。

```powershell
cd frontend
npm ci
npm run dev
```

访问 [Dashboard](http://127.0.0.1:5173/dashboard) 或 [OpenAPI 文档](http://127.0.0.1:8000/docs)。Vite 在本地同源代理 `/api` 和 `/health`。修改 `DATA_MODE` 后重启后端。

仅查看样例时，可直接启动后端和前端，并在启动后端前设置 `$env:DATA_MODE = 'fixture'`。依赖仍会执行实际检查，未启动的服务显示离线。没有依赖容器时不需要填写 MySQL 密码即可运行样例。

停止基础设施时，在根目录运行 `docker compose down`。MySQL、Redis、Milvus、etcd 和 MinIO 的命名卷保留。MySQL 用户和密码在空卷首次启动时初始化。更改 `.env` 不会修改已有卷中的账号。

## 接口

| 接口 | 行为 |
| --- | --- |
| `GET /health/live` | 进程存活时返回 200，无外部依赖 |
| `GET /health/ready` | MySQL `SELECT 1`、Redis `PING`、PyMilvus `list_collections` 均通过时返回 200。任一依赖不可达时返回 503，检查结果在 `error.details.checks` 中 |
| `GET /api/v1/dashboard/summary` | 返回当前数据版本、来源、计数、类目覆盖和最新商品观测时间。空库缺失计数为 `null` |
| `GET /api/v1/products` | 接受 `page`、`page_size`，返回商品和所属数据版本。默认每页 20 条，上限 100 条 |
| `POST /api/v1/products/search` | 在指定数据版本内执行混合召回和精排，返回带分数的商品和分页信息 |
| `GET /api/v1/products/{id}` | 返回商品、已收录评论数和所属数据版本。来源价格和观测时间可以为空 |

上述读取接口接受可选的 `dataset_version`。默认从可用的 MySQL 快照选取最近导入的真实版本，其次选取最近的构造版本。商品详情直链按商品所属版本查询，显式指定版本时核对其归属。搜索请求必须填入数据版本。页面标注构造数据的来源类型，数据库读取失败返回 503。

Milvus Standalone 2.6.26 和 PyMilvus 2.6.17 按官方兼容表配套。Compose 沿用该版本官方模板的 etcd、MinIO 与 Woodpecker 配置。MySQL、Redis 和 Milvus 的主机端口仅绑定到回环地址，etcd 和 MinIO 留在 Compose 网络中。 [Milvus 版本兼容表](https://milvus.io/docs/v2.6.x/release_notes.md) · [官方 Compose 模板](https://github.com/milvus-io/milvus/releases/download/v2.6.26/milvus-standalone-docker-compose.yml)

## W2 样例迁移与导入

准备好根目录的 `.env` 后，从根目录运行 `docker compose up -d --wait mysql`。再从 `backend/` 运行以下命令。

```powershell
uv sync --locked --all-groups
uv run --locked alembic upgrade head
uv run --locked alembic check
uv run --locked python -m pipelines.import_catalog --fixture
uv run --locked python -m pipelines.import_catalog --fixture
```

空库中第一次导入返回 `created`，第二次返回 `unchanged`。命令输出数据集版本、主键、样例类型和记录数。样例有 3 件构造商品、4 条构造评论，单独存于标记为 `synthetic` 的数据集。

以 `DATA_MODE=api` 启动应用后，Dashboard、商品列表及详情会读取导入的样例。页面显示构造样例标记、数据来源、版本及 SHA-256，时间缺失时显示「未知」。验收时可从 Dashboard 的「查看收录商品」进入同一数据版本。

用 `--input <本地文件路径>` 导入同结构的版本化 JSON，格式见[构造样例](backend/pipelines/fixtures/synthetic_pet_catalog.json)。入口接收最多 10 MiB 的单个文件。同一版本绑定源文件 SHA-256，文件内容变化时使用新版本。观测和评论时间需携带时区偏移，入库转换为 UTC。真实样本需具备来源和已核验的使用权限。

## 自动化验证

在 `backend/` 运行后端检查。最后一条需要先启动真实依赖容器并对测试库执行迁移，导入用例会写入单独版本的构造样例。

```powershell
uv run --locked ruff check .
uv run --locked ruff format --check .
uv run --locked pytest
uv run --locked pytest -m "integration and not model_weights"
```

在 `frontend/` 运行前端检查。E2E 使用构建产物和 Playwright 自带的 Chromium。

```powershell
npm run lint
npm run test
npm run build
npx playwright install --only-shell chromium
npm run test:e2e
```

对测试库完成迁移和样例导入后，用 `$env:CATALOG_DB_E2E = '1'` 启用真实 MySQL 浏览器用例。Playwright 会同时启动 FastAPI 和 Vite preview。

## W3 商品向量检索

启动 Compose 并按上面的 W2 命令导入构造样例后，在 `backend/` 运行以下命令。BGE-M3 CPU 推理依赖通过可选的 `bge` extra 安装，第一次建索引会获取固定 revision 的模型权重。

```powershell
uv sync --locked --extra bge
uv run --locked --extra bge python -m pipelines.product_vectors index --dataset-version fixture-pet-catalog-v1
uv run --locked --extra bge python -m pipelines.product_vectors search --dataset-version fixture-pet-catalog-v1 --query "自动喂食器" --currency USD --max-price-minor 5000
```

默认在 Milvus 中用两路 ANN 与 RRF 检索候选。用 `--mode dense` 或 `--mode sparse` 单独查看一路，输出会标注分数类型。可同时传 `--category`、`--marketplace`、`--currency` 及价格范围。价格参数使用该币种的最小单位，例如 USD 的 `5000` 代表 50 美元。价格范围需要指定币种，并排除未知价格。

用 `--mode rerank` 在 RRF 之后启用 CPU 精排。

```powershell
uv run --locked --extra bge python -m pipelines.product_vectors search --mode rerank --dataset-version fixture-pet-catalog-v1 --query "慢食喂食器" --marketplace US --currency USD --max-price-minor 5000
```

精排读取 MySQL 的商品标题、品牌、类目和描述，重新检查过滤条件后对候选打分。输出包含 `reranker_version` 和 `cross_encoder_logit` 分数类型。分数是未校准的相关性 logit。通过 `RETRIEVAL_FINAL_TOPK` 设置最终条数（默认 10），可选 `RERANKER_MIN_SCORE` 设置最低 logit。首次精排会获取固定修订的 BGE-Reranker-v2-m3 权重。有候选且模型不可用时，命令返回退出码 1 和错误信息。

集合名称绑定模型 revision 和编码配置，商品 ID 按数据版本和编码版本生成。对同一 MySQL 快照重新执行 `index` 会幂等写入。查询前会核对覆盖行数，索引缺失或存在未完成的写入时，命令会提示重新建索引。返回的商品明细从 MySQL 批量取回。

### 商品搜索 API

按上面的命令启动 Compose、导入并索引构造版本，然后在 `backend/` 以 `uv run --locked --extra bge uvicorn app.main:app` 启动服务。设置 `DATA_MODE=api` 即可查询已导入的构造版本。

```powershell
$body = @{
  query = '慢食喂食器'
  dataset_version = 'fixture-pet-catalog-v1'
  filters = @{ marketplace = 'US'; currency = 'USD'; max_price_minor = 5000 }
  page = 1
  page_size = 20
} | ConvertTo-Json
Invoke-RestMethod -Uri 'http://127.0.0.1:8000/api/v1/products/search' -Method Post -ContentType 'application/json; charset=utf-8' -Body $body
```

可选筛选支持 `category`、`marketplace`、`currency`、`min_price_minor` 和 `max_price_minor`。响应给出数据来源、模型版本及精排分数。分页在整个精排结果排序后执行，`total` 是最终 TopK 内的命中数。有效搜索无命中时返回 200、`items: []` 和 `total: 0`。超过最后一页时保留命中总数并返回空数组。

无效请求返回 `422 VALIDATION_ERROR`，未知数据版本返回 `404 NOT_FOUND`。依赖故障返回 503，可按 `error.code` 区分 `CATALOG_UNAVAILABLE`、`MILVUS_UNAVAILABLE`、`SEARCH_INDEX_NOT_READY`、`EMBEDDING_UNAVAILABLE` 和 `RERANKER_UNAVAILABLE`。离线 Dashboard 模式的搜索请求返回 `503 SEARCH_REQUIRES_API_MODE`。

商品中心可从 Dashboard 的「查看收录商品」进入选定版本。搜索词、筛选和页码保存在 URL 中，从商品详情返回后可继续浏览。搜索卡片显示精排分数，可展开查看模型版本。

### 检索验收

常规集成测试使用明确标注的手工向量和独立测试集合，可以离线复验两路召回、RRF 和过滤。固定模型权重用以下命令验证。第一条仅需 CPU 和权重缓存或 Hugging Face 访问。其余命令需要已迁移的测试 MySQL 和运行中的 Milvus，会导入构造商品并建立独立测试集合。

```powershell
uv run --locked --extra bge pytest -m model_weights -k cpu_encoding -rP
uv run --locked --extra bge pytest -m model_weights -k product_retrieval -rP
uv run --locked --extra bge pytest -m model_weights -k product_reranking -rP
uv run --locked --extra bge pytest -m model_weights -k product_search_api -rP
```

CPU 用例核对模型权重 SHA-256、FP32、dense 维度和 learned sparse 输出。检索与精排用例验证同一快照重复建索引、两路召回、RRF 分数、价格边界、精排 TopK 和模型错误。GitHub Actions 中可手动运行 **BGE-M3 CPU and Milvus** 工作流。

常规 Playwright 用例用明确标注的构造响应验证商品中心的加载、错误重试和分页。真实服务用例使用 `fixture-w3-reranker-pets-v1`。在测试库导入 `backend/tests/fixtures/synthetic_reranker_catalog.json` 并建立 Milvus 索引后，在已构建的 `frontend/` 中设置 `$env:PRODUCT_SEARCH_E2E = '1'`，再运行 `npm run test:e2e -- --grep @search-live --workers=1`。

### 商品检索评测

评测使用独立的构造商品版本 `fixture-w3-retrieval-benchmark-v1`，包含 25 件商品及 10 条英语和中文查询。相关性标注由 Codex 在运行前按商品文字编写，保存在独立文件中，尚无外部人工复核。每对查询与商品按直接满足、部分满足、无关或矛盾标为 2、1、0。标注文件中未列出的商品按 0 处理。 [构造商品](backend/evaluation/fixtures/product_retrieval_catalog.json) · [查询与标注](backend/evaluation/fixtures/product_retrieval_qrels.json)

启动测试 MySQL 和 Milvus 并完成测试库迁移后，从 `backend/` 运行以下命令。评测自动幂等导入构造版本，并使用专用集合建立索引。单独校验样例可运行 `uv run --locked python -m evaluation.product_retrieval --validate-only`。

```powershell
uv run --locked --extra bge python -m evaluation.product_retrieval --output w3-product-retrieval.json
```

四种方法共用整个商品池。关键词基线使用 BM25、简单英文切词和汉字双字切片。dense 和 hybrid 走 Milvus，精排复用 hybrid 的同一份候选。Recall@10 和 MRR 将等级 1 和 2 视为相关。NDCG@10 使用 `2^等级 − 1` 增益。MRR 在各方法最多 30 条的返回排名中计算。三个指标均对查询取等权平均。运行结果保存逐查询排名、指标、哈希、模型版本和 Git 提交。 [指标定义参考](https://ir-measur.es/en/latest/measures.html)

## W4 评论 ABSA 输出与证据位置

使用 `ReviewAbsaOutput.model_json_schema()` 获取结构，调用 `validate_review_absa(original, payload)` 验证结构化输出。每条评论返回 `aspects` 数组，每项包含 `aspect`、`normalized_aspect`、`sentiment`、`evidence`、`start`、`end` 和可空的 `severity`。隐式属性的 `aspect` 可为 `null`，无法确定的归一化标签或情感用 `unknown`，缺少可提取属性时使用空数组。严重程度仅用于负面，取 1–5，未标注时保留 `null`。

`original` 使用完整的 `reviews.content` 原文。`start` 和 `end` 以 Python Unicode 码点计数，零起点且左闭右开。例如 `🐾毛发很好清理。` 的 `[1, 7)` 对应 `毛发很好清理`。校验要求 `0 <= start < end <= len(original)`，并逐字比较 `original[start:end]` 和 `evidence`。留存原文的空格、组合字符及换行可维持偏移。 [Python 字符串与切片](https://docs.python.org/3.12/library/stdtypes.html#text-sequence-type-str)

在 `backend/` 运行 `uv run --locked pytest tests/test_review_absa.py -q` 可复验。样例为项目独立构造的评论与参考标注。 [样例文件](backend/evaluation/fixtures/review_absa_synthetic_v1.json)

### LLM 抽取

在项目根目录的本地 `.env` 中显式设置 `LLM_PROVIDER=openai_compatible`、`LLM_BASE_URL`、`LLM_MODEL` 及远端服务的 `LLM_API_KEY`。可用 `LLM_MODEL_VERSION` 记录部署版本。基础 URL 可含版本路径，适配器会追加 `/chat/completions`。配置的模型需支持 JSON 对象模式及 `max_tokens`。远端使用 HTTPS，回环端点允许 HTTP。 [JSON 对象协议](https://api-docs.deepseek.com/guides/json_mode/)

在 `backend/` 通过标准输入传入 UTF-8 评论。以下命令可在 Bash 或 Windows CMD 中运行，文件重定向会保留原文的换行和空格。

```text
uv run --locked python -m pipelines.extract_review_absa --stdin < review.txt
```

配置默认停用。超时、输出 token 上限、评论长度及实例并发可在 `.env` 调整。成功输出经原文验证的 `aspects` 与提示词版本。遇到限流、拒答、截断、非 JSON 输出或证据不符时，命令返回错误码和非零退出码。用 `uv run --locked pytest tests/test_absa_llm.py -q` 可在离线环境检查完整的构造响应与异常用例。

### ABSA 评测

在 `backend/` 中执行构造回放。报告保存到 Git 忽略的数据目录，包含数据和回放哈希、提示词版本、Git 提交、逐评论计数及错误示例。

```powershell
uv run --locked python -m evaluation.review_absa --fixture --output ../data/evaluation/w4-absa-fixture.json
```

抽取 Micro-F1 按评论精确匹配 `normalized_aspect` 和原文区间，重复预测只可命中一次同一标注。情感 Macro-F1 在相同匹配键上加入情感标签，按参考或预测中出现的类别等权平均。证据通过率以结构有效的候选证据为分母。任一证据失败会拒绝该条评论的整份预测，漏提仍计入 F1。延迟从开始调用到完成结构及证据核验，包含失败请求，分别报告 P50 和 P95。

使用已授权的推理端点时，将 `--fixture` 换成 `--live <BENCHMARK.json>`。数据文件使用同一评论及标注结构，并提供 `human_reviewed: true`、人工复核记录标识 `review_record` 和每条评论所属的 `product_group`。使用按商品隔离的独立测试组，确认端点可以接收该批评论。报告以匿名样例 ID 和区间定位错误。

[项目设计](docs/GlobalScout_AI_Design.md) · [进度与验证记录](docs/progress.md)
