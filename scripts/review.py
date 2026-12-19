"""Read-only weekly review. Only writes a report and candidate files under review/."""
import csv
import hashlib
import ipaddress
import json
import shutil
import socket
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path

import build

ROOT = build.ROOT
OUT = ROOT / "review"
FEED = "https://assets.braintreegateway.com/json/ips.json"
REFS = {
    "forecho Bank": "https://raw.githubusercontent.com/forecho/broker-rules/main/rule/Surge/Bank.list",
    "blackmatrix7 PayPal": "https://raw.githubusercontent.com/blackmatrix7/ios_rule_script/master/rule/Surge/PayPal/PayPal.list",
}


def fetch(url):
    return subprocess.check_output(["curl", "-q", "--fail", "--silent", "--show-error",
                                    "--proto", "=https", "--max-time", "25", "--retry", "1",
                                    "--max-filesize", "1048576", url], timeout=60)


def digest(data):
    lines = sorted({s.strip() for s in data.decode("utf-8-sig").splitlines()
                    if s.startswith(("DOMAIN,", "DOMAIN-SUFFIX,", "DOMAIN-KEYWORD,",
                                     "USER-AGENT,", "IP-CIDR,", "IP-CIDR6,", "PROCESS-NAME,"))})
    if not lines:
        raise ValueError("No recognized rules")
    return {"count": len(lines), "sha256": hashlib.sha256("\n".join(lines).encode()).hexdigest()}


def read_csv(file):
    with (ROOT / file).open(encoding="utf-8", newline="") as stream:
        return list(csv.DictReader(stream))


def proposed(data, manual):
    raw = json.loads(data)["production"]["cidrs"]
    if not isinstance(raw, list) or not 1 <= len(raw) <= 100:
        raise ValueError("Review feed size")
    result = []
    for value in raw:
        if not isinstance(value, str) or "/" not in value:
            raise ValueError("Expected CIDR")
        net = ipaddress.IPv4Network(value)
        if not net.is_global or net.is_multicast or net.prefixlen < 20:
            raise ValueError("Review range")
        if any(net.subnet_of(n) for n in manual):
            continue
        if any(net.overlaps(n) for n in manual + result):
            raise ValueError("Review overlap")
        result.append(net)
    if not result:
        raise ValueError("Empty candidate")
    return sorted(result)


def candidate(manual, updated, destination):
    with tempfile.TemporaryDirectory() as folder:
        d = Path(folder)
        for f in ("domains.csv", "hosts.csv", "scripts/build.py", "scripts/test_rules.py"):
            (d / f).parent.mkdir(exist_ok=True)
            shutil.copyfile(ROOT / f, d / f)
        text = "service,network\n" + "".join(f"PayPal,{n}\n" for n in manual)
        (d / "networks.csv").write_text(text + "".join(f"Braintree,{n}\n" for n in updated))
        for cmd in [["build.py"], ["build.py", "--check"], ["test_rules.py"]]:
            subprocess.run([sys.executable, *cmd], cwd=d / "scripts", check=True)
        for f in ("networks.csv", "rule/Surge/PaymentIP.list", "rule/Clash/PaymentIP.yaml"):
            (destination / f).parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(d / f, destination / f)


def resolves(host):
    try:
        return bool(socket.getaddrinfo(host, 443, type=socket.SOCK_STREAM))
    except OSError:
        return False


def review():
    OUT.mkdir(exist_ok=True)
    if (OUT / "candidate").exists():
        raise FileExistsError("Archive the previous review/candidate before running again")
    report = ["# Bank Rules 周检", "", datetime.now(timezone.utc).isoformat(timespec="minutes"), ""]
    failed = False
    baseline = json.loads((ROOT / "references.json").read_text())
    for name, url in REFS.items():
        try:
            now = digest(fetch(url))
            old = baseline[name]
            state = "无变化" if now == old else "内容有变化，请人工比对"
            report.append(f"- [{name}]({url}) {state}（{old['count']} → {now['count']}）")
            if now != old:
                report.append(f"  - 当前摘要 `{now['sha256']}`")
        except Exception as exc:
            failed = True
            report.append(f"- {name} 未能核对（{type(exc).__name__}）")
    try:
        rows = read_csv("networks.csv")
        if {r["service"] for r in rows} != {"PayPal", "Braintree"}:
            raise ValueError("Unexpected services")
        manual, current = [[ipaddress.IPv4Network(r["network"]) for r in rows if r["service"] == name]
                           for name in ("PayPal", "Braintree")]
        updated = proposed(fetch(FEED), manual)
        additions = sorted(set(updated) - set(current))
        removals = sorted(set(current) - set(updated))
        report.append(f"- [Braintree]({FEED}) 新增 {len(additions)} 段，移除 {len(removals)} 段")
        if additions or removals:
            report.extend(f"  - {label} `{net}`" for label, nets in
                          [("新增", additions), ("移除", removals)] for net in nets)
            candidate(manual, updated, OUT / "candidate")
            report.append("- 已生成并校验候选文件，未修改正式规则。")
    except Exception as exc:
        failed = True
        report.append(f"- Braintree 获取或校验失败（{type(exc).__name__}），保留原规则。")
    hosts = sorted({r["example"] for r in read_csv("domains.csv")} | {r["host"] for r in read_csv("hosts.csv")})
    with ThreadPoolExecutor(6) as pool:
        missing = [h for h, ok in zip(hosts, pool.map(resolves, hosts)) if not ok]
    report += [f"- DNS 检查 {len(hosts)} 个代表主机，{len(missing)} 个未解析。单次异常不删规则。"]
    report.extend(f"  - `{h}`" for h in missing)
    report.append("- PayPal 官方网段为人工复核项。域名参考源只比较摘要，不自动导入。")
    text = "\n".join(report) + "\n"
    (OUT / "report.md").write_text(text, encoding="utf-8")
    print(text)
    return int(failed or len(missing) == len(hosts))


if __name__ == "__main__":
    sys.exit(review())
