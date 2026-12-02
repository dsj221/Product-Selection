# GlobalScout AI

> 跨境电商智能选品与市场洞察平台 · 产品需求与技术设计文档
>
> 版本：v1.1（Milvus + Vue 3 版） | 状态：待开发 | 计划：12 周
>
> 配套开发指令：仓库根目录 `AGENTS.md`（与 `agent.md` 内容相同）。

## 0. 阅读与实施约定

本文整合前版产品、算法、数据、架构、评测和开发计划，并以 Milvus 替换原向量库，以 Vue 3 / JavaScript / CSS3 实现独立的高质量 Web 前端。本文为设计规范，不代表系统已经实现或性能指标已经达成。示例数据均为构造数据。

**开发者背景**：在职跨境电商 AI/算法开发者，熟悉 Python、MySQL、Redis、机器学习、深度学习、LLM 和 RAG；目标岗位为大模型应用/Agent 工程师；独立业余开发 2–3 个月，按每周 12–18 小时规划。数据权限、GPU、API 预算暂不明确。

**默认决策**：Amazon 历史公开数据；首个细分类目为宠物用品（可配置更换）；单用户本地演示起步；不依赖公司数据、不爬取未授权平台、不从零训练大模型、不要求 GPU；UI 默认中文，原始评论保留原语言，支持后续国际化。

## 1. 项目目标与产品范围

### 1.1 项目定位

GlobalScout AI（Cross-Border E-Commerce Deep Research & Product Intelligence Agent）是一套帮助跨境卖家发现商品改进机会、研究竞品、理解消费者痛点并生成可核验研究报告的 AI 决策辅助系统。它不是自动上架或交易机器人，也不是销量或盈利预测器。

核心价值：把「非结构化商品与评论 → 结构化洞察 → 检索及统计证据 → 研究 Agent → 可验证报告」串成完整闭环，展示业务理解、算法实验和工程能力。

### 1.2 典型用户故事

运营人员输入：「分析售价 50–100 美元的自动喂食器，重点关注卡粮、清洁与 APP 稳定性，比较主要竞品并给出产品改进机会。」系统确认数据集、价格快照时间和样本覆盖情况，检索商品、调用统计工具、分析属性级情感、提取代表性原文，验证报告结论后输出研究建议。如果价格缺失、市场未标注或证据不足，则明确提示，不虚构销量或国家。

### 1.3 功能及优先级

| 优先级 | 模块 | 功能与验收 |
|---|---|---|
| P0 | 商品中心 | 导入公开样本、分类筛选、关键词/语义检索、价格与属性过滤、商品详情、最多 4 个商品比较 |
| P0 | 评论洞察 | ABSA 多属性情感抽取、痛点主题聚类、比例/样本量、原文定位、筛选与导出 |
| P0 | 竞品研究 | 相关商品检索、属性标准化、对比矩阵、缺失字段明示、可解释机会评分 |
| P0 | Deep Research | 研究任务创建、规划、工具调用、进度 SSE、报告、结论证据关联、取消与失败恢复 |
| P0 | Evidence RAG | Milvus dense/sparse 混合召回、标量过滤、RRF、精排、证据多样性、数值/引用校验 |
| P0 | Web 产品 | Vue 3 仪表盘、搜索、竞品比较、评论分析、研究工作台、报告与证据侧栏；完整 loading/error/empty 状态 |
| P0 | 评测 | 固定基线、独立测试集、ABSA/检索/Agent 指标、成本及延迟记录 |
| P1 | 工程增强 | MCP 工具服务、持久化任务队列、可观测性、商品实体匹配、扩展数据快照 |
| P2 | 算法增强 | Teacher-Student 蒸馏、置信度回退、多模态商品检索、学习排序（有真实标签才做） |
| P2 | 市场扩展 | 授权 Amazon SP-API、Temu/TikTok Shop 数据适配、实时监控、多用户/租户 |

P0 优先保证真实数据闭环；P1 按时间选择，MCP 与异步任务是优先的工程增强；P2 最多选择一个深入。若进度落后，先缩小商品规模与算法变体，不牺牲证据和测试。

## 2. 技术选型

| 层 | 技术 | 决策说明 |
|---|---|---|
| Web | Vue 3、Composition API、`<script setup>`、JavaScript ES6+、Vite | 使用 JS 而非 TypeScript；独立 SPA |
| UI | CSS3、CSS Variables、Grid/Flex、Element Plus、Lucide Vue Next | 自定义设计系统，组件库提供基础交互，不直接套默认管理后台 |
| 数据图表 | Apache ECharts | 趋势、水平条形、热力、散点、词题主题图；按需导入 |
| Web 状态/网络 | Pinia、Vue Router、Axios、Fetch SSE | HTTP 统一封装；流式事件支持断线恢复 |
| 前端测试 | Vitest、Vue Test Utils、Playwright、ESLint、Prettier | 单测、组件测试、端到端验收 |
| API | Python 3.12、uv、FastAPI、Pydantic v2 | 结构化请求响应、OpenAPI |
| ORM | SQLAlchemy 2、Alembic、asyncmy | API 异步数据库操作；worker 可用独立同步会话驱动 |
| Agent | LangGraph | 显式状态图、条件边、checkpoint、预算限制 |
| 工具协议 | MCP Python SDK | 业务工具复用；核心流程先直接调用，同一接口后续暴露 MCP |
| LLM | Qwen / DeepSeek / 其他 OpenAI-compatible API | provider adapter；模型、版本、超时、限流从环境配置 |
| Embedding | BAAI/bge-m3、FlagEmbedding | 多语言 dense 1024 维 + sparse lexical 权重 |
| Reranker | BAAI/bge-reranker-v2-m3 | 多语言候选精排 |
| 向量存储 | Milvus Standalone（建议以 2.6.x 兼容文档作为初始基线）、PyMilvus | dense/sparse 字段、标量过滤、混合检索 |
| 关系库 | MySQL 8.x | 权威商品、评论、任务、证据及实验数据 |
| 缓存/队列 | Redis、Celery | 缓存、任务锁、异步任务，持久化状态仍以 MySQL 为准 |
| NLP/ML | BERTopic、UMAP、HDBSCAN、scikit-learn、LightGBM（可选） | 属性约束聚类、实体匹配、排序 |
| DL/VLM | PyTorch、Transformers；CLIP/SigLIP（可选） | 蒸馏与图片检索 |
| 数据管道 | Pandas 或 Polars、PyArrow | 流式导入 JSONL/Parquet/CSV |
| 可观测性 | Langfuse、OpenTelemetry（按需） | 模型成本、链路、工具错误、评测 |
| 基础设施 | Docker Compose、Nginx、GitHub Actions、pytest、Ruff | 本地一键启动、CI、反向代理 |

不宣称上述版本为最新版本。实施时依据官方兼容矩阵选择具体 patch 版本，锁定 Python/Node、依赖锁文件、Docker 镜像版本和模型 revision；不使用浮动 `latest`。Node 选择满足所选 Vite 版本要求的 LTS。GPU 非必需，CPU、小样本、可配置远端推理作为默认路径。

## 3. 系统架构

```mermaid
flowchart TD
    U[运营人员 / AI 开发者] --> V[Vue 3 SPA]
    V --> N[Nginx / REST + SSE]
    N --> A[FastAPI]
    A --> S[业务服务层]
    S --> M[(MySQL 权威数据)]
    S --> R[(Redis 缓存 / 事件 / 队列)]
    R --> W[Celery Worker]
    W --> G[LangGraph Research Workflow]
    G --> T[统一 Tool Registry / 可选 MCP Server]
    T --> H[Hybrid Retrieval]
    T --> P[ABSA / 聚类 / 竞品 / 统计]
    H --> D[(Milvus)]
    P --> M
    H --> M
    G --> L[LLM Provider Adapter]
    G --> E[Claim-Evidence Verifier]
    E --> M
    W --> R
    A --> R
    I[公开数据 / 授权 API / CSV] --> ETL[版本化导入与索引任务]
    ETL --> M
    ETL --> D
    G -. telemetry .-> O[Langfuse / Evaluation]
```

