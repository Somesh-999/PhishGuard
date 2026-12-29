"""Optional live checks: DNS, TLS certificate, domain age. Page content is never fetched."""
import ipaddress
import json
import socket
import ssl
from datetime import datetime, timezone
from urllib.request import Request, urlopen

_UA = "PhishGuard/2.0 (https://github.com/; security scanner)"


def _dns(host):
    return {a[4][0] for a in socket.getaddrinfo(host, 443, type=socket.SOCK_STREAM)}


def live_checks(r):
    facts, found = [], []
    try:
        ips = _dns(r["host"])
    except (OSError, UnicodeError):
        return ["DNS: the name did not resolve (offline, removed or mistyped)."], found
    try:
        parsed = [ipaddress.ip_address(i) for i in ips]
    except ValueError:
        return ["DNS: returned an unparseable address."], found
    if not all(p.is_global for p in parsed):
        return ["Points to a private or local network, so live checks were skipped."], found

    ip = sorted(str(p) for p in parsed)[0]
    facts.append(f"Server IP: {ip}")

    try:
        with socket.create_connection((ip, 443), timeout=4) as sock:
            ctx = ssl.create_default_context()
            with ctx.wrap_socket(sock, server_hostname=r["host"]) as tls:
                issuer = dict(x[0] for x in tls.getpeercert()["issuer"])
                facts.append(
                    "Valid certificate from " + issuer.get("organizationName", "unknown issuer")
                )
    except ssl.SSLCertVerificationError:
        found.append({"points": 35, "message": "The HTTPS certificate is invalid or does not match."})
    except OSError:
        facts.append("Certificate: could not connect.")

    try:
        req = Request(
            "https://rdap.org/domain/" + r["domain"],
            headers={"User-Agent": _UA, "Accept": "application/rdap+json"},
        )
        with urlopen(req, timeout=4) as res:
            events = json.load(res)["events"]
        born = next(e["eventDate"] for e in events if e["eventAction"] == "registration")
        age = (
            datetime.now(timezone.utc)
            - datetime.fromisoformat(born.replace("Z", "+00:00"))
        ).days
        facts.append(f"Domain registered {age} days ago")
        if age < 90:
            found.append({"points": 30, "message": f"Very new domain ({age} days old)."})
    except (OSError, ValueError, KeyError, TypeError, StopIteration):
        facts.append("Domain age: unavailable.")
    return facts, found