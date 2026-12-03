# 开发进度

## W1 · 2026-12-02

### 验收范围

- 锁定 Python、Node 和项目依赖，可在本机启动 API 和 Dashboard。
- 提供 MySQL、Redis、Milvus Standalone Compose 配置，校验真实连接的 readiness 契约。
- Dashboard 在 375、1280、1440px 下可用，能展示加载、空态、错误和显式构造样例。
- 自动化检查覆盖后端、前端以及有 Docker 的环境中的依赖联调。

### 已交付

- 在现有设计目录中初始化 Git。保留原始 `AGENTS.md` 与设计文档。
- 根 Compose 固定 MySQL 8.4.13.1、Redis 7.4.12 和 Milvus 2.6.26。Milvus 使用同版本官方模板配套的 etcd、MinIO 与 Woodpecker，Python SDK 固定为 PyMilvus 2.6.17。命名卷持久化，发布端口仅绑定回环地址。开发环境通过 Vite 同源代理，Nginx 全栈部署按设计的 W12 路线执行。 [Milvus 版本兼容表](https://milvus.io/docs/v2.6.x/release_notes.md)
- FastAPI 提供 liveness、真实依赖 readiness 与 Dashboard 摘要。默认数据为空，显式开启的构造样例含 8 条商品、12 条评论、4 个类目。服务状态在两种模式下均来自实际探测。
- Vue 3、Vite、JavaScript、CSS3、Vue Router、Pinia、Axios、Element Plus 和 ECharts 实现工作台。包含桌面折叠导航、移动抽屉、浅色及深色主题、本地服务状态、数据来源和有数据时的类目图表。图标使用 Lucide 的 Vue 包 `@lucide/vue`。
- GitHub Actions 已配置锁文件安装、Ruff、pytest、ESLint、Prettier、Vitest、生产构建、Playwright 与三项依赖联调。

### 实际验证

| 检查 | 命令或方法 | 结果 |
| --- | --- | --- |
| 后端安装 | `uv sync --locked --all-groups --link-mode copy` | 通过 |
| 后端质量 | `uv run --locked ruff check .`、`uv run --locked ruff format --check .` | 通过 |
| 后端单测 | `uv run --locked pytest` | 6 通过，1 个真实联调用例按默认选项排除 |
| 联调用例发现 | `uv run --locked pytest --collect-only -m integration` | 选中 1 个真实依赖用例 |
| 前端安装与质量 | `npm ci --no-fund --no-audit`、`npm run lint`、`npm run test`、`npm run build` | 均通过，2 项组件测试通过 |
| 前端 E2E | `npm run test:e2e -- --config=node_modules/.cache/globalscout-playwright-edge.mjs` | 5 项通过。临时配置使用主机的 Edge 106，覆盖 375、1280、1440px、键盘关闭抽屉、侧栏折叠、主题持久化、样例图表和失败重试 |
| 本机冒烟 | Uvicorn、Vite dev/preview、HTTP 请求和浏览器 | 默认 API 摘要返回空态。构造样例模式通过同源代理返回正确记录。依赖离线时 live 返回 200，ready 返回 503。真实 API 驱动的 375、1440px 样例图表渲染成功，页面无横向溢出 |
| Compose 静态检查 | `docker-compose --env-file .env.example config --quiet` 和 JSON 配置核对 | 通过。使用独立 Compose v5.8.1 校验 5 个服务、5 个命名卷、3 个回环端口映射以及 MinIO 与 Milvus 的凭据映射 |
| CI 语法 | `actionlint -color` | 通过 |
| 前端运行时依赖审计 | `npm audit --omit=dev --audit-level=high --fetch-retries=0 --fetch-timeout=12000` | npm 报告 0 个漏洞 |
| Git 与配置检查 | `git diff --check`、忽略规则和凭据格式扫描 | 通过。原始指令和设计文件的 SHA-256 与任务启动时一致 |

W1 工程验收通过。提交 `5388a4c` 的 GitHub Actions 启动了 Compose 容器，通过真实 MySQL、Redis 和 Milvus 的 `pytest -m integration`。前端 CI 通过 lint、单测、生产构建和 Chromium E2E。本机 Compose 仍缺少 Docker Engine，本机浏览器检查使用了已安装的 Edge。 [W1 GitHub Actions 验收记录](https://github.com/dsj221/Product-Selection/actions/runs/46833392932)

### 数据来源核对

Amazon Reviews 2023 仍是首个候选历史数据源。McAuley Lab 说明其无法为这份数据指定许可证。W1 使用项目自建构造样例。真实样本的本地使用及再分发权限是 W2 数据准入待确认项。 [数据发布方说明](https://huggingface.co/datasets/McAuley-Lab/Amazon-Reviews-2023/discussions/1)

Dashboard 横幅使用内置 imagegen 生成，交付文件为 `frontend/src/assets/dashboard-globe.webp`。生成提示词如下。

> Use case: stylized-concept. Asset: wide decorative masthead for a premium enterprise SaaS called GlobalScout AI. A three-dimensional globe with geographic continents traced in crisp tiny periwinkle light points and fine latitude lines, with just two understated orbital paths. Wide landscape composition. Globe on the far right with enough top and bottom room for cropping, left two thirds a very dark uniform indigo (#17173c) with lots of quiet negative space for live HTML typography. Midnight indigo and restrained blue-violet only, subtle realistic lighting, polished product-art direction. No text, no letters, no logos, no charts, no statistics, no watermarks.

## W2 · 首个切片验收通过 · 2026-12-02

已建立 `datasets`、`products` 和 `reviews` 的 SQLAlchemy 模型与 Alembic 初始迁移 `0001_catalog`。导入命令 `python -m pipelines.import_catalog` 接受本地版本化 JSON 或显式选择的构造样例。每个版本绑定源文件 SHA-256，整组记录在一个事务中写入。同一版本的相同文件重跑时保留原记录，同一版本的不同文件会被拒绝。

### 实际验证

| 检查 | 命令或环境 | 结果 |
| --- | --- | --- |
| 本地后端质量 | `uv run --locked ruff check .`、`uv run --locked ruff format --check .`、`uv run --locked pytest` | Ruff 通过，12 项单测通过 |
| 本地离线迁移 | `uv run --locked alembic upgrade head --sql` | 成功生成三张表的 MySQL DDL |
| 真实 MySQL 迁移 | CI 中的 `uv run --locked alembic upgrade head`、`uv run --locked alembic check` | 在 MySQL 8.4.13 成功应用 `0001_catalog`，Alembic 未检测到待生成的变更 |
| 连续两次实际导入 | CI 中的 `uv run --locked pytest -m integration -rP` | 2 项集成用例通过。两次基于同一合成文件导入，结果为 `created → unchanged`，行数为数据集 `1 → 1`、商品 `3 → 3`、评论 `4 → 4` |

用例核对了主键和商品更新时间保持一致、MySQL 拒绝孤立评论、缺失价格和币种及观测时间保留为 `NULL`、带偏移时间转换为 UTC、评论原文和哈希保持一致，以及冲突文件未覆盖现有版本。本机没有可用的 Docker Engine，本次真实数据库验收在 GitHub Actions 中完成。集成日志有一条来自 W1 readiness 用例的 Starlette `TestClient` 参数弃用提示。 [W2 CI 记录](https://github.com/dsj221/Product-Selection/actions/runs/46836390774)

## W2 · 数据读取与溯源切片验收通过 · 2026-12-02

### 数据准入核验

| 候选来源 | 已核实的时间信息 | 本项目使用决定 |
| --- | --- | --- |
| Amazon Reviews’23 的 `Pet_Supplies` | 2023 年收集。发布页给出的全数据集交互区间为 1996 年 5 月至 2023 年 9 月，宠物子集的具体文件快照时间待核实 | 发布方说明其无法授予许可证。本轮未取得足以覆盖本地使用和展示的授权，未获取文件，SHA-256 待核实。 [数据发布页](https://amazon-reviews-2023.github.io/) · [发布方许可说明](https://huggingface.co/datasets/McAuley-Lab/Amazon-Reviews-2023/discussions/1) |
| Amazon ESCI | 文档描述两套搜索评测规模，未核实到可用于本阶段的宠物商品与评论快照 | 字段提供商品文本和查询相关性标注，缺少评论及价格观测字段。保留为搜索评测候选，未获取文件，SHA-256 待核实。 [原始仓库字段说明](https://github.com/amazon-science/esci-data#usage) |

本轮使用项目自建的 [宠物用品构造样例](../backend/pipelines/fixtures/synthetic_pet_catalog.json)，数据集版本为 `fixture-pet-catalog-v1`。源文件的 SHA-256 为 `965639741d4e8dbe5f93767c4b2f8218dcd79490ebbffc454ee40528cb1207e7`。文件首次入库前的 Git 记录时间为 2026-12-02 15:45:05（UTC+08:00）。样例未声明数据获取时间，文件中的最新商品观测时间为构造值 `2025-05-03T04:34:56.123456Z`。

### 已交付

- Dashboard 改为从 MySQL 汇总所选版本的商品、评论和类目，商品列表支持分页，详情查询与列表绑定同一版本。直接打开商品详情时可读取该商品所属版本。
- 三处页面展示数据集名称、版本、来源类型、获取时间和源文件哈希。Dashboard 额外显示最新商品观测，商品详情保留未知价格和时间。MySQL 读取失败时返回 503 并显示重试界面。

### 实际验证

| 检查 | 命令或环境 | 结果 |
| --- | --- | --- |
| 后端质量 | `uv run --locked ruff check .`、`uv run --locked ruff format --check .`、`uv run --locked pytest` | Ruff 通过，14 项单测通过 |
| 前端质量 | `npm run lint`、`npm run test`、`npm run build` | 检查与构建通过，2 项单测通过 |
| 真实 MySQL API 联调 | CI 中的 `uv run --locked alembic upgrade head`、`uv run --locked alembic check`、`uv run --locked pytest -m integration -rP` | 3 项集成用例通过。API 返回 3 件商品、4 条评论及 2 个类目，数据库哈希与源文件一致 |
| 浏览器端到端 | CI 中的 `CATALOG_DB_E2E=1 npm run test:e2e` | Chromium 9 项通过。其中 3 项通过真实 FastAPI 和 MySQL 验证 375、1280、1440px 下的版本跳转、分页、溯源和详情空值 |

本机使用 Edge 完成 6 项浏览器检查和列表、详情的视觉检查。真实 MySQL 浏览器用例在 GitHub Actions 执行。真实宠物用品样本仍待授权，当前验收适用于构造版本的工程链路。 [W2 CI 记录](https://github.com/dsj221/Product-Selection/actions/runs/46839168419)

## W3 · 商品混合检索首个切片 · 2026-12-02

### 已交付

- 使用 Milvus Standalone 2.6.26 和 PyMilvus 2.6.17 建立逻辑集合 `product_text_v1`，物理集合按向量版本隔离。dense 字段使用 1024 维向量和 HNSW + COSINE，learned sparse 字段使用 SPARSE_INVERTED_INDEX + IP。两路分别可查，混合查询由 Milvus 的 `RRFRanker` 融合。
- BGE-M3 编码器使用固定模型修订 `5617a9f61b028005a4858fdac845db406aefb181` 和 FlagEmbedding 1.4.2，一次编码输出归一化 dense 向量和 learned sparse 权重。CPU 依赖通过锁定的可选组 `bge` 安装。 [BGE-M3 模型说明](https://huggingface.co/BAAI/bge-m3)
- 两路共用同一组参数化过滤，始终限定数据集和向量版本，可按类目、站点、币种和价格区间筛选。价格使用币种最小单位，有价格条件时排除未知价格。通过 `pipelines.product_vectors` 建索引和查询，使用稳定商品 ID 批量写入，并从 MySQL 批量读取命中的原始商品。

### 实际验证

| 检查 | 命令或环境 | 结果 |
| --- | --- | --- |
| 本地后端质量 | `uv run --locked ruff check .`、`uv run --locked ruff format --check .`、`uv run --locked pytest` | Ruff 通过，26 项单测通过 |
| 真实 Milvus 两路召回和过滤 | CI 中的 `uv run --locked pytest -m integration -rP` | 共 5 项集成通过。手工构造向量的 dense 召回 `[1, 3]`，sparse 召回 `[2, 3]`，RRF 首位为 `3`。类目、站点、币种和价格组合过滤仅命中 `[3]`。覆盖异版本隔离、未知价格、upsert、删除和重建 |
| MySQL → Milvus → MySQL | 同一 CI 集成批次，使用 W2 的 3 件构造商品和确定性测试向量 | 索引与回表通过，核对了来源价格、未知价格和数据版本 |
| 前端回归 | CI 中的 `npm run lint`、`npm run test`、`npm run build`、`npm run test:e2e` | 代码检查和构建通过，2 项组件测试和 9 项 Chromium E2E 通过 |
| BGE-M3 CPU 环境 | `uv sync --locked --extra bge` 及可选组导入检查 | 安装和导入通过。本机模型权重下载未完成，直连 Hugging Face 请求超时，真实权重编码待验证 |

本机无 Docker Engine，真实服务验收由 GitHub Actions 执行。召回断言使用了明确标注的手工向量版本 `synthetic-w3-vectors-v1`。本轮验收覆盖检索行为，BGE-M3 的真实召回质量仍需评测。 [构造向量样例](../backend/tests/fixtures/synthetic_product_vectors.json) · [W3 CI 记录](https://github.com/dsj221/Product-Selection/actions/runs/46842380031)

### 后续待办

- 完成固定 BGE-M3 权重的 CPU 编码冒烟，使用真实模型输出验证索引和检索，再按设计推进精排、搜索 API、前端接入和评测基线。真实宠物用品样本沿用 W2 的权限核验流程。

## W3 · 固定 BGE-M3 权重与真实 Milvus 验收 · 2026-12-03

### 已交付

- 增加独立的 **BGE-M3 CPU and Milvus** 工作流。先在 CPU 上验证模型权重和编码输出，再以离线模型缓存运行真实 MySQL 和 Milvus 检索验收。常规 CI 继续跑无需下载模型的集成测试。
- 模型加载与缓存校验共用同一份推理文件清单。加载前检查主模型和两个投影头文件，避免 FlagEmbedding 在投影头缺失时以随机权重继续。

### 实际验证

| 检查 | 命令或环境 | 结果 |
| --- | --- | --- |
| 固定权重与 CPU 编码 | CI 中的 `uv run --locked --extra bge pytest -m model_weights -k cpu_encoding -rP` | 1 项通过。使用 `BAAI/bge-m3` 修订 `5617a9f61b028005a4858fdac845db406aefb181`、FlagEmbedding 1.4.2、PyTorch 2.15.0+cpu，核对主权重与两个投影头的 SHA-256 和全部模型参数的 CPU/FP32 类型。3 个构造商品标题和 1 个查询生成 4 条归一化的 1024 维 dense 向量，learned sparse 非零词元数依次为 `[7, 8, 6, 5]` |
| 真实 MySQL → Milvus → MySQL | CI 中的 `uv run --locked --extra bge pytest -m model_weights -k product_retrieval -rP` | 1 项通过。Milvus Standalone 2.6.26 使用真实模型输出，对 3 件构造商品建索引两次，覆盖数均为 3。查询「慢食喂食器」时，dense、sparse、RRF 均按加拿大站、美国站顺序返回两件样例，RRF 分数逐条用两路名次复算通过 |
| 价格与属性过滤 | 上述真实模型检索用例 | 类目「喂食与饮水」、美国站、USD、价格下限和上限均为 3995 美分时，三种模式均只命中美国站样例，回表价格为 39.95 美元。将上限降至 3994 美分时无结果。加拿大站样例在仅有类目、站点和币种约束时可召回，加上价格上限后被排除 |
| 常规回归 | 本机与 CI 的 Ruff、pytest、actionlint，CI 的前端 lint、单测、生产构建和 E2E | Ruff 和本机工作流语法检查通过，26 项后端单测通过。常规 CI 的 5 项服务集成、2 项前端单测、9 项 Chromium E2E 和前端构建通过 |

使用项目自建的 `fixture-pet-catalog-v1`。模型权重来自发布方的固定修订，商品和查询均为构造记录，结果用于验证检索链路和过滤行为。主权重 `pytorch_model.bin` 的实测 SHA-256 为 `b5e0ce3470abf5ef3831aa1bd5553b486803e83251590ab7ff35a117cf6aad38`。 [权重来源](https://huggingface.co/BAAI/bge-m3/tree/5617a9f61b028005a4858fdac845db406aefb181) · [构造商品](../backend/pipelines/fixtures/synthetic_pet_catalog.json) · [真实模型验收](https://github.com/dsj221/Product-Selection/actions/runs/47009422693) · [常规回归](https://github.com/dsj221/Product-Selection/actions/runs/47009422665)

本机 Hugging Face 直连重试超时，备用下载主权重较慢。CI 完成固定权重编码和真实服务验收后停止了本机下载。本机仍无 Docker Engine。

### 下一阶段验收标准

- 在真实混合召回和 MySQL 回表之上接入固定版本的 BGE-Reranker-v2-m3，验证候选排序、TopK、硬条件保持以及模型不可用时的错误行为。搜索 API、前端和独立相关性评测按 W3 后续切片推进，真实宠物用品样本仍待授权。

## W3 · 商品候选 CPU 精排验收 · 2026-12-03

### 已交付

- `pipelines.product_vectors search --mode rerank` 执行 Milvus RRF 混合召回，批量读回 MySQL 商品和描述，复核类目、站点、币种及价格约束，再以 BGE-Reranker-v2-m3 对查询和商品文本配对打分。CPU 推理在线程中运行。
- 输出包含精排模型版本和 `cross_encoder_logit` 分数类型。按 logit 降序排序，同分保留 RRF 顺序。最终 TopK 默认 10，可配置，最低 logit 阈值默认关闭。

### 实际验证

| 检查 | 命令或环境 | 结果 |
| --- | --- | --- |
| 固定权重与 CPU 推理 | CI 中的 `uv run --locked --extra bge pytest -m model_weights -k product_reranking -rP` | 1 项通过。以 PyTorch 2.15.0+cpu 和 Transformers 5.24.1 加载固定修订 `953dc6f6f85a1b2dbfca4c34a2796e7dde08d41e`，核对参数的 CPU/FP32 类型及 `model.safetensors` 的 SHA-256 `d9e3e081faff1eefb84019509b2f5558fd74c1a05a2c7db22f74174fcedb5286` |
| 排序与 TopK | 同一用例，真实 Milvus 2.6.26 和 MySQL（镜像 `mysql:8.4.13.1`），构造版本 `fixture-w3-reranker-pets-v1` | 查询带凸起迷宫结构的碗。RRF 返回迷宫碗、定时喂食器、猫用慢食碗。TopK 设为 2 后，精排返回迷宫碗（logit 3.0203）与定时喂食器（−6.8890），两者顺序一致。CLI 同样返回 2 条及版本、分数类型 |
| 精排过滤 | 同一用例 | `Feeding`、美国站、USD 和精确 3995 美分只返回迷宫碗，MySQL 回表价格为 39.95 美元。上限 2994 美分无结果。加拿大站 CAD 样例的价格未知，带价格上限时被排除。单测验证 MySQL 回表不匹配的候选在打分前剔除 |
| 模型不可用 | 同一用例，对精排快照下载注入缺失错误 | 有候选时 CLI 返回退出码 1，stderr 报告无法加载权重，stdout 无结果。过滤后无候选时直接返回空列表 |
| 常规回归 | 本地 `uv run --locked ruff check .`、`uv run --locked ruff format --check .`、`uv run --locked pytest`、`actionlint` 和 CI | 27 项后端单测、5 项常规服务集成、3 项固定模型验收通过，前端 lint、构建、2 项单测和 9 项 Chromium E2E 通过 |

构造样例中的否定反例可复现。查询「哪款喂食器能减慢狗吞咽干粮」时，描述明确写着不会减慢进食的定时喂食器获得 logit 4.4229，高于正确候选迷宫碗的 −0.3098。已保留此查询，供后续独立相关性评测。本机无 Docker Engine，真实模型与两项服务的验收在 CI 完成。 [模型发布方](https://huggingface.co/BAAI/bge-reranker-v2-m3) · [构造商品](../backend/tests/fixtures/synthetic_reranker_catalog.json) · [真实模型验收](https://github.com/dsj221/Product-Selection/actions/runs/47013378884) · [常规回归](https://github.com/dsj221/Product-Selection/actions/runs/47013378620)

### 下一阶段验收标准

- 搜索 API 复用召回与精排服务，验收版本、筛选、排序、空结果与依赖错误契约。随后接入搜索界面，并用独立标注样本测量精排效果。真实宠物用品样本仍待授权。

## W3 · 商品搜索 API 验收 · 2026-12-03

### 已交付

- `POST /api/v1/products/search` 接受查询、显式数据版本、结构化筛选及分页参数。复用 BGE-M3、Milvus RRF、MySQL 批量回表和 BGE-Reranker-v2-m3 CPU 精排。响应携带数据来源、SHA-256、模型版本和 `cross_encoder_logit`。
- 排序完成后分页，`total` 表示最终 TopK 内的命中数。未知数据版本和依赖故障使用统一错误响应及请求 ID。

### 实际验证

| 检查 | 命令或环境 | 结果 |
| --- | --- | --- |
| 版本与溯源 | CI 中的 `uv run --locked --extra bge pytest -m model_weights -k product_search_api -rP`，FastAPI 测试客户端、真实 MySQL 和 Milvus、固定 CPU 权重 | 1 项通过。两个构造版本 `fixture-w3-reranker-pets-v1` 和 `fixture-pet-catalog-v1` 共用集合，按版本返回各自的商品和文件哈希，标记为 `synthetic`。未知版本返回 `404 NOT_FOUND` |
| 排序与分页 | 同一 API 用例，TopK 为 2、每页 1 条 | 第一页为迷宫碗（logit 3.0203），第二页为定时喂食器（−6.8890），第三页为空，三页 `total` 均为 2 |
| 过滤与空结果 | 同一 API 用例 | 类目 `Feeding`、美国站、USD、3995 美分的精确范围只返回迷宫碗。加拿大站未知价格的样例在给定价格上限时被排除，返回 200、空数组和 `total: 0` |
| 依赖错误 | 同一 API 用例，向不监听的端口发起真实连接、访问缺失集合、注入模型异常 | 核验 503 及 `CATALOG_UNAVAILABLE`、`MILVUS_UNAVAILABLE`、`SEARCH_INDEX_NOT_READY`、`EMBEDDING_UNAVAILABLE`、`RERANKER_UNAVAILABLE`。响应请求 ID 与响应头一致 |
| 校验与回归 | 本机 Ruff、`uv run --locked pytest`、OpenAPI 和 `actionlint`，GitHub Actions | 35 项后端单测、5 项常规服务集成和 4 项固定模型验收通过，前端任务通过。单测覆盖 422 参数校验和离线 Dashboard 模式下的 503。OpenAPI 文档声明 200、404、422 和 503 |

本机无 Docker Engine，真实依赖与固定权重的 API 验收在 GitHub Actions 完成。构造样例用于验证 API 契约。真实样本授权和独立相关性评测仍待推进，上一切片记录的否定描述误判仍是评测用例。 [搜索 API 及复验命令](../README.md#商品搜索-api) · [真实模型与 API 验收](https://github.com/dsj221/Product-Selection/actions/runs/47015150590) · [常规回归](https://github.com/dsj221/Product-Selection/actions/runs/47015150872)

### 下一阶段验收标准

- 商品中心接入搜索 API，在选定数据版本下验证搜索和筛选、分页、结果来源与分数、加载、空态、故障重试以及桌面和移动端布局。

## W3 · 商品中心搜索验收 · 2026-12-03

### 已交付

- 商品中心在所选数据版本内调用 `POST /api/v1/products/search`。支持关键词、类目、站点、币种和价格范围。URL 保留搜索条件和页码，修改条件后回到第一页，从详情返回时恢复搜索结果所在页。
- 搜索结果展示数据来源、版本、SHA-256 和精排分数，可展开查看模型版本。加载中显示占位，空结果提供调整筛选的提示。请求失败显示错误原因和可用的请求 ID，重试沿用已提交的条件。

### 实际验证

| 检查 | 命令或环境 | 结果 |
| --- | --- | --- |
| 构造响应与交互 | 本机 Edge 106，`npm run test:e2e -- --config=node_modules/.cache/globalscout-playwright-edge.mjs --workers=2` | 9 项通过，6 项依赖真实服务的用例在本机跳过。新增 375、1280、1440px 三项覆盖价格筛选校验、键盘提交、加载占位、503 后原条件重试、来源和正负分数、分页、详情返回、空态、清除搜索及页面无横向溢出 |
| 真实浏览器搜索 | CI 中 `PRODUCT_SEARCH_E2E=1`、`npm run test:e2e -- --grep @search-live --workers=1` | Chromium 三个宽度各 1 项通过。真实 FastAPI、MySQL、Milvus 和固定 CPU 权重为 `fixture-w3-reranker-pets-v1` 建立 3 件构造商品的索引。迷宫碗排第一，第二页为定时喂食器。精确筛选 3995 美分仅命中迷宫碗，预算低于两件美国站样例时返回空态 |
| 常规回归 | 本机与 CI 的 `npm run lint`、`npm run test`、`npm run build`，CI 的 Playwright 与后端测试 | 代码检查、生产构建、2 项前端单测和本机 `actionlint` 通过。CI 通过 12 项常规 Chromium 用例、35 项后端单测、5 项常规服务联调及 4 项固定模型验收 |

本机无 Docker Engine。真实浏览器搜索在 CI 完成，加载和错误重试使用可重复的构造响应测试。真实宠物商品样本仍待授权，当前结果用于工程验收。 [浏览器真实服务记录](https://github.com/dsj221/Product-Selection/actions/runs/47017165159) · [常规回归](https://github.com/dsj221/Product-Selection/actions/runs/47017165074)

### 下一阶段验收标准

- 建立独立标注的商品检索评测集，固定数据版本、候选池与模型版本，实际对照关键词、dense、hybrid 和 hybrid + 精排，记录指标及已知否定描述误判。

## W3 · 商品检索评测基线 · 2026-12-03

### 已交付与评测口径

- `w3-synthetic-product-retrieval-v1` 使用独立构造版本 `fixture-w3-retrieval-benchmark-v1`，固定 25 件候选商品和 10 条英中文查询。相关性标注由 Codex 在运行前编写并单独冻结，等级 2、1、0 对应直接满足、部分满足、无关或矛盾。标注中未列出的商品计 0。
- 固定 BGE-M3 修订 `5617a9f`、BGE-Reranker-v2-m3 修订 `953dc6f`、PyMilvus 2.6.17 与 CPU FP32 配置。关键词使用 BM25（k1=1.2、b=0.75），其他方法使用真实 Milvus 与 MySQL。精排和 hybrid 共享同一次 RRF 的候选，RRF k=60。保留最多 30 位用于 MRR，另外在前 10 位计算 Recall 和 NDCG。相关阈值为等级 1，NDCG 增益为 `2^等级 − 1`，全部指标按查询等权平均。
- 商品文件 SHA-256 为 `3aa90e315b88bd6b11807704157bd9528f7c32106fc7e91f06a43a817c0bd60b`。标注文件 SHA-256 为 `ddc0ec35432e5624f235bf7460f525b5f4c77d1afea9d38fe176b50d47fc125a`。评测执行提交为 `687251d71c2718b22062c85df4bead42d6bcd191`，无需随机抽样。 [商品文件](../backend/evaluation/fixtures/product_retrieval_catalog.json) · [查询和标注](../backend/evaluation/fixtures/product_retrieval_qrels.json)

### 实测结果

| 方法 | Recall@10 | NDCG@10 | MRR |
| --- | ---: | ---: | ---: |
| 关键词 BM25 | 0.9000 | 0.8245 | 0.8000 |
| Dense | 1.0000 | 0.9418 | 0.9500 |
| Hybrid（RRF） | 1.0000 | 0.9252 | 0.9500 |
| Hybrid + 精排 | 1.0000 | 0.9657 | 0.9500 |

CI 使用 `uv run --locked --extra bge python -m evaluation.product_retrieval --output <结果路径>` 执行。运行产物包含逐查询排名、分数、指标和版本清单。本机 `--validate-only`、Ruff、39 项后端单测和 `actionlint` 通过。本机 BM25 复算与 CI 一致。本机无 Docker Engine，实测在 CI 完成。CI 另通过 5 项常规服务集成、4 项固定模型回归、12 项常规 Chromium 用例及 3 项真实搜索浏览器用例。 [CI 运行](https://github.com/dsj221/Product-Selection/actions/runs/47019202185) · [逐查询结果](https://github.com/dsj221/Product-Selection/actions/runs/47019202185/artifacts/15678562107)

### 否定误判与局限

- 查询 `dog-slow-negation` 要求减慢狗吞咽干粮。四种方法均将明确写着不会减慢进食的定时喂食器 `FEED-TIMER`（等级 0）排在第 1 位，首个相关商品均在第 2 位。精排提高了本样例的 NDCG@10，该误判仍然存在。
- 候选池和查询规模较小，Top10 已覆盖商品池的 40%。商品与标注均为构造，尚无外部人工复核和真实商品授权。关键词的简单英文切词和汉字双字切片也限制了跨语言匹配。当前结果用于工程基线，真实相关性和索引规模下的效果仍待评测。

### 下一阶段验收标准

- W4 建立评论 ABSA 输出结构和原文位置验证，以独立评论标注验证属性、情感及证据片段。后续在取得许可并完成独立人工复核后，扩充商品检索评测集，继续跟踪否定误判。

## W4 · 评论 ABSA 输出与原文位置校验 · 2026-12-03

### 已交付

- 新增 Pydantic ABSA 输出结构，单条评论可包含多个属性。保留显式与隐式属性、正面、中性、负面、未知情感、未知归一化标签及空数组。严重程度仅用于负面，接受 1–5 或空值。
- `validate_review_absa` 使用原始评论验证 `0 <= start < end <= len(original)` 与 `original[start:end] == evidence`。偏移从 0 开始，使用 Python Unicode 码点和左闭右开区间。越界和原文不匹配分别返回可区分的错误码及位置。

### 实际验证

| 检查 | 命令 | 结果 |
| --- | --- | --- |
| 独立构造评论与证据校验 | `uv run --locked pytest tests/test_review_absa.py -q` | 30 项通过。8 条评论的 12 段标注证据逐字匹配，覆盖 5 条正面、2 条中性、4 条负面、1 条未知属性情感记录，以及同一短语的两处位置、隐式属性和无属性结果 |
| Unicode 与非法输出 | 同一专项测试 | 保留前后空格、LF 与 CRLF、中文、emoji 及组合字符。拒绝越界、错位、UTF-8 字节偏移、UTF-16 单元偏移、改变原文的清洗或归一化，以及非法情感和严重度 |
| 后端回归 | `uv run --locked ruff check .`、`uv run --locked ruff format --check .`、`uv run --locked pytest` | Ruff 与格式检查通过，69 项单测通过 |

样例版本 `w4-absa-synthetic-v1`，SHA-256 为 `bca1b783b91b670f92b28e6e3324f059a3bfddff9a11ca6fa31e1b799a1396f3`。评论与标注由 Codex 独立构造，尚无外部人工复核。本切片的校验可离线运行。模型抽取准确率和真实评论上的表现仍待评测。 [复验说明](../README.md#w4-评论-absa-输出与证据位置) · [样例文件](../backend/evaluation/fixtures/review_absa_synthetic_v1.json)

### 下一阶段验收标准

- 接入可配置的 LLM adapter，使用同一输出结构和原文校验。以独立人工复核的评论标注验证抽取、情感与证据对齐，并记录实际准确率和错误样例。

## W4 · 评论 ABSA 的 LLM 适配器 · 2026-12-03

### 已交付

- 接入可配置的 OpenAI-compatible Chat Completions 适配器和 `pipelines.extract_review_absa` 命令。模型、版本记录、端点、超时、输出 token 上限、评论长度与实例并发从环境配置。配置默认停用。
- 固定提示词版本 `review-absa-v1`，以独立的用户消息传递未经清洗的原文。返回 JSON 复用 `ReviewAbsaOutput` 与 Python Unicode 原文位置校验。服务错误、格式错误和证据错位有明确错误码。失败时返回错误并结束本次调用。

### 实际验证

| 检查 | 命令或环境 | 结果 |
| --- | --- | --- |
| 构造评论协议与标签 | `uv run --locked pytest tests/test_absa_llm.py -q`，以 HTTPX MockTransport 回放 `w4-absa-synthetic-v1` | 36 项通过。8 条评论和 12 段证据通过协议、结构与原文校验，属性和情感逐项匹配参考标注 |
| 异常与边界 | 同一专项套件 | 验证停用及配置缺失、端点守卫、超时、并发上限、429、服务异常、拒答、截断、空或非法 JSON、超大响应及证据错位。失败用例未返回部分提取结果 |
| CLI 与真实 HTTP 传输 | 本机回环 HTTP 构造端点，运行 `python -m pipelines.extract_review_absa --stdin` | 8 条评论及 12 段证据通过。模拟拒答、非法 JSON、证据错位均退出 1，并按错误码返回。停用配置退出 1，回环端点未收到请求 |
| 后端回归 | `uv run --locked ruff check .`、`uv run --locked ruff format --check .`、`uv run --locked pytest` | Ruff 与格式检查通过，105 项单测通过 |

本轮使用预先标注的构造响应。工作区缺少已配置的外部推理端点和凭据，实际服务商兼容性及模型抽取准确率待测。独立标注仍待人工复核。 [配置与复验命令](../README.md#llm-抽取) · [构造评论](../backend/evaluation/fixtures/review_absa_synthetic_v1.json)

### 下一阶段验收标准

- 在有授权的推理端点上用人工复核评论建立抽取及情感基线，记录证据校验通过率、模型错误和实际延迟。评论列表和证据展示复用已校验的输出。

## W4 · ABSA 评测脚本与构造回放 · 2026-12-03

### 准入核验

检查了工作区的 LLM 配置键、现有评测文件和人工复核记录。未找到已配置且获授权的推理端点，也未找到经人工复核的独立评论标注。实跑模式会先检查人工复核记录和商品分组。本机尝试将未复核的构造标注作为实跑输入，程序退出 2，未创建报告。

### 实际验证

在提交 `738bc4779f2c8eaa49a906cd97541380b7f48862` 的干净工作区运行 `uv run --locked python -m evaluation.review_absa --fixture --output ../data/evaluation/w4-absa-fixture.json`。固定使用 8 条构造评论 `w4-absa-synthetic-v1` 和模拟响应 `w4-absa-replay-v1`。报告记录两份输入的哈希、提示词版本、逐评论计数和错误位置。

| 指标 | 构造回放 | 已授权端点实跑 |
| --- | ---: | --- |
| 抽取 Micro-F1 | 0.6667（TP 7、FP 2、FN 5） | 未测 |
| 情感 Macro-F1 | 0.5750 | 未测 |
| 候选证据对齐通过率 | 90.91%（10/11） | 未测 |
| 整条输出校验通过 | 6/8 | 未测 |
| P50 / P95 | 0.287 / 0.648 ms | 未测 |

F1 使用归一化属性和原文区间精确匹配，情感评分另核对情感标签。证据比率以结构有效的候选区间为分母，拒答保留在评论总数与 F1 中。延迟是同进程模拟响应与校验耗时。 [复验及匹配规则](../README.md#absa-评测)

### 错误样例

- `english-mixed` 将噪音判断为中性，区间和属性匹配，记为情感错判。
- `chinese-emoji` 的第二段证据使用错位区间 `[10, 15)`。另一段通过对齐，整条预测仍被拒绝，抽取计 2 个 FN。
- `joined-emoji` 为模拟拒答，归类为 `LLM_REFUSED`。`repeat-exact-phrase` 的重复区间计 1 个 FP。另外记录了漏提与归一化属性错分。

Ruff、格式检查、70 项 ABSA 专项测试及 109 项后端单测均通过。构造回放结果用于验证评测脚本。实际模型效果和端点延迟待取得调用授权和人工复核标注后再测。