采用模块化单体 + 独立 worker，不做微服务拆分。API 和 worker 共用领域服务和数据契约。MySQL 是权威事实与任务状态；Milvus 是可重建的检索索引；Redis 是临时状态、锁、事件缓冲和任务队列。LLM 不直接连接数据库或操作 shell，统计工具只接受白名单参数。

**数据流**：数据入库 → 去重/标准化 → ABSA 结构化抽取 → Embedding → Milvus 索引 → 检索/统计 → 研究 Agent → 结论验证 → MySQL 报告与证据 → SSE/REST 呈现。

### 3.1 任务与一致性设计

- API 创建 research task 并返回 202/task_id；幂等键防止重复提交，任务入队失败时可由调度补偿；任务按 `dataset_version` 固定输入。
- Celery worker 负责长任务；持久化每个 LangGraph 节点结果与状态，采用 MySQL checkpoint 适配器（显式实现/测试，不假设官方 MySQL checkpointer 可直接用）。第一版也可用明确的节点级状态持久化实现恢复；不得假称支持 LangGraph 原生 checkpoint。
- 任务节点按 `(task_id, step_key, attempt)` 记录；可重放节点须幂等，报告版本及证据哈希避免重复写入；外部调用超时、退避、限制重试。
- 采用 outbox/索引任务表或等价补偿机制：MySQL 提交后异步 upsert Milvus；删除、重新索引与失败重试均需处理；可重建并通过 collection alias/配置切换版本，旧索引保留至验证完成。
- 单用户本地模式不得暴露到公网；公开部署前补充认证、授权、限流、TLS、数据隔离及运维审计。

## 4. Milvus 向量检索专项设计

### 4.1 部署与配置

采用官方与锁定 Milvus 版本匹配的 Standalone Compose 模板，默认包括 Milvus、etcd 和 MinIO（或该版本官方支持的等价依赖）。不要随意拼接未知版本配置。Docker 内使用 `http://milvus:19530` 或对应 SDK URI；开发机可经 localhost:19530 访问，生产不公开端口。检查 Milvus health 与依赖 readiness；持久化数据卷、索引版本和模型版本。Attu 可作为本地可选管理界面。

环境变量（示例，不含秘密）：

```dotenv
MILVUS_URI=http://milvus:19530
MILVUS_TOKEN=
MILVUS_DB=default
MILVUS_COLLECTION_PREFIX=globalscout
EMBEDDING_MODEL=BAAI/bge-m3
EMBEDDING_DIM=1024
EMBEDDING_DEVICE=cpu
RERANKER_MODEL=BAAI/bge-reranker-v2-m3
RETRIEVAL_CHANNEL_TOPK=50
RETRIEVAL_FUSED_TOPK=30
RETRIEVAL_FINAL_TOPK=10
```

### 4.2 Collection 规划

| Collection（逻辑名） | 索引单元 | 主键 |
|---|---|---|
| `product_text_v1` | 商品标题、描述、标准属性摘要 | product_id + 版本生成稳定字符串 |
| `review_aspect_v1` | 评论属性证据片段 | aspect_id + 版本生成稳定字符串 |
| `commerce_knowledge_v1` | 授权电商知识文档 chunk（可选） | document_id + chunk_id + 版本 |
| `product_image_v1`（P2） | 商品图像 Embedding | image_id + 版本 |

物理名称使用前缀和索引版本，配置层映射逻辑名称。不得将不同维度或不同模型的向量混入相同向量字段。图片向量维度依据选定模型实际输出确定。

**文本与评论 Collection 共享字段规范**（按各 Collection 的用途删减）：

| 字段 | Milvus 类型 | 说明 |
|---|---|---|
| `id` | VARCHAR(128), primary, auto_id=false | 确定性索引 ID |
| `product_id` | INT64 | MySQL 商品主键 |
| `source_id` | INT64 | 商品/属性片段主键 |
| `dataset_version` | VARCHAR(128) | 数据版本过滤 |
| `embedding_version` | VARCHAR(128) | 模型 revision 与处理版本 |
| `marketplace` | VARCHAR(32) | 未确认时 `unknown` |
| `category` | VARCHAR(255) | 商品类目 |
| `language` | VARCHAR(16) | 文本语言，非市场标签 |
| `sentiment` | VARCHAR(16) | 评论索引使用 |
| `aspect` | VARCHAR(255) | 评论索引使用 |
| `price_minor` | INT64 | 商品索引使用；未知以 -1 表示，需结合 currency |
| `currency` | VARCHAR(8) | 币种；不跨币种直接比较 |
| `rating_x10` | INT64 | 评分乘 10；未知 -1 |
| `observed_ts` | INT64 | UTC epoch 秒；未知 0 |
| `content_preview` | VARCHAR(4096) | UTF-8 字节长度校验；原文在 MySQL |
| `dense_vector` | FLOAT_VECTOR, dim=1024 | BGE-M3 dense |
| `sparse_vector` | SPARSE_FLOAT_VECTOR | BGE-M3 learned sparse（不是 BM25） |

关闭动态字段以防 schema 漂移。标量字段按过滤频率设置索引；不要为每个字段盲目建索引。

### 4.3 索引和检索参数

| 字段 | 初始索引 | metric | 建议参数 |
|---|---|---|---|
| dense_vector | HNSW | COSINE | M=16, efConstruction=200；查询 ef=64/128 起步，且不小于召回 limit |
| sparse_vector | SPARSE_INVERTED_INDEX | IP | 使用锁定版本支持的参数；先不裁剪 sparse 权重 |
| 标量 | INVERTED（按字段类型/版本支持情况） | — | category、dataset_version、product_id 等按实际压测决定 |

小样本用 FLAT 或其他精确搜索作为召回基线。HNSW 参数不是最佳值，最终以 Recall、P95、内存压测决定。先 create/index/load 再查询；不得把 flush 当作每条写入必需操作。

### 4.4 混合检索实现契约

1. 对 query 进行结构化约束抽取：类目、市场、价格/币种、语言、情感等；使用白名单校验并安全构造 Milvus filter，禁止把用户任意字符串直接拼接成表达式。
2. BGE-M3 同时产生 dense 与 sparse；统一模型版本、tokenization、归一化策略。sparse 为 token index → weight 映射，转为 SDK 支持格式。
3. 对两个向量字段各执行 Top50 ANN，使用相同业务过滤条件；`RRFRanker(k=60)` 融合候选，取 Top30；SQL 属性查询作为独立召回/精确校验，不把 SQL 结果假称为 Milvus 向量通道。
4. 根据 MySQL 主键批量获取权威文本/属性，剔除删除、过期或版本不一致记录；BGE Reranker 精排至 Top10。
5. 对评论证据做跨商品、多主题与正负面多样性选择，保留 raw review id、证据位置和版本。统计比例使用全体合格样本或明确抽样，不从 TopK 推断总体。

示例接口（按 PyMilvus 锁定版本核验参数，属于实现草图）：

```python
from pymilvus import MilvusClient, AnnSearchRequest, RRFRanker

client = MilvusClient(uri=settings.milvus_uri)
filter_expr = build_validated_filter(filters)  # 仅允许白名单字段与合法值
requests = [
    AnnSearchRequest(data=[dense], anns_field="dense_vector",
                     param={"metric_type": "COSINE", "params": {"ef": 128}},
                     limit=50, expr=filter_expr),
    AnnSearchRequest(data=[sparse], anns_field="sparse_vector",
                     param={"metric_type": "IP", "params": {}},
                     limit=50, expr=filter_expr),
]
results = client.hybrid_search(
    collection_name=collection_name, reqs=requests,
    ranker=RRFRanker(k=60), limit=30,
    output_fields=["product_id", "source_id", "dataset_version"],
)
```

