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

本机 Compose 的 `ps` 无法连接 Docker Engine 命名管道，本机浏览器检查使用已安装的 Edge。提交 `5388a4c` 的 GitHub Actions 已成功启动 Compose 容器，并通过真实 MySQL、Redis 和 Milvus 的 `pytest -m integration`。前端 CI 的 lint、单测和生产构建已通过，Chromium 安装及 E2E 仍在运行。 [W1 GitHub Actions 验收记录](https://github.com/dsj221/Product-Selection/actions/runs/46833392932)

### 数据来源核对

Amazon Reviews 2023 仍是首个候选历史数据源。McAuley Lab 说明其无法为这份数据指定许可证。W1 使用项目自建构造样例。真实样本的本地使用及再分发权限是 W2 数据准入待确认项。 [数据发布方说明](https://huggingface.co/datasets/McAuley-Lab/Amazon-Reviews-2023/discussions/1)

Dashboard 横幅使用内置 imagegen 生成，交付文件为 `frontend/src/assets/dashboard-globe.webp`。生成提示词如下。

> Use case: stylized-concept. Asset: wide decorative masthead for a premium enterprise SaaS called GlobalScout AI. A three-dimensional globe with geographic continents traced in crisp tiny periwinkle light points and fine latitude lines, with just two understated orbital paths. Wide landscape composition. Globe on the far right with enough top and bottom room for cropping, left two thirds a very dark uniform indigo (#17173c) with lots of quiet negative space for live HTML typography. Midnight indigo and restrained blue-violet only, subtle realistic lighting, polished product-art direction. No text, no letters, no logos, no charts, no statistics, no watermarks.

### W2 待办 · W1 验收通过后推进

1. 核验并记录宠物用品样本的使用权限、来源、快照时间与哈希。
2. 使用 SQLAlchemy 和 Alembic 建立数据集、商品、评论表，实现小样本的幂等导入。
3. 将 Dashboard 摘要接入真实记录，增加商品列表、详情、来源和版本展示，验证重复导入与缺失字段。
