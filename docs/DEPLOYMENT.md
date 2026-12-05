# 本地与托管部署

本地运行见 [README](../README.md)。本地模式默认关闭账户认证，仅适合同一设备的可信用户，不能直接暴露到公网。

## 托管模式现状

应用支持管理员创建、启停读者账户，服务端会话认证和个人数据所有权检查；可使用 PostgreSQL。当前仓库的 `compose.yaml`、前端 Vite 和后端 `--reload` 都面向开发，默认关闭认证，不能直接作为公网生产部署。`/api/v1/health` 仅检查进程，不代表数据库或 AI 服务健康。

## 部署步骤

1. 准备独立 PostgreSQL 数据库、HTTPS 域名和反向代理。安装后端及 PostgreSQL 驱动：`python -m pip install -e './backend[postgres]'`，另按 `backend/requirements-nlp.txt` 安装句法模型。
2. 配置 `YUELANE_AUTH_REQUIRED=true`、`YUELANE_AUTO_CREATE_SCHEMA=false`、`YUELANE_SESSION_COOKIE_SECURE=true`，并将 `YUELANE_DATABASE_URL` 指向 PostgreSQL 的 `postgresql+psycopg://` 连接串。密钥只配置在服务端。
3. 在同一环境运行 `python -m alembic -c backend/alembic.ini upgrade head`，再运行 `python -m app.create_admin <账户名>`，通过交互输入初始密码。启动不带 `--reload` 的 FastAPI 服务。
4. 使用 `npm --prefix frontend ci` 和 `npm --prefix frontend run build` 构建静态文件。通过 HTTPS 代理同源 `/api/v1` 到后端，其余前端路由回退到 `index.html`；不要对 API 响应做共享缓存。后端和数据库只允许可信网络访问。
5. 登录管理员账户，在「用户 → 账户管理」创建读者；当前没有公开自助注册流程。通过部署环境变量统一配置 AI，托管账户不能使用个人 AI 或订阅源设置。

## 正式上线前验证

- 在反向代理实施基于真实客户端地址的登录限流；应用自带限流存放在进程内，不跨进程共享，代理地址配置错误也可能让用户共用限额。
- 使用专用测试 PostgreSQL 设置 `YUELANE_TEST_POSTGRES_URL`，运行 `python -m pytest backend/tests/test_postgres_migrations.py`，再验证空库迁移、升级及多个账户的数据隔离。未配置该变量时测试会跳过。
- 在真实 HTTPS 环境测试登录、退出、账户停用、匿名访问及跨账户读取；核实部署凭据和数据访问边界。
- 配置数据库备份、恢复演练、日志、告警、容量和负载测试。个人 JSON 导出不是整库备份恢复方案。
- 检查文章来源授权及第三方 AI 数据处理方式；根据用户数量评估模型并发、超时和费用。

仓库未提供完整生产编排、监控或规模容量保证。部署方需要完成上述验证，再决定公开范围。
