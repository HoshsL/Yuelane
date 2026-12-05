# 项目脚本

`ai_review.py` 为 GitHub Actions PR 审查提供接口调用和结果整理；配置与使用见 [AI 辅助代码审查](../docs/AI_COLLABORATION.md)。

`ci_commits.py` 为 CI 选择推送中的各个提交或 PR 合并提交。

`start-local-ai.ps1` 使用本地 CUDA 运行程序和 GGUF 模型启动带密钥的回环 AI 服务，路径及配置见[项目 README](../README.md)。

`seed_demo_data.py` 创建五个本地演示档案，覆盖空档案、纯阅读、日常阅读、复习积压和高熟练五种状态。档案名以「演示 · 」开头，可在用户页直接切换；脚本不会修改其它档案。重复运行加 `--reset` 会先删除同名演示档案：

```shell
python scripts/seed_demo_data.py --scenario all --reset
```

可用 `--scenario cold|reader|steady|overdue|expert` 只重建一个场景。脚本遵循 `YUELANE_DATABASE_URL`，默认写入本地 `data/yuelane-local.db`。

在仓库根目录运行脚本测试：

```shell
python -m unittest discover -s scripts/tests -v
```
