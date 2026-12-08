# 墨污 · 古董钢笔笔囊出墨斑迹凝集排检

墨岸修复台接收同批九支钢笔，登记笔囊年代和墨液来源。旧手工做法按颜色分组，可能把不同年代笔囊混洗、仍有敞口旧墨上架，也容易把一次失败的快洗误记为已交接。系统保存实物序号与封袋，把斑迹分组与材料兼容规则合并，监督逐位置复测后释放工作台。演示数据均为合成数据。

| 角色 | 能力 |
|---|---|
| operator | 录笔、光学斑、旧墨封条，运行聚类，编排水洗架并登记复测 |
| admin | 审计与独立交接签发 |
| viewer | 查接修、模型分组和架位证据 |

## 一班剧本

1. 09:00 查看 `INKBANK-B4` 接修记录与古式 `BENCH-V` 架位。
2. 09:08 按台架传感器抄 `INKLOG-01.csv` 和 `INKLOG-02.csv`，两点墨密约 0.35、0.32。
3. 09:15 核查旧墨封袋。未封的 `PEN-05` 需要隔离处理。
4. 09:20 估计两组墨斑，较窄渗透组有多个年代和墨源。
5. 09:25 按实际兼容性只编同年代同墨源的 `SPOT-01`、`SPOT-02` 至古式架。
6. 09:34 架位一编号样卡仍有 0.16 的墨密，单卡判返洗并登记复洗。
7. 09:42 复测每架位连交三张卡，两孔读数中位分别约 0.03、0.04 且共识均通过，主管独立签交接。
8. 09:45 签发释放古式工作台，接下一批。

## 运行

```sh
cp .env.example .env
docker compose config --quiet
docker compose up -d --build --wait
docker compose exec -T backend python -m scripts.seed_demo
```

用 `docker compose port gateway 80` 找网关，`GET /health` 健康检查，`GET /openapi.json` 为契约。 `POST /auth/login` 接收 `username`、`password`。后续带 Bearer Token。默认账号 `admin`、`operator`、`viewer`，依次使用 `admin-wangxu-demo`、`operator-wangxu-demo`、`viewer-wangxu-demo`。

`GET /repair-intake` 查实物和封袋，`POST /blot-cluster-jobs` 计算待排组，`GET /jobs/{id}` 查任务。通过 `/rinse-batches` 指定样斑和台架，用 `/rinse-batches/{code}/members/{speckle}/specimens` 复验，主管在 `/rinse-batches/{code}/handoff` 签交接。

| 组件 | 职责 |
|---|---|
| Python 3.12 / FastAPI | 接修、隔离、编排和验收 |
| NumPy / scikit-learn | 周期色角、标准缩放、Ward 聚类 |
| PostgreSQL | 封袋、笔囊、实物和交接 |
| Redis | worker 心跳 |
| Nginx | API 网关 |
| Docker Compose | 五服务部署和健康检查 |

`.env.example` 保存三端口、数据库和令牌配置。初次自动 seed 可覆盖 `DEMO_ADMIN_PASSWORD`、`DEMO_OPERATOR_PASSWORD`、`DEMO_VIEWER_PASSWORD`，`SEED_DEMO=false` 禁用。进入 `backend/` 安装 `requirements.txt`，配置 `DATABASE_URL`、`REDIS_URL`、`JWT_SECRET`、`PROJECT_ID` 后启动 `uvicorn main:app` 和 `python -m core.queue_worker`。

## 分组

墨密、色角正余弦、渗透宽度和轮廓长标准化后，使用 Ward 凝聚聚类拟合待洗样斑。按组内中位渗透宽度赋稳定编号，记录训练 SHA-256 及最后合并距离。至少需要六件与足够差异；聚类只是编架条件。年代、墨类、封袋、台架容量独立检验。复测放行线沿用原斑四分之一与 0.08 两者中较严的阈值（`min(0.08, 原斑密度×0.25)`，读数等于放行线判清楚）。

## 架位三卡复测与档案一致性

