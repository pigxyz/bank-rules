"""Compare outputs and test offline routing fixtures."""
import csv
import ipaddress
from pathlib import Path

root = Path(__file__).resolve().parents[1]


def rows(name):
    with (root / name).open(encoding="utf-8") as f:
        return list(csv.DictReader(f))


def rules(group):
    surge = (root / f"rule/Surge/{group}.list").read_text().splitlines()
    clash = (root / f"rule/Clash/{group}.yaml").read_text().splitlines()
    entries = [s.removesuffix(",no-resolve") for s in surge[1:]]
    if clash != [surge[0], "payload:"] + [f"  - '{r}'" for r in entries]:
        raise ValueError(f"Format mismatch for {group}")
    if group == "PaymentIP" and not all(r.endswith(",no-resolve") for r in surge[1:]):
        raise ValueError("Missing no-resolve")
    return [s.split(",") for s in entries]


cases = {r["example"]: r["group"] for r in rows("domains.csv")}
for r in rows("hosts.csv"):
    cases[r["host"]] = r["group"]
    cases["other." + r["host"]] = None
cases.update(dict.fromkeys(["api.wise.com", "api-m.paypal.com", "api.paypal.com"], "Payment"))
cases.update(dict.fromkeys([
    "notwise.com", "wise.com.example.org", "paypal.com.example.org", "evilchase.com",
    "www.boc.cn", "www.icbc.com.cn", "www.cmbchina.com", "www.hsbc.com.cn",
    "za.group", "www.schwab.com", "other.cloudfront.net", "v.icbc.com.cn",
    "other.squarecdn.com", "other.zaticdn.com", "sandbox.braintreegateway.com",
]))
for group in ("Bank", "USBank", "HKBank", "Payment"):
    entries = rules(group)
    suffixes = tuple("." + v for k, v in entries if k == "DOMAIN-SUFFIX")
    exact = {v for k, v in entries if k == "DOMAIN"}
    for host, expected in cases.items():
        actual = host in exact or ("." + host).endswith(suffixes)
        required = expected is not None and group in ("Bank", expected)
        if actual != required:
            raise ValueError(f"Unexpected match for {host} in {group}")
    print(group, len(cases), "cases passed")

expected = [ipaddress.ip_network(r["network"]) for r in rows("networks.csv")]
actual = [ipaddress.ip_network(v) for k, v in rules("PaymentIP") if k == "IP-CIDR"]
probes = {ip + n for net in expected for ip in [net.network_address, net.broadcast_address] for n in [-1, 0, 1]}
for ip in probes:
    if any(ip in net for net in actual) != any(ip in net for net in expected):
        raise ValueError(f"Network mismatch for {ip}")
print("PaymentIP", len(probes), "boundary cases passed")

for family in ("Surge", "Clash"):
    ext = "list" if family == "Surge" else "yaml"
    paths = list((root / "rule" / family / "Services").glob("*." + ext))
    combined = [entry for path in paths for entry in rules("Services/" + path.stem)]
    if sorted(combined) != sorted(rules("Bank")):
        raise ValueError(f"{family} service sets do not match Bank")
print(len(paths), "service pairs checked")