该示例省略连接鉴权、collection 初始化、线程池、模型加载和异常处理。同步 SDK 在 async API 中需使用受控线程池或 worker，禁止阻塞事件循环。PyMilvus 接口、索引参数与返回格式需在真实 Milvus integration test 中验证。若未来采用 Milvus 内置 BM25，独立建立 BM25 字段与分析器作为实验组，不与 BGE learned sparse 混称。

### 4.5 索引生命周期与验收

- 批量 upsert 稳定 ID，版本切换前做 count/样本校验；删除源记录同步删除索引，重试不重复。
- 模型 revision、collection schema、索引参数、数据版本进入 manifest；更新模型使用新 collection，不覆盖旧 embedding。
- 最小集成测试：创建 collection、写入 fixture、load、dense search、sparse search、hybrid search、价格/类目过滤、更新与删除、重建后结果一致。
- 记录 Recall@K、NDCG@10、MRR、P50/P95、吞吐、内存和索引体积；不得用随机 fixture 指标冒充真实业务效果。

## 5. 核心创新算法

### 5.1 多语言属性级情感理解（ABSA）

输入原始评论；语言识别、清洗、保留原文偏移；LLM 结构化输出 `aspect, normalized_aspect, sentiment, evidence, start, end, severity`。一个评论允许多个属性；正负混合分开；缺失/无法判断保留 unknown；证据必须是原文可定位片段（定义 Python Unicode code-point offset，区间左闭右开）。严重程度 1–5 基于人工标注规则，仅对负面设置；模型自报 confidence 不等于校准概率。

示例：`Easy to clean but very noisy.` → 清洁 positive；噪音 negative。抽取后通过业务属性字典、单位转换、Embedding 相似度归一化；低置信度或冲突进入人工抽查。

**可选蒸馏**：LLM teacher 弱监督 → 人工修正 → 多语言 encoder（例如 XLM-R）进行属性与情感任务微调 → 验证集校准阈值 → 低置信度回退 LLM。按商品分组切分训练/验证/测试，避免同款泄漏。比较 LLM、student、student+fallback 的 Macro-F1、成本、延迟、回退率。无 GPU 时跳过训练，不阻碍核心交付。

### 5.2 业务属性约束的评论痛点聚类

基线 A：TF-IDF + KMeans；基线 B：Embedding + HDBSCAN；改进：先按标准属性粗分，再在属性内 Embedding/可选 UMAP/HDBSCAN 聚类，以 c-TF-IDF 与代表性评论生成主题标签。保留 HDBSCAN noise 标记，不强行归类；少量样本使用人工可解释聚合。输出每个主题的样本数、涉及商品数、负面占比、代表原文与版本。

评测 NMI、人工主题一致性、聚类纯度、噪声比例；以独立人工标注样本为准。报告比例明确分母，例如「提及该负面痛点的去重评论数 / 合格评论总数」，多标签比例之和可大于 100%。

### 5.3 竞品检索与商品实体匹配

两者不是同一任务：竞品是可替代商品；实体匹配识别同一商品。P0 先用类目/价格/属性过滤 + 文本相似度 + 精排实现竞品召回；P1 再做同款去重。

匹配评分：`S = α·S_text + β·S_image + γ·S_attribute`，分数归一化到 0–1；缺失特征按可用权重重新归一化；品牌、型号、规格冲突作为否决或复核规则。图片特征为 P2，P0 不强求。可使用 WDC Products 标签训练 LightGBM pair classifier，并按 entity group 分割测试。报告 Precision/Recall/F1，竞品则用 NDCG/人工相关性标注。

### 5.4 Evidence RAG 与检索优化

RRF：`score(d) = Σ_i 1 / (k + rank_i(d))`，仅对检索通道返回的候选求和。使用 Milvus hybrid retrieval、业务属性过滤、Cross-Encoder 精排，再用跨商品覆盖/去重和可选 MMR 提高证据多样性。

实验：关键词 BM25/TF-IDF 基线（独立实现或 Milvus BM25）→ Dense → Dense + learned sparse RRF → + Reranker → + 业务约束/多样性。固定候选集合、测试集、模型版本与查询条件。ESCI 用其相关性标签定义 gain；报告约束满足率，不仅是 NDCG。

### 5.5 可解释机会评分（研究优先级）

`O = 100 × C × (0.35P + 0.25S + 0.25G + 0.15T)`。

- P：合格样本中痛点提及频率，经预先定义尺度归一化；S：负面严重度归一化均值。
- G：竞品中缺少已验证解决方案的比例；unknown 不作为缺失功能，单列覆盖率。
- T：可比时间窗口内痛点比例变化，经固定尺度归一化；没有足够历史数据则标记缺失、对可用维度重新分配权重并降级置信度。
- C：证据充分度系数，例如 `min(1, n_reviews/100) * min(1, n_products/10) * attribute_coverage`，阈值为可配置启发式；不是统计置信区间或真实概率。

存储各维度、分母、权重、算法版本及引用；评分只用于待验证改进方向排序，不能声称预测销量、利润或市场份额。有专家排序标签后才考虑 Learning to Rank。

### 5.6 证据驱动研究 Agent

```mermaid
stateDiagram-v2
    [*] --> Plan
    Plan --> Retrieve
    Retrieve --> Analyze
    Analyze --> Verify
    Verify --> Plan: 存在缺口且预算允许
    Verify --> Write: 证据充分
    Verify --> Write: 预算耗尽 / 部分结果
    Write --> FinalCheck
    FinalCheck --> Completed: 校验通过
    FinalCheck --> Partial: 缺证据或结论降级
    Completed --> [*]
    Partial --> [*]
```

状态包含 task_id、query、dataset_version、结构化 constraints、plan、completed_steps、evidence_ids、claims、missing_evidence、iteration、max_iterations、token/cost/time/tool_call budget、status、report_id、error。每个并行节点合并状态时去重；`confidence` 只使用定义清楚的校准指标或证据覆盖率。默认最多 5 轮、20 次工具调用、可配置 token 和时长预算；预调用检查剩余预算，超限返回 partial。

Tool Registry（P0 本地结构化调用，P1 MCP）：`search_products`, `get_product_details`, `search_reviews`, `get_aspect_stats`, `cluster_pain_points`, `compare_products`, `calculate_statistics`, `calculate_opportunity`, `retrieve_knowledge`, `verify_claim`。Pydantic 输入输出、超时、分页/最大行数、只读权限、版本固定；禁止任意 SQL、任意文件路径、shell 和 URL 访问。MCP 服务默认本地、只读，外部部署需认证授权；工具结果视为不可信数据，不能作为模型指令。

Verifier 分两层：确定性检查 source_id/hash/offset、数值统计重算、样本分母与数据版本；语义支持检查用独立规则/LLM 判定 supported/contradicted/insufficient，并抽样人工审计。Writer 只引用已登记证据；结论区分事实、推断、建议，不能把建议写成已验证事实。报告生成后再跑一次引用与数值验证。

## 6. 数据来源及构建