浅斑笔在每个架位复测时连交三张样卡；靠近放行线的读数会在阈值两侧跳动，若档案只取最新一张卡，结论就会随每张卡翻转。系统的档案结论改为该架位**全部样卡的中位共识**：三张卡时中位数判定等价于 2-of-3 多数，单张跳卡不再能单独翻转档案；每张卡自身的判定与读数仍原样留痕，`GET /rinse-batches/{code}` 的 `rack[]` 同时返回 `result`（共识结论）、`median_density`、`release_line`、`card_count` 与逐卡 `cards` 证据。

一致性与规模约束由数据库和写路径共同保证：

- **重试幂等**：`rinse_specimens.card_ref` 全局唯一，写入使用 `ON CONFLICT (card_ref) DO NOTHING`；同一卡引用重试返回原记录与原结论，不新增卡、不重复生成结论；同卡引用但读数不同返回 409。
- **并发单结论**：每次提交先对 `rinse_batches` 行 `FOR UPDATE` 加锁并检查交接封存，两人同时提交同一架位会串行化；档案是架位级唯一的聚合结果，不存在两份结论。
- **交接封存**：主管在所有架位共识均为 `clear` 且与录入人不同时才能签发；`bench_handoffs` 后该批次任何样卡写入都返回 409，架位档案保持签发时结论，重复签发同样被拒绝。
- **规模与性能**：迁移 `040_rack_consensus.sql` 将台架容量上限放宽到 100000、为 `rinse_specimens(speckle, id)` 建索引，批量契约每批最多 10000 个架位；300 架位 × 3 卡 = 900 次提交加档案回读在本地端到端约 10–20 秒（预算 120 秒）。NumPy/scikit-learn 改为 worker 聚类时惰性导入，API 进程常驻内存约 67–140 MB（预算 256 MB，视是否加载科学栈）。

`backend/domain/` 含接修、聚类、兼容和复测，`backend/migrations/` 定义实物状态。 `Era`、`InkFamily`、`WashResult` 定义于 `domain/contracts.py` 与迁移 010/030。MIT License，见 [LICENSE](LICENSE)。

## 目录结构

```text
├── backend/                        FastAPI 应用、业务处理和后台任务
│   ├── main.py                     应用入口，注册 API 路由并在启动时执行数据库迁移
│   ├── Dockerfile                  构建 API 和 worker 共用的 Python 镜像
│   ├── requirements.txt            Python 依赖清单
│   ├── core/                       运行配置、权限、数据库、审计与任务队列
│   │   ├── config.py               读取数据库、Redis 和应用运行配置
│   │   ├── auth_routes.py          登录和身份查询接口
│   │   ├── jobs.py                 后台任务入队与状态查询
│   │   └── queue_worker.py         从 PostgreSQL 取任务，执行后记录结果并更新 Redis 心跳
│   ├── domain/                     笔囊登记、墨迹聚类、清洗材料兼容和复测
│   │   ├── routes.py               业务 API 的路由入口
│   │   ├── speckle_scans.py        接收笔囊斑迹扫描的测量值
│   │   ├── residue_clustering.py   对残墨斑迹进行聚类
│   │   ├── rinse_compatibility.py  检查清洗与材料、残墨的兼容性
│   │   ├── clearance_cards.py      架位样卡幂等录入与三卡中位共识档案
│   │   ├── rack_consensus.py       放行线计算与三卡中位裁决规则
│   │   ├── bench_handoffs.py       核验复测证据并交接工位
│   │   ├── tasks.py                为 worker 注册本项目的异步任务
│   │   └── seed.py                 准备业务演示数据
│   ├── migrations/                 按编号执行的 PostgreSQL 迁移，覆盖接修登记、清洗批次、冲洗验收与架位共识规模
│   │   ├── 001_core.sql            创建账号、审计事件和任务队列表
│   │   └── 040_rack_consensus.sql  放宽架位容量、卡查询索引（共识写读路径）
│   └── scripts/                    演示环境初始化命令
│       └── seed_demo.py            初始化演示账号并导入业务样例
├── gateway/                        Nginx 网关配置
│   └── default.conf                转发 HTTP 请求到 API，并限制登录频率
├── .env.example                    本地启动所需的环境变量示例
└── docker-compose.yml              编排网关、API、worker、PostgreSQL 与 Redis
```
