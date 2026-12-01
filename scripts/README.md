# 项目脚本

`ai_review.py` 为 GitHub Actions PR 审查提供接口调用和结果整理；配置与使用见 [AI 辅助代码审查](../docs/AI_COLLABORATION.md)。

`ci_commits.py` 为 CI 选择推送中的各个提交或 PR 合并提交。

在仓库根目录运行脚本测试：

```shell
python -m unittest discover -s scripts/tests -v
```
