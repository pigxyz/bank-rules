# 维护与发布

## 首次发布

把本目录中的文件直接放在独立仓库根目录，包括隐藏的 `.github/workflows/`。不要上传整个上级目录。建议仓库名为 `bank-rules`。README 使用 pigxyz/bank-rules 的 main 分支。使用自己的副本时请替换仓库地址。

在默认分支上启用 GitHub Actions 后，选择 **Actions → Weekly review → Run workflow** 手动跑一次。先查看首页摘要和下载的 bank-rules-review 附件。两条工作流均只请求仓库内容读取权限，无需填写个人令牌。

## 什么时候会更新

- 每次推送和拉取请求都会检查生成结果、域名和 IP 匹配样例及周检异常处理。
- 每周日 22:30 UTC（北京时间每周一 06:30）计划运行一次 Weekly review。任务实际启动时间由 GitHub 调度。公开仓库连续 60 天没有活动时，定时任务可能被停用。详见 [GitHub 定时运行说明](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows#schedule)。
- 每次周检生成 report.md。报告与可选的候选文件通过 Actions 附件提供，请在保留期内下载。工作流请求保留 30 天。没有变更时不会创建空提交。
- 审核后的改动合并到订阅指向的分支时，正式规则才会改变。客户端何时取得更新取决于各自刷新设置。

## 复核范围

| 来源 | 自动执行 | 需要维护者判断 |
|---|---|---|
| [Braintree 官方 JSON](https://assets.braintreegateway.com/json/ips.json) | 比较生产 CIDR，排除被手工维护的 PayPal 段覆盖的范围。存在变化时，重新生成和测试候选文件 | 确认增删合理，再将 candidate 内三个文件按原目录合并 |
| [PayPal 官方端点](https://www.paypal.com/us/cshelp/article/what-are-the-internet-protocol-ip-addresses-for-paypal-server-endpoints-ts1056) | 保留已审核的 PayPal 地址段 | 网页可能需要浏览器验证，按月人工复核并同时检查 Braintree 重叠 |
| [forecho Bank](https://github.com/forecho/broker-rules/blob/main/rule/Surge/Bank.list)、[blackmatrix7 PayPal](https://github.com/blackmatrix7/ios_rule_script/blob/master/rule/Surge/PayPal/PayPal.list) | 比较已识别规则的排序去重摘要，忽略注释及更新时间 | 核对上游历史和机构来源，只采纳有必要的条目。审核完将报告中的新计数和摘要写回 references.json |
| 本项目主机 | 对域名后缀对应的代表地址及所有精确主机做 DNS 检查 | 区分地区、暂时解析失败与域名退役。成功解析也不能证明服务可用或归属不变 |

参考源不自动导入。周检不访问个人账户，不收集交易或设备数据。脚本在数据源获取或解析异常时标记失败。即使其他来源可用，也应先检查完整报告。如果不使用 PaymentIP，可以忽略相关候选文件。

## 本地运行

需有 Python 3.9+ 和 curl。前三条校验与构建命令不需要联网，最后一条访问公开来源。

```sh
python3 scripts/build.py --check
python3 scripts/test_rules.py
python3 scripts/test_review.py
python3 scripts/review.py
```

本地输出保存在被 Git 忽略的 review/。已有 candidate 目录时，请先将其归档，以免混合两次结果。test_review.py 使用模拟数据，输出中的示例增删不代表实际变化。

调整 CSV 后运行 `python3 scripts/build.py`，再运行上面的离线校验。单项订阅文件名由 service 字段派生。重命名前需考虑订阅兼容性。若生成器发现旧文件，先检查需要保留的订阅路径。修改条数后同步核对 README 的统计。提交前查看变动，确保没有个人配置或请求日志。
