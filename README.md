# GlobalScout AI

面向跨境电商的本地选品研究与市场洞察工作台。当前版本提供 Dashboard、数据样例和基础设施健康检查。真实商品、评论和研究任务的数据链路将按项目计划逐周接入。

## 环境

- Python 3.12.16、uv 0.13.12、Node.js 24.22.3、npm 11.16.0。
- 完整本地环境使用 Docker Engine 和支持 `include` 的 Docker Compose 2.20.3 或以上版本。Windows 使用 Linux 容器模式。
- 启动容器需要可用的 3306、6379、19530 端口。可在根目录的 `.env` 中调整端口。Milvus 的资源要求见 [官方安装前提](https://milvus.io/docs/v2.6.x/prerequisite-docker.md)。

## 本地启动

在项目根目录复制环境模板，在 `.env` 中填写 MySQL 普通用户和 root 的不同密码，以及 MinIO 的用户名和密码。`DATA_MODE=api` 显示真实空态。`DATA_MODE=fixture` 显示明确标注的构造样例。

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
| `GET /api/v1/dashboard/summary` | 返回数据模式、来源、版本、计数和类目覆盖。缺失计数为 `null`，构造样例的模式为 `fixture` |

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

用 `--input <本地文件路径>` 导入同结构的版本化 JSON，格式见[构造样例](backend/pipelines/fixtures/synthetic_pet_catalog.json)。入口接收最多 10 MiB 的单个文件。同一版本绑定源文件 SHA-256，文件内容变化时使用新版本。观测和评论时间需携带时区偏移，入库转换为 UTC。真实样本需具备来源和已核验的使用权限。

## 自动化验证

在 `backend/` 运行后端检查。最后一条需要先启动真实依赖容器并对测试库执行迁移，导入用例会写入单独版本的构造样例。

```powershell
uv run --locked ruff check .
uv run --locked ruff format --check .
uv run --locked pytest
uv run --locked pytest -m integration
```

在 `frontend/` 运行前端检查。E2E 使用构建产物和 Playwright 自带的 Chromium。

```powershell
npm run lint
npm run test
npm run build
npx playwright install --only-shell chromium
npm run test:e2e
```

[项目设计](docs/GlobalScout_AI_Design.md) · [W1 进度与验证记录](docs/progress.md)
