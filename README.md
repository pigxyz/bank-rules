# Bank Rules

适用于 Surge 和 Clash / Mihomo 的美国银行、跨境支付与香港银行域名分流规则。可以只订阅一份合并版，也可以分别指定三类服务的出口。

| 规则集 | 范围 | Surge | Clash / Mihomo |
| --- | --- | --- | --- |
| **Bank** | 43 个后缀 + 25 个精确主机名 | [Bank.list](rule/Surge/Bank.list) | [Bank.yaml](rule/Clash/Bank.yaml) |
| USBank | 美国银行与信用卡，30 条 | [USBank.list](rule/Surge/USBank.list) | [USBank.yaml](rule/Clash/USBank.yaml) |
| Payment | 支付与汇款，21 条 | [Payment.list](rule/Surge/Payment.list) | [Payment.yaml](rule/Clash/Payment.yaml) |
| HKBank | 香港银行，17 条 | [HKBank.list](rule/Surge/HKBank.list) | [HKBank.yaml](rule/Clash/HKBank.yaml) |
| PaymentIP（可选） | 14 条 IPv4 网段，独立于 Bank | [PaymentIP.list](rule/Surge/PaymentIP.list) | [PaymentIP.yaml](rule/Clash/PaymentIP.yaml) |

查看[域名后缀](domains.csv)、[精确主机及出处](hosts.csv)和[可选支付网段](networks.csv)。所有规则均由使用者指定出口。分类按常见用途划分，部分域名也承载同一机构其他地区或产品的流量。

## 单独订阅

[查看 42 个机构和服务的订阅索引](SERVICES.md)。例如 [Wise](rule/Surge/Services/Wise.list)、[PayPal](rule/Surge/Services/PayPal.list)、[Chase](rule/Surge/Services/Chase.list) 和 [Braintree](rule/Surge/Services/Braintree.list) 可分别指定策略。单项先于分类和合集匹配。路径区分大小写，Services/USBank 只包含 U.S. Bank，顶层 USBank 则覆盖整个美国银行分组。

## 快速接入

示例引用本仓库的 main 分支。示例使用 `DIRECT`，也可换成配置中已有的策略名。将规则放在希望覆盖的通用规则及最终兜底之前。已有 PayPal 或券商规则时，排在前面的规则优先。

### Surge

把下一行加入现有的 `[Rule]` 段。

```ini
RULE-SET,https://raw.githubusercontent.com/pigxyz/bank-rules/main/rule/Surge/Bank.list,DIRECT
```

### Clash / Mihomo

将以下条目合并到现有的 `rule-providers` 和 `rules`，保留其他配置。

```yaml
rule-providers:
  Bank:
    type: http
    behavior: classical
    url: https://raw.githubusercontent.com/pigxyz/bank-rules/main/rule/Clash/Bank.yaml
    path: ./ruleset/Bank.yaml
    interval: 86400

rules:
  - RULE-SET,Bank,DIRECT
```

如果想单独控制 PayPal 和 Wise 所在的支付组，把示例中的文件名换成 `Payment.list` 或 `Payment.yaml`。Mihomo 中同时改用对应的提供者名称、缓存路径及规则引用。多组并用时，每组使用唯一名称和路径。合并版已包含三个分组。

## 可选的支付 IP 补充规则

默认使用 Bank 即可。需要处理只有 IP 的连接时，再单独添加 PaymentIP。以下示例中的 DIRECT 请按需替换。应保持与 Payment 的目标策略一致，建议放在域名规则之后、地域及兜底规则之前。no-resolve 避免仅为这一规则主动解析域名，已有 IP 的连接仍可能匹配。

Surge 的 no-resolve 已写入列表。

```ini
RULE-SET,https://raw.githubusercontent.com/pigxyz/bank-rules/main/rule/Surge/PaymentIP.list,DIRECT
```

Mihomo 在引用处设置 no-resolve。

```yaml
rule-providers:
  PaymentIP:
    type: http
    behavior: classical
    url: https://raw.githubusercontent.com/pigxyz/bank-rules/main/rule/Clash/PaymentIP.yaml
    path: ./ruleset/PaymentIP.yaml
    interval: 86400

rules:
  - RULE-SET,PaymentIP,DIRECT,no-resolve
```

网段来自 [PayPal API 端点说明](https://www.paypal.com/us/cshelp/article/what-are-the-internet-protocol-ip-addresses-for-paypal-server-endpoints-ts1056)及 [Braintree 官方说明](https://developer.paypal.com/braintree/docs/reference/general/braintree-ip-addresses)所列的 [JSON](https://assets.braintreegateway.com/json/ips.json)。收录 PayPal 的 8 段和 Braintree production.cidrs 中额外的 6 段。64.4.245.128/25 已由 64.4.240.0/21 覆盖。未收录独立云主机 IP。PayPal 的范围可能同时用于生产及沙箱。服务商公布的地址范围不能证明每个 IP 仅服务于特定 App。PayPal 建议优先使用 DNS，Braintree 提醒地址可能变化。此处为人工核对的快照，发布更新前请复核上游。

## 匹配边界

- 精确 DOMAIN 只匹配指定主机。例如 Wise 页面引用的 dq8dwmysp7hk1.cloudfront.net 不会覆盖整个 CloudFront。工银亚洲的两个网银入口单独匹配，避免把工行大陆网站一并纳入。部分资源可能在同一集团或多个商户间共用。
- 来源与复测见 [核验记录](VERIFY.md)。

- 使用 DOMAIN-SUFFIX。例如 `wise.com` 匹配根域和 `api.wise.com`，不会匹配 `notwise.com` 或 `wise.com.example.org`。
- 支付服务可能被其他网站嵌入。规则也会影响这些网站向支付服务发出的请求。
- 未加入宽泛关键词、整段公共云 IP 或公共 CDN 通配规则。只看到 IP、第三方身份验证或未收录接口时，仍可能命中其他规则。
- 规则不验证网站身份，也不保证网银登录、支付或转账可用。请从机构官方渠道进入账户。

## 维护

[每周检查与发布指南](MAINTENANCE.md) · [规则核验记录](VERIFY.md)

GitHub Actions 每周检查公开参考源、代表主机 DNS 和 Braintree 生产网段。网段变化时生成候选文件供审核。工作流不直接改动订阅。

后缀维护在 domains.csv，精确域名和来源维护在 hosts.csv，支付 IPv4 网段维护在 networks.csv。提交前核对机构官网和域名用途，尽量使用范围最小的独立域名。不要提交个人链接、账号或请求日志。

```sh
python3 scripts/build.py
python3 scripts/build.py --check
python3 scripts/test_rules.py
```

需要 Python 3.9 或更新版本，无第三方依赖。生成器会拒绝重复和相互包含的后缀，并拦截部分常见公共后缀。新增域名仍需人工审核。请一起提交 CSV 和生成的规则。GitHub Actions 检查生成结果和匹配样例，不会自动改写仓库。