| 数据源 | 用途 | 注意事项 |
|---|---|---|
| [Amazon Reviews 2023](https://amazon-reviews-2023.github.io/main.html) | 商品元数据、评论、痛点分析 | 历史数据，不代表 2026 实时市场；核验使用及再分发条款 |
| [Amazon ESCI](https://github.com/amazon-science/esci-data) | 搜索相关性基准 | 按原标签 E/S/C/I 构建任务 gain，遵守许可 |
| [WDC Products](https://webdatacommons.org/largescaleproductcorpus/wdc-products/index.html) | 实体匹配（P1） | 分组切分实体，核验许可 |
| 自建人工标注集 | ABSA、主题、Agent、引用 | 固定划分、版本、标注说明与审计 |
| [Amazon SP-API](https://developer-docs.amazon.com/sp-api/) | 授权后的卖家数据 | 需角色/卖家授权，不可假定竞争对手数据可得 |

原始数据不提交 Git；记录 URL、获取日期、license、哈希、处理版本。去除不需要的用户标识、个人信息与原始密钥；不使用未授权公司数据。数据处理脚本支持流式读写、断点、失败行记录及幂等重跑。

规模：开发 fixture 20 商品/100 评论；第一版演示建议 500–2,000 商品、5,000–20,000 评论，原始入库规模可扩展至 10,000 商品/100,000 评论。只在预算允许时扩大 LLM 批处理。人工评测从 100 条 ABSA + 50 搜索 + 20 研究任务起步，逐步扩大至合计 500+；不使用自动弱标签作为唯一测试真值。英语历史数据先验证；多语言能力另用有明确语言标签的真实或人工构造样本测试，明确二者性质。

## 7. MySQL 数据库设计

### 7.1 ER 关系

```mermaid
erDiagram
    DATASETS ||--o{ PRODUCTS : imports
    PRODUCTS ||--o{ PRODUCT_ATTRIBUTES : has
    PRODUCTS ||--o{ PRODUCT_SNAPSHOTS : has
    PRODUCTS ||--o{ REVIEWS : receives
    REVIEWS ||--o{ REVIEW_ASPECTS : extracted
    PAIN_POINT_TOPICS o|--o{ REVIEW_ASPECTS : groups
    PRODUCTS ||--o{ PRODUCT_MATCHES : left_product
    PRODUCTS ||--o{ PRODUCT_MATCHES : right_product
    DATASETS ||--o{ RESEARCH_TASKS : pins
    RESEARCH_TASKS ||--o{ AGENT_STEPS : executes
    RESEARCH_TASKS ||--o{ RESEARCH_EVIDENCE : collects
    RESEARCH_TASKS ||--o{ RESEARCH_REPORTS : creates
    RESEARCH_REPORTS ||--o{ RESEARCH_CLAIMS : contains
    RESEARCH_CLAIMS ||--o{ CLAIM_EVIDENCE : links
    RESEARCH_EVIDENCE ||--o{ CLAIM_EVIDENCE : supports
    EVALUATION_RUNS ||--o{ EVALUATION_RESULTS : records
```

### 7.2 字段规划（全部业务及工程表）

以下为逻辑 schema，不是已经执行的数据库 migration。由 Codex 在 Milestone 1 起用 SQLAlchemy 模型和 Alembic 逐步生成、测试迁移；ID 默认 BIGINT UNSIGNED，任务 ID 使用 CHAR(36)，时间统一 UTC DATETIME(6)，文本 utf8mb4，金额 DECIMAL，不使用 float 存钱。所有业务记录标明数据/算法版本。`created_at`、必要的 `updated_at` 省略于部分表说明中，但迁移时补齐。未知值允许 NULL，严禁用 0 冒充未知价格或销量。

| 表 | 关键字段（类型/约束） | 索引与说明 |
|---|---|---|
| `datasets` | id PK, version VARCHAR(128) UNIQUE, name, source_url TEXT, license_note TEXT, checksum CHAR(64), fetched_at, manifest JSON, status | 不可变版本，记录许可、来源、样本范围 |
| `products` | id PK, dataset_id FK, platform VARCHAR(32), marketplace VARCHAR(32), platform_product_id VARCHAR(128), title VARCHAR(1024), brand, category, description LONGTEXT, image_url TEXT, price DECIMAL(12,2) NULL, currency CHAR(3) NULL, avg_rating DECIMAL(3,2) NULL, review_count INT NULL, source_url, observed_at NULL | UNIQUE(dataset_id,platform,marketplace,platform_product_id); (dataset_id,category), (dataset_id,marketplace,category) |
| `product_attributes` | id PK, product_id FK, attribute_name VARCHAR(128), raw_value TEXT, normalized_value VARCHAR(512), unit VARCHAR(32), evidence TEXT, source_type, confidence DECIMAL(5,4) NULL, model_version | (product_id,attribute_name); 唯一键按属性、值与提取版本设计；支持多值、未知 |
| `product_snapshots` | id PK, product_id FK, observed_at, price DECIMAL(12,2) NULL, currency, avg_rating NULL, review_count NULL, source_version | UNIQUE(product_id,observed_at,source_version); 不虚构时间序列 |
| `reviews` | id PK, product_id FK, source_review_id VARCHAR(128), content_hash CHAR(64), rating DECIMAL(2,1), title, content LONGTEXT, language VARCHAR(16), helpful_votes INT NULL, verified_purchase BOOLEAN NULL, reviewed_at NULL | UNIQUE(product_id,source_review_id); (product_id,rating),(product_id,reviewed_at)；无 ID 时以确定性内容哈希生成 |
| `pain_point_topics` | id PK, dataset_id FK, normalized_aspect, label, description TEXT, sample_count, product_count, stats JSON, cluster_version, centroid_ref NULL | (dataset_id,normalized_aspect,cluster_version)；算法版本不可覆盖 |
| `review_aspects` | id PK, review_id FK, topic_id FK NULL, aspect, normalized_aspect, sentiment ENUM positive/neutral/negative/unknown, severity TINYINT NULL, evidence TEXT, evidence_start INT, evidence_end INT, confidence DECIMAL(5,4) NULL, model_version, extraction_version | UNIQUE(review_id,normalized_aspect,evidence_start,evidence_end,extraction_version); (normalized_aspect,sentiment), topic_id |
| `product_matches` | id PK, left_product_id FK, right_product_id FK, score DECIMAL(6,5), features JSON, decision, model_version | UNIQUE(left_product_id,right_product_id,model_version)；规范化左右顺序 |
| `opportunity_scores` | id PK, dataset_id FK, topic_id FK NULL, segment_key, components JSON, weights JSON, sample_counts JSON, evidence_refs JSON, score DECIMAL(6,2), algorithm_version | (dataset_id,segment_key,algorithm_version)；评分输入可复现 |
| `research_tasks` | id CHAR(36) PK, dataset_id FK, query TEXT, constraints JSON, status, plan JSON, task_config JSON, iteration_count INT, max_iterations INT, token_budget INT, prompt_tokens BIGINT, completion_tokens BIGINT, total_cost_usd DECIMAL(14,6) NULL, checkpoint_id VARCHAR(128) NULL, idempotency_key VARCHAR(128) UNIQUE NULL, error_code, error_message TEXT, started_at, finished_at | (status,created_at)；任务状态权威源 |
| `agent_steps` | id PK, task_id FK, step_key, attempt INT, node_name, status, input_summary JSON, output_summary JSON, checkpoint_state JSON NULL, elapsed_ms, usage JSON, error_code, started_at, finished_at | UNIQUE(task_id,step_key,attempt)；仅记录可展示操作摘要，不保存私有思维链 |
| `research_evidence` | id PK, task_id FK, source_type, source_id VARCHAR(128), source_version, content LONGTEXT, content_hash CHAR(64), source_url TEXT, query_params JSON, observed_at NULL, relevance_score FLOAT NULL | (task_id,source_type,source_id), UNIQUE(task_id,source_type,source_id,content_hash)；统计证据含分母、过滤条件、结果和计算版本 |
| `research_reports` | id PK, task_id FK, version INT, title, content_markdown LONGTEXT, structured_sections JSON, status, generated_at | UNIQUE(task_id,version) |
| `research_claims` | id PK, report_id FK, claim_key, claim_text TEXT, claim_type ENUM fact/inference/recommendation, verification_status ENUM supported/contradicted/insufficient, verification_detail JSON | UNIQUE(report_id,claim_key) |
| `claim_evidence` | claim_id FK, evidence_id FK, relation ENUM supports/contradicts/context, note TEXT | PK(claim_id,evidence_id)；服务层保证二者属于同一任务 |
| `evaluation_runs` | id PK, dataset_id FK NULL, benchmark_version, config JSON, git_commit, model_revision, metrics JSON, status, started_at, finished_at | (benchmark_version,created_at) |
| `evaluation_results` | id PK, run_id FK, case_id VARCHAR(128), expected JSON, actual JSON, metrics JSON, passed BOOLEAN, error_code | UNIQUE(run_id,case_id) |
| `index_jobs` | id PK, dataset_id FK, entity_type, entity_id, action ENUM upsert/delete, embedding_version, status, attempts, last_error, next_retry_at | UNIQUE(dataset_id,entity_type,entity_id,action,embedding_version) 或显式事件版本；(status,next_retry_at)；同事务 outbox，防止丢索引任务 |

### 7.3 核心 DDL 示例

以下四张核心表展示可直接迁移的 MySQL 8.x 结构与约束思路。其他表按照 7.2 的字段规划生成；本文件不是完整数据库初始化脚本。先创建 datasets，再创建 products/reviews/research_tasks；后续迁移补齐外键与必要字段。

```sql
CREATE TABLE datasets (
    id BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    version VARCHAR(128) NOT NULL UNIQUE,
    name VARCHAR(255) NOT NULL,
    source_url TEXT,
    license_note TEXT,
    checksum CHAR(64),
    fetched_at DATETIME(6),
    manifest JSON,
    status VARCHAR(32) NOT NULL DEFAULT 'ready',
    created_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE products (
    id BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    dataset_id BIGINT UNSIGNED NOT NULL,
    platform VARCHAR(32) NOT NULL,
    marketplace VARCHAR(32) NOT NULL DEFAULT 'unknown',
    platform_product_id VARCHAR(128) NOT NULL,
    title VARCHAR(1024) NOT NULL,
    brand VARCHAR(255),
    category VARCHAR(255),
    description LONGTEXT,
    image_url TEXT,
    price DECIMAL(12,2),
    currency CHAR(3),
    avg_rating DECIMAL(3,2),
    review_count INT UNSIGNED,
    source_url TEXT,
    observed_at DATETIME(6),
    created_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
    updated_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6)
        ON UPDATE CURRENT_TIMESTAMP(6),
    UNIQUE KEY uk_product(dataset_id,platform,marketplace,platform_product_id),
    KEY idx_category(dataset_id,category),
    KEY idx_market_category(dataset_id,marketplace,category),
    CONSTRAINT fk_product_dataset FOREIGN KEY(dataset_id) REFERENCES datasets(id),
    CHECK (price IS NULL OR price >= 0),
    CHECK (avg_rating IS NULL OR avg_rating BETWEEN 0 AND 5)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE reviews (
    id BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    product_id BIGINT UNSIGNED NOT NULL,
    source_review_id VARCHAR(128) NOT NULL,
    content_hash CHAR(64) NOT NULL,
    rating DECIMAL(2,1),
    title VARCHAR(1024),
    content LONGTEXT NOT NULL,
    language VARCHAR(16),
    helpful_votes INT UNSIGNED,
    verified_purchase BOOLEAN,
    reviewed_at DATETIME(6),
    created_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
    UNIQUE KEY uk_review(product_id,source_review_id),
    KEY idx_product_rating(product_id,rating),
    KEY idx_product_time(product_id,reviewed_at),
    CONSTRAINT fk_review_product FOREIGN KEY(product_id) REFERENCES products(id),
    CHECK (rating IS NULL OR rating BETWEEN 0 AND 5)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE research_tasks (
    id CHAR(36) PRIMARY KEY,
    dataset_id BIGINT UNSIGNED NOT NULL,
    query TEXT NOT NULL,
    constraints JSON,
    status VARCHAR(32) NOT NULL DEFAULT 'pending',
    plan JSON,
    task_config JSON,
    iteration_count INT UNSIGNED NOT NULL DEFAULT 0,
    max_iterations INT UNSIGNED NOT NULL DEFAULT 5,
    token_budget INT UNSIGNED,
    prompt_tokens BIGINT UNSIGNED NOT NULL DEFAULT 0,
    completion_tokens BIGINT UNSIGNED NOT NULL DEFAULT 0,
    total_cost_usd DECIMAL(14,6),
    checkpoint_id VARCHAR(128),
    idempotency_key VARCHAR(128) UNIQUE,
    error_code VARCHAR(64),
    error_message TEXT,
    created_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
    started_at DATETIME(6),
    finished_at DATETIME(6),
    KEY idx_status_time(status,created_at),
    CONSTRAINT fk_task_dataset FOREIGN KEY(dataset_id) REFERENCES datasets(id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
```

版本策略：同一数据集版本内产品标识唯一，导入新版本产生独立快照记录，旧研究报告保持可重放。价格、币种、观测时间绑定；同币种才允许直接价格比较。所有跨表聚合固定 `dataset_id`，避免混用数据版本。索引中的 `dataset_version` 从 datasets 映射，不重复依赖不受控字符串。

### 7.4 Redis 设计

| Key | 用途 | TTL/限制 |
|---|---|---|
| `gs:task:lock:{id}` | 防重复 worker 执行 | 60s 可续期；随机 token + Lua compare-and-delete |
| `gs:task:progress:{id}` | 进度缓存 | 24h；DB 为准 |
| `gs:task:events:{id}` | Redis Stream，SSE 事件缓冲 | 限长度，任务结束后保留 24h；缺失则用 DB 快照 |
| `gs:cache:search:{hash}` | 查询结果缓存 | 1h |
| `gs:cache:llm:{hash}` | 允许复用的结构化抽取 | 24h；不缓存敏感请求 |
| `gs:cache:embedding:{hash}` | Embedding | 7d；限制内存/容量 |
| `gs:rate:{principal}` | 限流 | 60s |

Hash 纳入模型、prompt、数据/索引版本、过滤条件及权限范围；敏感数据不直接拼进 key。Celery broker 与应用缓存建议独立实例或独立配置策略，避免缓存淘汰导致队列数据丢失。禁止使用 Redis 进度缓存作为唯一任务状态。

## 8. Vue 3 前端产品设计（重点）

### 8.1 视觉定位

现代跨境电商 AI SaaS 控制台：清爽、精致、信息密度适中、可阅读性优先。设计参照成熟数据分析工作台的清晰信息层级，不复制具体品牌页面。浅色为默认，深色为可选主题；不使用 Streamlit、不使用 Python 生成 UI、不使用 TypeScript，不以 Element Plus 默认表格拼出整个产品。所有主要页面有统一设计语言。

| Design token | 默认值 | 用途 |
|---|---|---|
| `--color-bg` | #F5F7FB | 工作台背景 |
| `--color-surface` | #FFFFFF | 卡片、面板 |
| `--color-text` | #172033 | 主文本 |
| `--color-muted` | #58677C | 次级文本 |
| `--color-border` | #E2E8F0 | 分隔线 |
| `--color-primary` | #4F46E5 | 主按钮、选中态 |
| `--color-accent` | #0F766E | 洞察、正向数据 |
| `--color-danger` | #B91C1C | 错误、风险 |
| `--color-warning` | #B45309 | 不确定、需核查 |
| `--radius-card` | 14px | 卡片圆角 |
| `--radius-control` | 8px | 输入、按钮 |
| `--space-unit` | 4px | 4/8/12/16/24/32 间距 |
| `--shadow-card` | 0 4px 16px rgba(23,32,51,.06) | 轻微层级 |

字体：`Inter, system-ui, -apple-system, "PingFang SC", "Microsoft YaHei", sans-serif`，不依赖外部字体请求；数字可用 tabular-nums。正文 14–16px；页标题 24–28px；数据指标 28–32px。图表颜色与主题一致，状态不能只靠颜色区分。暗色主题通过 CSS 变量实现，不硬编码在每个组件。

### 8.2 全局布局与导航

```text
┌───────────────────────────────────────────────────────────────┐
│ 左侧 Logo / GlobalScout │ 顶部：面包屑 · 数据版本 · 状态 · 主题 │
├───────────────────────┬───────────────────────────────────────┤
│ 概览 Dashboard        │ 页面标题 / 简短说明 / 主操作           │
│ 商品中心 Products     │ 筛选 / 搜索 / 数据源时间               │
│ 竞品分析 Competitors  │ KPI 卡片 / 图表 / 内容区域             │
│ 评论洞察 Insights     │                                       │
│ AI 深度研究 Research  │                              证据侧栏 │
│ 研究报告 Reports      │                              可收起   │
│ 评测中心 Evaluations  │                                       │
│ 设置 Settings         │                                       │
└───────────────────────┴───────────────────────────────────────┘
```

桌面侧栏 232px，可折叠至 72px；顶部导航高 64px；主内容 24–32px padding，采用 12 列 grid。桌面 1440px 为主要演示尺寸，1280px 保持正常使用，768px 以下侧栏变抽屉、图表与表格可横向滚动，单列卡片；375px 不出现页面级横向溢出。不要为了追求装饰使用过量渐变、玻璃拟态和闪动效果。

### 8.3 页面路由与交互验收

| 路由 | 页面 | 布局及交互 |
|---|---|---|
| `/dashboard` | 数据概览 | 顶部数据版本/来源与样本口径，4 张 KPI、商品覆盖图、痛点趋势（仅有时间数据时）、最近研究任务；主 CTA 新建研究 |
| `/products` | 商品中心 | 搜索框、类目/价格/币种/语言过滤、列表/卡片切换、分页、商品图 fallback、对比选择栏、搜索得分可展开 |
| `/products/:id` | 商品详情 | 标题/图片/属性表、评价分布、Top 痛点、原始证据；未知值显示 `未知`，不以 0 代替 |
| `/competitors` | 竞品分析 | 2–4 个商品选择；固定首列的横向对比矩阵；差异属性高亮、缺失标记、机会评分解释抽屉 |
| `/insights` | 评论洞察 | 筛选区、主题分布、正负面热力矩阵、可选聚类散点、评论原文列表；点击主题联动评论筛选 |
| `/research` | AI 研究工作台 | 新建研究表单、研究历史；常用模板、目标/类目/数据版本/价格区间、预算与高级设置 |
| `/research/:id` | 实时研究 | 双栏：左侧任务阶段与工具时间线、右侧结构化结果和证据；进度、预算、取消、重连、失败提示和重试 |
| `/reports/:id` | 报告详情 | 目录锚点、摘要、竞品对比、痛点、机会、局限；结论旁证据编号可点开右侧抽屉；Markdown 下载 |
| `/evaluations` | AI 评测中心 | 版本/数据集/基线选择、指标卡、对照图表、逐案例结果和错误类别、真实实验数据导出 |
| `/settings` | 配置 | 数据集、模型名称和可用性状态；不允许前端显示密钥；开发模式显式标识 |

### 8.4 研究工作台细节（旗舰演示页面）

- 顶部状态栏：任务名称、状态、用时、阶段、已用 token / 预算、数据版本。进度只根据实际节点事件计算；动态规划时用阶段状态和已完成节点数量，不伪造精确百分比。
- 左栏研究时间线：Plan → Search → Analyze → Verify → Write，节点展示工具名、参数摘要、耗时、结果计数、错误/重试状态，不展示模型私有推理链。
- 右栏可切换报告预览/证据集合/数据表；报告结论有 supported/insufficient/contradicted 图标与文字，点击证据打开原始评论、商品、统计口径、版本与定位。
- 失败提供明确 error code、重新执行入口；partial 仍保留证据与不确定性；取消需明确提示可能有正在运行的外部调用。
- 对应 SSE 事件按 id 去重，按 sequence 处理；网络断开自动重连且可用 REST 获取当前快照；页面离开清理连接与定时器。

### 8.5 组件与 CSS 规范

基础组件：`AppShell`, `SideNav`, `TopBar`, `PageHeader`, `StatCard`, `FilterBar`, `ProductCard`, `DataTable`, `ChartPanel`, `StatusTag`, `EvidenceDrawer`, `ResearchTimeline`, `EmptyState`, `ErrorState`, `SkeletonBlock`, `ConfirmDialog`, `Toast`。

- `styles/tokens.css` 维护主题变量，`base.css` reset/排版，`layout.css` grid/layout，`utilities.css` 少量通用类；页面/组件用 scoped CSS；不要内联大量样式，也不强制引入 Tailwind。
- ECharts 统一封装 `BaseChart.vue`，ResizeObserver 调整，卸载 dispose，空数据不用虚假占位曲线。大列表分页或虚拟滚动；图片 lazy-load；路由懒加载；避免重复模型请求。
- 表单校验、键盘操作、可见 focus、语义化标签、图表文本摘要、抽屉焦点回收、ARIA 标签；对正文与按钮验证 WCAG AA 对比度，图表用图例/形状辅助。
- Markdown 报告使用 `markdown-it` + DOMPurify 等安全组合，默认禁原始 HTML，链接协议白名单；外链 `noopener noreferrer`。不得将 LLM/评论文本直接传给 `v-html`。
- 必须提供真实 API 模式与明确的 fixture demo 模式；所有 mock 图表、测试数据带「演示数据」标签，API 出错不得静默切到假数据。

### 8.6 前端数据与状态管理

`stores/dataset.js`：当前数据版本和 metadata；`stores/research.js`：任务列表、详情、SSE 重连状态；`stores/preferences.js`：主题、侧栏、语言；商品对比可独立 store。局部表单和 hover 等留在组件内。请求层 Axios 统一 baseURL/timeout/error mapping；SSE 使用 Fetch 流式读取（兼容鉴权及 Last-Event-ID）或同源 EventSource；API 按统一 error schema 处理 422/429/503。Vite dev proxy `/api`；生产 Nginx 同源代理，前端不接触 LLM、MySQL 或 Milvus 凭证。

## 9. API 与 SSE 契约

REST 前缀 `/api/v1`，JSON UTF-8，时间 ISO 8601 UTC，金额建议以 decimal string 表示。分页 `page,page_size`（默认 20，上限 100）；响应列表含 `items,total,page,page_size,dataset_version`。错误使用 `{"error":{"code":"...","message":"...","request_id":"...","details":{}}}`；422 也经过统一转换；不得泄露堆栈或秘密。写接口幂等；生产需认证和授权。

| Method | Endpoint | 关键请求/响应 |
|---|---|---|
| GET | `/health/live`, `/health/ready`（服务根路径） | 进程存活与依赖 readiness，避免泄露配置 |
| GET | `/datasets` | 可用数据版本、来源、时间范围、许可说明 |
| GET | `/dashboard/summary` | dataset_version、KPI、可用维度、缺失说明 |
| POST | `/products/search` | query, filters, dataset_version, page；返回 items, scores（注明来源） |
| GET | `/products/{id}` | 商品及标准属性、数据版本 |
| POST | `/products/compare` | product_ids（2–4）、dataset_version；矩阵与 unknown |
| POST | `/reviews/search` | query, product_ids, aspect, sentiment, language, page |
| POST | `/reviews/analyze` | 可选异步抽取任务，返回 job_id；禁止无预算全量调用 |
| GET | `/insights/topics` | dataset_version, category, date range 等；主题计数、分母 |
| GET | `/insights/opportunities` | 评分、组件权重、版本、证据 |
| POST | `/research/tasks` | query, dataset_version, constraints, budget；202 task_id |
| GET | `/research/tasks` | 分页历史与状态 |
| GET | `/research/tasks/{id}` | status, steps summary, usage, report_id |
| GET | `/research/tasks/{id}/stream` | SSE；支持 Last-Event-ID 或 cursor |
| POST | `/research/tasks/{id}/cancel` | 202 取消请求；worker 在节点间协作取消 |
| POST | `/research/tasks/{id}/retry` | 生成新尝试或新任务，明确父任务关系 |
| GET | `/research/reports/{id}` | markdown, sections, claims, evidence ids, limitations |
| GET | `/research/reports/{id}/download` | Markdown 文件，安全文件名 |
| GET | `/evidence/{id}` | 原文、出处、统计参数、版本、核验状态 |
| GET | `/evaluations/runs` | 真实评测列表 |
| POST | `/evaluations/runs` | 已登记 benchmark 与配置，202 异步执行 |
| GET | `/evaluations/runs/{id}` | metrics, results, version, errors |

研究请求示例：

```json
{
  "query": "分析自动喂食器卡粮与清洁问题",
  "dataset_version": "amazon-pet-sample-v1",
  "constraints": {"category": "Pet Supplies", "marketplace": null, "price_min": "50.00", "price_max": "100.00", "currency": "USD"},
  "budget": {"max_iterations": 5, "max_tool_calls": 20, "max_tokens": 20000, "timeout_seconds": 180}
}
```

`marketplace: null` 表示无市场筛选；币种、价格数据缺失时报告需说明被排除数量。所有预算为初始配置，不是承诺耗时。

任务状态：pending → planning → researching → verifying → writing → completed/partial/failed/cancelled；取消请求可设 cancelling，最终状态不可逆，retry 使用新 attempt 或 task。SSE 示例（`id` 使用 Redis Stream ID 或等价单调 ID）：

```text
id: 1700000000000-0
event: step.completed
data: {"task_id":"uuid","sequence":4,"node":"search_products","status":"researching","summary":"检索完成","result_count":12,"elapsed_ms":870}

```

事件类型：`task.status`, `step.started`, `step.completed`, `step.failed`, `evidence.added`, `usage.updated`, `report.ready`, `task.finished`, `heartbeat`。持久化状态后发事件；断线后按 cursor 重放，buffer 过期时通过 REST 获取快照；收到 terminal event 关闭连接。Nginx 对 SSE 关闭代理缓冲、配置合理读超时；worker 不依赖浏览器连接生命周期。

## 10. 项目目录（目标结构，按阶段建立）

```text
GlobalScout-AI/
├── AGENTS.md
├── README.md / README_EN.md
├── docs/
│   ├── GlobalScout_AI_Design.md
│   ├── architecture.md
│   ├── api_contract.md
│   ├── database_design.md
│   ├── evaluation_report.md
│   └── progress.md
├── backend/
│   ├── pyproject.toml
│   ├── uv.lock
│   ├── alembic.ini
│   ├── migrations/versions/
│   ├── app/
│   │   ├── main.py
│   │   ├── config.py
│   │   ├── api/v1/                 # products/reviews/insights/research/evaluations
│   │   ├── schemas/                # Pydantic DTO
│   │   ├── db/                     # models/session/repositories
│   │   ├── services/               # product/review/research/analytics
│   │   ├── rag/
│   │   │   ├── embeddings.py
│   │   │   ├── milvus_client.py
│   │   │   ├── collections.py
│   │   │   ├── filters.py
│   │   │   ├── hybrid_retriever.py
│   │   │   ├── reranker.py
│   │   │   └── evidence_builder.py
│   │   ├── algorithms/             # aspects/clustering/matching/scoring
│   │   ├── agents/                 # graph/state/planner/researcher/verifier/writer
│   │   ├── tools/                  # typed registry and business tools
│   │   ├── llm/                    # adapter, structured output, versioned prompts
│   │   ├── workers/                # Celery, ingestion/index/research tasks
│   │   └── observability/          # tracing, metrics, redaction
│   ├── mcp_server/                 # thin adapter over app.tools
│   ├── pipelines/                  # download/clean/import/extract/index
│   ├── training/                   # optional weak labeling/student training
│   ├── evaluation/                 # datasets, retrieval/aspect/agent/citation eval
│   └── tests/                      # unit/integration/e2e, fixtures
├── frontend/
│   ├── package.json
│   ├── package-lock.json
│   ├── vite.config.js
│   ├── index.html
│   ├── public/
│   ├── src/
│   │   ├── main.js
│   │   ├── App.vue
│   │   ├── router/index.js
│   │   ├── stores/                 # dataset/research/preferences/compare
│   │   ├── api/                    # http.js, products.js, research.js, sse.js
│   │   ├── composables/            # useResearchStream/useChart/usePagination
│   │   ├── layouts/AppShell.vue
│   │   ├── views/                  # Dashboard/Products/Competitors/Insights/Research/Report/Evaluation/Settings
│   │   ├── components/             # common/charts/products/research/evidence
│   │   ├── styles/                 # tokens.css/base.css/layout.css/utilities.css
│   │   ├── assets/
│   │   └── utils/                  # formatters/markdown sanitization
│   └── tests/                      # unit, component, e2e
├── infra/
│   ├── nginx/default.conf
│   ├── milvus/                    # pinned upstream compose config + init
│   └── docker/                    # backend/frontend Dockerfile
├── scripts/                       # bootstrap, seed, smoke, backup
├── data/                          # gitignored; only small synthetic fixtures committed
├── .github/workflows/ci.yml
├── compose.yaml
├── .env.example
├── .gitignore
└── LICENSE
```

Codex 不应一次创建所有空文件。先做纵向切片，通过验收后再扩展；目录名称和公开 API 契约修改时同步文档。模块依赖方向：API → service → repository/algorithm/retrieval；MCP 仅包装 tool registry；前端不复制后端业务评分逻辑。

## 11. 开发、测试与部署规范

下列命令是约定的交付目标，须在里程碑中实际实现并记录，当前尚不可运行。

```bash
# 基础设施
cp .env.example .env
docker compose up -d mysql redis etcd minio milvus
# 后端
cd backend
uv sync --all-groups
uv run alembic upgrade head
uv run uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
# 单独终端启动 worker（实现 Celery 后）
uv run celery -A app.workers.celery_app worker --loglevel=INFO
# 前端（仓库根目录另开终端）
cd frontend
npm ci
npm run dev
```

CI：`cd backend && uv run ruff check . && uv run pytest`；`cd frontend && npm ci && npm run lint && npm run test && npm run build`；Playwright 通过约定 `npm run test:e2e`。第一周建立 lockfiles 与 scripts，默认单测使用 deterministic fixture/mock provider；真实 Milvus/MySQL/Redis integration tests 单独标记，不默认调用付费模型。全栈部署 `docker compose up --build -d`，healthcheck + smoke test 验证；容器持久化 MySQL/Milvus/etcd/MinIO，配置 Nginx `/api` 与 SPA fallback。

安全要求：`.env`、API key、原始业务数据不得进 Git；日志脱敏；上传/导入限制文件大小与格式；绑定本地端口默认；网络访问使用白名单，避免 SSRF；商品评论/网页属于不可信内容，防 prompt injection；SQL 只接受参数化查询；LLM 只通过注册工具；敏感信息不写入模型 prompt；公开部署需认证/授权/数据隔离。LLM 调用成本和时间限制由后端 enforce，不只依赖 prompt。

## 12. 评测与实验计划

建立独立 `evaluation/` 数据集、基线、runner、结果文件、模型 revision、Git commit 与随机种子。真实业务效果不能由模拟数据证明。建议目标不是已取得结果或行业基准，先跑基线再修订。

| 模块 | 指标/挑战目标 | 方法 |
|---|---|---|
| 商品检索 | Recall@10 ≥85%；NDCG@10 相对基线提升 ≥10% | ESCI 或人工相关性集合；固定 gain 与候选池 |
| 约束检索 | 硬约束满足率；统计 unknown 排除率 | 价格/币种/类目过滤测试 |
| ABSA | 抽取 Micro-F1 ≥0.85；情感 Macro-F1 ≥0.85 | 人工标注，定义 span/属性匹配规则 |
| 痛点聚类 | NMI、纯度、noise ratio、人工一致性优于基线 | 主题人工标注与定性误差案例 |
| 实体匹配（P1） | Precision/Recall/F1，F1 ≥0.90 为挑战目标 | WDC，按实体组切分 |
| 研究 Agent | Task Success Rate ≥85% | 任务覆盖、工具输出、硬约束和证据核验，非单纯 LLM judge |
| 证据验证 | Citation Precision ≥95%；另报 coverage/recall | 独立人工判定支持性；引用存在不等于语义支持 |
| 数值 | 统计值正确率 ≥98% | 使用确定性程序复算、容许误差规则固定 |
| 成本延迟 | 单任务 token/cost、P50/P95、相对基线成本降幅 | 使用同模型、预算和数据，明确缓存冷/热 |
| 可靠性 | 取消、超时、重启、重复提交、索引失败恢复 | 故障注入与幂等断言；列明覆盖场景 |
| UI | 无关键流程阻塞、无控制台 error | Playwright：搜索→比较→研究→查看证据→导出；375/1280/1440px 验收 |

必做对照：① 关键词 vs dense vs hybrid vs +精排；② 普通聚类 vs 属性约束聚类；③ 单次 LLM/固定工作流 vs 动态研究 vs +验证。可选 ④ LLM vs student+fallback 的 F1/成本/回退率。不能提前填写实验结果。报告表中留空用 `未测` 表示。

## 13. 12 周实施路线（在职独立开发）

| 周 | 后端 / 算法 | 前端 / 工程 | 验收物 |
|---|---|---|---|
| W1 | 初始化 uv/FastAPI、配置、MySQL/Redis/Milvus Compose、数据许可确认 | Vue/Vite/JS、Router/Pinia、设计 tokens、AppShell、CI | 健康检查、可访问的控制台、基础 fixture 与 lint/test |
| W2 | datasets/products/reviews 迁移、幂等数据导入、最小真实样本 | Dashboard、商品列表/详情、加载/空/错误态 | 查询真实导入样本，版本与来源可见 |
| W3 | BGE-M3、Milvus collection/index、dense/sparse/RRF、精排基线 | 搜索筛选、分页、结果卡片 | 真实 Milvus 集成测试 + 检索评测基线 |
| W4 | ABSA schema、LLM adapter、证据位置验证、小样本人工标注 | 评论列表、属性情感标签、证据抽屉 | 评论原文可核验，首批 F1 基线 |
| W5 | HDBSCAN/BERTopic、属性约束聚类、统计口径 | 评论洞察图表、筛选联动 | 痛点主题报告与两组基线对比 |
| W6 | 竞品检索、属性归一化、机会评分 | 竞品对比矩阵、评分解释 | 商品比较闭环；unknown/缺失字段正确 |
| W7 | LangGraph Plan–Execute–Verify 初版、工具 registry | 新建研究表单、任务历史、报告基础布局 | 端到端 fixture 研究任务完成 |
| W8 | Celery、SSE、取消、预算、节点持久化与异常恢复；有余力实现 MCP | 实时工作台、重连、重试、任务时间线 | 可重启恢复、重复提交防护、SSE 实测 |
| W9 | Claim-Evidence、数值校验、引用验证、partial 路径 | 报告证据联动、状态标签、Markdown 导出 | 真实报告含可追溯证据与局限 |
| W10 | 独立检索/ABSA/Agent 评测、错误分析、成本记录 | 评测中心读取真实数据 | 可复现实验配置与结果；无伪造指标 |
| W11 | 批处理、缓存、压测；有资源可选蒸馏实验 | 响应式、可访问性、图表性能、UI polish、E2E | 核心 E2E 通过、性能报告与录屏素材 |
| W12 | Docker 部署、README、故障恢复测试、文档与简历 | Nginx、最终界面验收、演示流程 | v1.0、可运行 Demo、评测报告、3–5 分钟录屏 |

里程碑：W4 商品检索与 ABSA 可用；W8 研究闭环与可靠执行；W12 可运行、可评测、可演示。每周先写验收标准，完成后更新 `docs/progress.md`（完成项、测试命令和实际结果、未完成项、下一步、ADR）。如果超期，优先砍图片模型、实时平台、训练及复杂图谱，保留 P0 和真实评测。

## 14. 简历写法与交付成果

**项目名称**：GlobalScout AI —— 基于 Agentic RAG 的跨境电商智能选品与市场洞察平台。

**技术栈**：Python / FastAPI / LangGraph / MCP（若实现）/ Milvus / BGE-M3 / MySQL / Redis / Vue 3 / ECharts / Celery。

**简历条目模板（只填写已实现项和实测数字）**：

- 设计基于 LangGraph 的证据驱动研究 Agent，支持动态任务规划、业务工具调用、执行预算与结论验证，实现跨境电商商品研究的端到端闭环，在 [N] 个独立任务中达到 [X]% 完成率。
- 基于 Milvus 构建 BGE-M3 dense/sparse 多路召回、RRF 融合、业务属性过滤及 Cross-Encoder 精排，在 [数据集] 上将 NDCG@10 从 [X] 提升至 [Y]。
- 设计 LLM 属性级情感抽取与语义约束聚类算法，实现多语言评论痛点挖掘及原文定位，属性抽取 F1 达 [X]，聚类 [指标] 较基线提升 [Y]。
- 实现 Claim-Evidence 映射、确定性统计复算及引用验证机制，在 [N] 个结论样本上引用支持精度达到 [X]%，并对证据不足结论进行降级。
- 采用 FastAPI、Celery、Redis 构建长任务执行与恢复流程；通过 Vue 3、CSS3、JavaScript 和 ECharts 开发响应式研究控制台，实现 SSE 实时进度与证据交互。
- （可选）通过 LLM 弱监督与轻量模型蒸馏，在 Macro-F1 下降不超过 [X] 个百分点时降低 [Y]% 推理成本。

交付：中英文 README、架构图、数据库设计、API 文档、Docker Compose、测试套件、独立评测数据与运行脚本、真实实验报告、三到五分钟演示视频、简历和面试材料。面试重点：为什么 Milvus 混合检索、为何不用单一固定流程、如何证明证据可信、如何处理数据漂移/模型版本/低置信度、如何控制成本和处理失败、业务指标的统计口径。

## 15. 官方技术资料与参考

以下参考用于核对实现，非固定最新版本声明。

- Milvus BGE-M3 混合检索：[官方 2.6 文档](https://milvus.io/docs/v2.6.x/hybrid_search_with_milvus.md)
- Milvus 多向量检索与 RRF：[官方文档](https://milvus.io/docs/multi-vector-search.md)；部署：[Milvus 文档](https://milvus.io/docs)
- [PyMilvus](https://github.com/milvus-io/pymilvus)、[FlagEmbedding](https://github.com/FlagOpen/FlagEmbedding)、[BGE-M3 模型卡](https://huggingface.co/BAAI/bge-m3)
- [LangGraph](https://github.com/langchain-ai/langgraph)、[MCP Python SDK](https://github.com/modelcontextprotocol/python-sdk)、[BERTopic](https://github.com/MaartenGr/BERTopic)、[Langfuse](https://github.com/langfuse/langfuse)
- [Vue 3 Quick Start](https://vuejs.org/guide/quick-start.html)、[Vite](https://vite.dev/guide/)、[Vue Router](https://router.vuejs.org/guide/)、[Pinia](https://pinia.vuejs.org/)、[Element Plus](https://element-plus.org/)、[Apache ECharts](https://echarts.apache.org/)
- [Codex AGENTS.md 说明](https://learn.chatgpt.com/docs/agent-configuration/agents-md)

---

**第一步**：把本文放在 `docs/GlobalScout_AI_Design.md`，把 `AGENTS.md` 放到仓库根目录，使用 Codex 仅执行 W1。确认环境、UI shell 和最小测试通过后，再进入 W2。不要要求一次生成整个项目。
