"""Generate deterministic Surge and Mihomo rule sets using Python 3.9+."""
import argparse
import ipaddress
import csv
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
GROUPS = ("USBank", "Payment", "HKBank")
LABEL = re.compile(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?")
BLOCKED = {"com.hk", "co.uk", "com.cn", "com.au", "co.jp", "co.nz", "co.in",
           "amazonaws.com", "cloudfront.net", "azurewebsites.net", "github.io",
           "cloudflare.com", "akamai.net", "akamaized.net", "googleapis.com"}


def matches(host, domain):
    return host == domain or host.endswith("." + domain)


def valid(host):
    labels = host.split(".")
    return (len(host) <= 253 and len(labels) > 1 and labels[-1].isalpha()
            and all(LABEL.fullmatch(label) for label in labels))


def generate():
    sets = {key: [] for key in GROUPS}
    seen = set()
    with (ROOT / "domains.csv").open(encoding="utf-8", newline="") as stream:
        rows = csv.DictReader(stream)
        if rows.fieldnames != ["group", "service", "domain", "example"]:
            raise ValueError("Unexpected CSV header")
        for i, row in enumerate(rows, 2):
            group, service, domain, host = row.values()
            if (group not in sets or not service.strip() or not valid(domain)
                    or not valid(host) or not matches(host, domain) or domain in BLOCKED):
                raise ValueError(f"Invalid row {i}: {domain}")
            if any(matches(domain, old) or matches(old, domain) for old in seen):
                raise ValueError(f"Overlapping suffix at row {i}: {domain}")
            sets[group].append(domain)
            seen.add(domain)
    if not all(sets.values()):
        raise ValueError("Empty group")
    exact = {key: [] for key in GROUPS}
    with (ROOT / "hosts.csv").open(encoding="utf-8", newline="") as stream:
        for row in csv.DictReader(stream):
            group, host = row["group"], row["host"]
            if (not valid(host) or host in BLOCKED or not row["source"].startswith("https://")
                    or any(matches(host, old) for old in seen)
                    or any(host in entries for entries in exact.values())):
                raise ValueError(f"Invalid or redundant host: {host}")
            exact[group].append(host)
    sets["Bank"] = list(seen)
    exact["Bank"] = [h for entries in exact.values() for h in entries]
    for group, domains in sets.items():
        rules = ["DOMAIN," + h for h in sorted(exact[group])]
        rules += ["DOMAIN-SUFFIX," + domain for domain in sorted(domains)]
        yield from formats(group, rules)
    services = {}
    for file, col, kind in [("domains", "domain", "DOMAIN-SUFFIX"), ("hosts", "host", "DOMAIN")]:
        with (ROOT / (file + ".csv")).open(encoding="utf-8", newline="") as f:
            for row in csv.DictReader(f):
                key = (row["group"], row["service"])
                services.setdefault(key, []).append(kind + "," + row[col])
    index = ["# 单项订阅", "", "单项规则已包含在对应分类和 Bank 中。单独指定策略时，请放在合集之前。", "",
             "|分类|机构或服务|规则数|Surge|Mihomo|", "|---|---|---:|---|---|"]
    used = set()
    for (group, name), entries in sorted(services.items()):
        slug = re.sub("[^A-Za-z0-9]", "", name)
        if not slug or slug.lower() in used or not re.fullmatch(r"[A-Za-z0-9 .-]+", name):
            raise ValueError(f"Review service name: {name}")
        used.add(slug.lower())
        key = f"Services/{slug}"
        index.append(f"|{group}|{name}|{len(entries)}|[list](rule/Surge/{key}.list)|[yaml](rule/Clash/{key}.yaml)|")
        yield from formats(key, sorted(entries))
    yield "SERVICES.md", "\n".join(index) + "\n"
    networks = []
    with (ROOT / "networks.csv").open(encoding="utf-8", newline="") as stream:
        for row in csv.DictReader(stream):
            net = ipaddress.IPv4Network(row["network"])
            if (not net.is_global or net.is_multicast or net.prefixlen < 20
                    or any(net.overlaps(other) for other in networks)):
                raise ValueError(f"Review network: {net}")
            networks.append(net)
    if not networks:
        raise ValueError("Missing networks")
    yield from formats("PaymentIP", [f"IP-CIDR,{n}" for n in sorted(networks)])


def formats(group, rules):
    header = f"# {group} | {len(rules)} rules\n"
    surge = [r + ",no-resolve" if r.startswith("IP-CIDR,") else r for r in rules]
    yield f"rule/Surge/{group}.list", header + "\n".join(surge) + "\n"
    yield f"rule/Clash/{group}.yaml", header + "payload:\n" + "".join(f"  - '{r}'\n" for r in rules)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true", help="compare without writing")
    args = parser.parse_args()
    outputs = dict(generate())
    stale = [p for p in (ROOT / "rule").glob("*/Services/*") if p.is_file()
             and p.relative_to(ROOT).as_posix() not in outputs]
    if stale:
        raise SystemExit(f"Review obsolete service files: {stale}")
    for name, body in outputs.items():
        out = ROOT / name
        if args.check:
            if not out.exists() or out.read_bytes() != body.encode():
                raise SystemExit(f"Rebuild required: {name}")
        else:
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_bytes(body.encode())
    print(len(outputs), "outputs verified" if args.check else "outputs built")


if __name__ == "__main__":
    main()
