# 岩阶 · 攀岩馆定线复攀定级

岩阶汇集抱石线路盲测复攀记录，对照馆内基准拟合难度，再由审核员签发当前岩点版本的等级牌。

## 北檐抱石馆的定线班次

北檐抱石馆的 2 位定线员在两个墙区每周调换岩点，分别请 4 位复攀者测试，1 位审核员决定配牌。原先用纸条收集“更难 / 更易”，容易把改点前后的记录混在一起，同一位复攀者换场再爬会被重复计为独立意见，单靠试攀组内部比较也无法确定相对参考级别。上游是岩点布局与匿名复攀提交，前台排班通过等级牌清单确认当日可展示版本。

| 账户 | 角色 | 操作 |
|---|---|---|
| operator@demo.local | operator | 登记墙区、线路、复攀代码，收集或封存比较，提交评估或改版。 |
| reviewer@demo.local | reviewer | 读取墙区、盲测和模型摘要，设墙区基准，签发等级牌。 |
| viewer@demo.local | viewer | 查看当前等级牌。 |

演示账户密码统一为 `Demo-Repair-2026`。定线员使用复攀者代码登记结果，汇总中只公开独立人数。

1. 08:45 查北墙 `NORTH`，灰脊 `ANCHOR-N` 的基准为 V2，至少需要三位独立复攀者。
2. 09:10 核对暮桥 `BRIDGE` 的封存场次，四人曾和灰脊比较。
3. 09:25 在晨隙 v1 的 `R-AURORA-1` 场次录入第三位复攀者 `CL-03`，记为比暮桥难。
4. 09:50 封存场次。假设误用南区基准，登记会被拒绝。
5. 10:05 排入模型任务，核对连接情况、独立人数、难度和锚定概率。
6. 10:25 发现第四位复攀者完成了直接对照，登记 `R-AURORA-2` 并封存。此前评估需重新计算。
7. 11:00 审核员依据新证据签发晨隙 v1 等级牌，前台读取当前墙区清单。
8. 14:40 晨隙脚点由 24 改至 25，发出新试攀版本。旧牌自动撤下，旧比较留档。
9. 15:10 补录的晚到 `R-AURORA-2` 判为作废，借它连上灰脊基准的线路一并失效撤牌，重算合格后再挂。

## 启动和调试

```sh
cp .env.example .env
docker compose config --quiet
docker compose up -d --build --wait
docker compose exec -T backend python -m scripts.seed_demo
```

- 网关 `http://localhost:18541`，OpenAPI `/openapi.json`，交互式 API 文档 `/docs`。
- FastAPI 直连端口 19541，PostgreSQL 端口 18041。Redis 与 worker 留在容器网络。
- Compose 提供 Nginx 网关、FastAPI、Python worker、PostgreSQL 和 Redis。就绪检查 `/api/ready` 验证数据库、Redis 与 worker 心跳。
- Python 3.11、FastAPI、Pydantic、Psycopg、NumPy、SciPy。开发时在 `backend/` 安装 `requirements.txt`，设置 `DATABASE_URL`、`REDIS_URL`、`JWT_SECRET`。运行 `uvicorn app:app` 和 `python -m worker`。
- `COMPOSE_PROJECT_NAME` 和门户端口由 `.env` 提供，`DB_PASSWORD` 配置演示数据库，`JWT_SECRET` 签发 JWT，`SEED_DEMO` 控制启动时加载演示数据。共享环境请生成独立密钥并关闭演示数据。
- `backend/domain/` 按墙区与改版、盲测、模型、前台等级牌分工。迁移文件依次初始化墙区、复攀记录和等级牌。通用任务、JWT 与数据库连接在 `backend/foundation/`。
- `docker compose down` 停止栈。保留数据库卷即可续用数据。

## 调用入口

| 操作 | API |
|---|---|
| 登录与身份 | `POST /api/auth/login` · `GET /api/auth/me` |
| 墙区与基准 | `GET/POST /api/walls` · `PUT /api/walls/{zone_code}/anchor` |
| 岩点版本 | `GET /api/walls/{zone_code}/route-versions` · `POST /api/walls/{zone_code}/routes` · `POST /api/route-versions/{version_id}/revise` |
| 复攀证据 | `GET/POST /api/blind-testers` · `GET/POST /api/route-versions/{version_id}/repeat-rounds` · `POST /api/repeat-rounds/{round_id}/comparisons` · `POST /api/repeat-rounds/{round_id}/close` · `POST /api/repeat-rounds/{round_id}/void` |
| 模型与等级牌 | `POST /api/route-versions/{version_id}/grade-assessments` · `GET /api/jobs/{job_id}` · `GET /api/grade-assessments/{assessment_id}` · `POST /api/route-versions/{version_id}/plaque` |
| 前台查验 | `GET /api/grade-board?zone=NORTH` · `GET /api/grade-board?experience=true`（体验班 V3 及以下） |

## 评估口径

封存场次的两条当前版本形成一个带复攀代码的比较。每人每对线路只取最早封存的意见，正反顺序归一化。仅计算目标所在连通分量，目标必须与同墙区基准相连，直接参与目标比较的独立复攀者必须达标。基准得分固定为 0，Bradley–Terry 对每对路线计算 `P(A 更难) = sigmoid(sA - sB)`，用 L-BFGS-B 最小化带 0.25 L2 惩罚的负对数似然。输出目标相对基准的 logit、对应概率和建议 V 级，示例规则按一个 logit 一档，四舍五入后截到 V0–V12。

发牌评估还要做留一复算：在全墙区轮流拿掉每一位复攀者的全部意见，按上面的原口径重算目标线。任何一次复算出现独立人数不足或连不上基准，就不能稳定复算，本次评估空牌待补测。各次同档就直接挂该档；只出现相邻两档时，先按出现次数、次数相同再按误标代价选一档，并在评估里写明理由（低标代价高于高标，避免新人爬到比牌子更难的线）；档位跨度超过相邻一档就继续补测。评估记录全量 `evidence_state`、`consensus_state`、每轮复算与选择理由。

相同版本与证据会产生相同的 SHA-256 指纹和推荐值。评估也记录未就绪的原因。签发时锁定墙区并复核指纹、目标版本、未封存场次和合议状态，使改点、补录与发牌互斥。旧等级只存档，前台清单始终显示当前在用版本。某场复攀作废后，凡借该场证据连上基准的线路都会因指纹变化而失效：前台立即撤牌，线路退回试攀，重新评估合格后才能再挂。本项目的 V 级换算是演示馆内规则。

枚举位置见 `foundation/auth.py` 与 `migrations/000_foundation.sql` 的账户角色，`migrations/010_wall_inventory.sql` 与 `domain/revisioning.py` 的线路状态，`migrations/020_blind_comparisons.sql` 与 `domain/blind_rounds.py` 的场次状态，`migrations/020_blind_comparisons.sql` 与 `domain/blind_api.py` 的比较意见，以及 `migrations/030_grade_plaques.sql` 与 `domain/evidence_selection.py` 的评估结果。

许可证见 [LICENSE](LICENSE)。
