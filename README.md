# 空笼 · 小型救助中心宠物笼隔断复用测量

芦花救助站替空置笼位清洗和配装隔断。站员以前用尺寸标签挑面板，擦拭来源、前后夹件以及台架偏移各记在不同纸上。项目把待复用物资、空笼擦拭签条、独立台架测距和按栏型的统计参考串联，向保洁和保管人员返回可入复用区的签牌。演示只涉及空笼位和合成台架数据。

| 角色 | 工作 |
|---|---|
| operator | 登记待检隔断、空笼确认及擦拭、台架测量和提交模型 |
| admin | 登记空笼资产、参考批次，独立点物并签回库 |
| viewer | 查看库存、清洁证据、台架分布和签牌 |

1. 08:45 检查 `LH-CAGE-01` 已空置，槽宽 390 mm 使用挂钩。
2. 08:50 领隔断 `DIV-A390` 和前后各两枚固定夹。
3. 09:00 录保洁擦拭和冲洗两项凭证。
4. 09:05 在演示 30 N 空台架记一次偏移，超出以往分布就留待处理。
5. 09:12 重扫擦拭签后另量 2.02 mm，重新计算参考分布。
6. 09:15 确认前后夹件均齐，核对本栏型参考样本。
7. 09:18 主管签复用区标牌，保留实际偏移见证与物品串码。

## 启动及调用

```sh
cp .env.example .env
docker compose config --quiet
docker compose up -d --build --wait
docker compose exec -T backend python -m scripts.seed_demo
```

用 `docker compose port gateway 80` 找端口，`GET /health` 为连通检查，`GET /openapi.json` 为接口契约。 `POST /auth/login` 收 `username`、`password` 并签 Bearer Token。演示账号 `admin`、`operator`、`viewer` 的密码依次为 `admin-wangxu-demo`、`operator-wangxu-demo`、`viewer-wangxu-demo`。

用 `GET /cage-divider-stock` 查看样例库存，`GET /clean-load-references/hook` 看挂钩栏型参考。 `POST /divider-candidates` 后依序在 `/divider-candidates/{code}/wipe-slips`、`/bench-loads`、`/distribution-screen`、`/reuse-release` 写证据、分析与提交审批；轮询 `GET /jobs/{id}` 并查看 `GET /divider-candidates/{code}`。

## 台架送修与换算

原台架送修、替换台架读数有偏差时，按栏型用 `POST /bench-pair-readings` 登记两台台架对同一隔断的成对读数（含清洁批）。 `POST /bench-conversions/{family}/fit` 用全部成对读数拟合线性换算，并按清洁批轮流留出整批验算：留不出足够训练对、或留出批的换算判定与原台架判定不一致时返回 409 且不启用。验算通过即启用并自动入队重判。新台架读数照常照录；启用后对待定（hold）测次按换算后的原台架读数重判，超出配对范围的测次暂扣。重判分批落库、幂等，`POST /bench-conversions/{family}/rejudge` 可从未判完的测次续跑。 `POST /bench-conversions/{family}/disable` 停用换算后，凭换算重判签出的隔断停止签发（停用与领用同时提交时先办成的算数），已签出的保留原凭证。签牌在 `GET /divider-candidates/{code}` 的 `release` 中附照录原读数、换算读数与换算依据。

| 部件 | 作用 |
|---|---|
| Python 3.12 / FastAPI | 物资、持有、点物和审批 |
| SciPy / NumPy | Box-Cox 转换和高斯参考区 |
| PostgreSQL | 实物位置、擦拭签、台架与库存结论 |
| Redis / Nginx | 心跳与网关 |
| Docker Compose | 启动与健康 |

`.env.example` 含端口、数据库、JWT 和样例控制。初次可覆盖 `DEMO_ADMIN_PASSWORD`、`DEMO_OPERATOR_PASSWORD`、`DEMO_VIEWER_PASSWORD`。关闭样例用 `SEED_DEMO=false`。本机进入 `backend/` 安装依赖后设 `DATABASE_URL`、`REDIS_URL`、`JWT_SECRET`、`PROJECT_ID`，运行 `uvicorn main:app` 和 `python -m core.queue_worker`。

## 模型

用同栏型、同模拟固定负载的历史空笼试验估计 Box-Cox 幂变换，再对转换值拟合均值与样本标准差。至少 18 个有效点、两个保洁批次且数据非平坦。现场位移转换后给标准差位置与模型尾概率，同时检查演示绝对限。更换擦拭签条、重新测量或新增参考会使先前统计报告失效。入复用区还独立核对安装宽度、空置、夹件两侧对等和操作人。

`backend/domain/` 存库存、清洁、载荷模型与入库规则，`backend/migrations/` 存实体。 `RailFamily` 见 `domain/contracts.py` 和迁移 010。MIT License，见 [LICENSE](LICENSE)。
