"""Exercise the weekly job without network access or changes to the working tree."""
import ipaddress
import json
import tempfile
from pathlib import Path
from unittest.mock import patch
import review


def feed(*nets):
    return json.dumps({"production": {"cidrs": nets}}).encode()


manual = [ipaddress.ip_network("64.4.240.0/21")]
for data in (b"{}", b"not json", feed(), feed("10.0.0.0/24"), feed("1.0.0.0/8"),
             feed("64.4.245.128/25"), feed("63.146.102.0/26", "63.146.102.0/27")):
    try:
        review.proposed(data, manual)
    except (KeyError, ValueError):
        continue
    raise AssertionError("Unsafe or incomplete source accepted")

assert review.digest(b"# old\nDOMAIN,a.test") == review.digest(b"# new\nDOMAIN,a.test")
assert review.digest(b"DOMAIN,a.test") != review.digest(b"DOMAIN,b.test")
with tempfile.TemporaryDirectory() as tmp:
    out = Path(tmp)
    before = (review.ROOT / "networks.csv").read_bytes()
    with patch.object(review, "OUT", out), patch.object(review, "REFS", {}), \
            patch.object(review, "resolves", return_value=True), patch.object(review, "fetch") as fetch:
        fetch.return_value = b"{}"
        assert review.review() == 1 and not (out / "candidate").exists()
        fetch.return_value = feed("64.4.245.128/25", "63.146.102.0/26")
        assert review.review() == 0
        for file in ["networks.csv", "rule/Surge/PaymentIP.list", "rule/Clash/PaymentIP.yaml"]:
            result = (out / "candidate" / file).read_text()
            assert "63.146.102.0/26" in result and "64.4.245.128/25" not in result
        assert before == (review.ROOT / "networks.csv").read_bytes()
print("Review tests passed")
