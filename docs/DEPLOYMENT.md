# 本地与托管部署

两种模式共用文章、词义、复习、练习和报告。SQLite 适用于本地部署，也可以用于验证托管账户流程。

## 本地模式

`YUELANE_AUTH_REQUIRED=false` 时，首次使用进入档案引导。已有档案可在同一台设备上切换。文章库共享，学习记录按档案划分。启动步骤见 [项目 README](../README.md)。

## 托管账户模式

使用单独的数据库和 HTTPS 反向代理。前端构建部署为静态站点，`/api/v1` 反向代理到同源 FastAPI，其他应用路径回退到 `index.html`。部署代理应限制登录请求频率，避免缓存 API 响应，并让应用端口只接受代理访问。

1. 设置 `YUELANE_AUTH_REQUIRED=true`、`YUELANE_AUTO_CREATE_SCHEMA=false` 和 `YUELANE_SESSION_COOKIE_SECURE=true`。
2. 使用 PostgreSQL 时安装 `python -m pip install -e './backend[postgres]'`，将 `YUELANE_DATABASE_URL` 指向 `postgresql+psycopg://` 连接串。SQLite 托管试运行可使用独立的本地文件。
3. 运行 `python -m alembic -c backend/alembic.ini upgrade head`。
4. 运行 `python -m app.create_admin <账户名>`，按终端提示输入初始密码。随后启动应用，从「用户 → 账户管理」创建、启用或停用读者账户。
5. 通过 HTTPS 确认登录、退出、账户停用、私有内容隔离和匿名入口的行为。仅在本机明文 HTTP 试运行时，可以设置 `YUELANE_SESSION_COOKIE_SECURE=false`。

服务端通过会话 Cookie 验证账户和角色。读者能访问已提供的公共内容及自己的导入文章、分组、练习、词汇、进度和报告。管理员能管理账户状态。停用账户立即撤销其会话，学习历史保留。网页链接导入及其他外部能力契约见 [功能 API](./API.md)。

PostgreSQL 回归测试可通过 `YUELANE_TEST_POSTGRES_URL` 指向专用测试数据库后运行 `python -m pytest backend/tests/test_postgres_migrations.py`。测试在随机命名的独立 schema 中执行空库迁移、旧进度升级和账户隔离验证，完成后删除该测试 schema；不要将生产数据库用于测试。
