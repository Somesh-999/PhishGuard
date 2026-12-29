"""Explainable, rule-based URL analysis. Never visits the URL."""
import ipaddress
import re
from difflib import SequenceMatcher
from urllib.parse import urlsplit

BRANDS = {
    "paypal": {"paypal.com", "paypal.me"},
    "google": {"google.com", "google.co.in", "googleapis.com", "g.co"},
    "amazon": {"amazon.com", "amazon.in", "amazon.co.uk"},
    "apple": {"apple.com", "icloud.com"},
    "microsoft": {"microsoft.com", "live.com", "outlook.com", "office.com"},
    "facebook": {"facebook.com", "fb.com", "fb.me"},
    "instagram": {"instagram.com"},
    "netflix": {"netflix.com"},
    "flipkart": {"flipkart.com"},
    "paytm": {"paytm.com", "paytmbank.com"},
    "hdfcbank": {"hdfcbank.com"},
    "icicibank": {"icicibank.com"},
    "sbi": {"sbi.co.in", "onlinesbi.sbi"},
    "whatsapp": {"whatsapp.com", "wa.me"},
    "telegram": {"telegram.org", "t.me"},
}
SHORTENERS = {
    "bit.ly", "tinyurl.com", "t.co", "goo.gl", "is.gd", "ow.ly",
    "cutt.ly", "rb.gy", "shorturl.at", "t.ly", "rebrand.ly", "tiny.cc",
}
RISKY_TLDS = {
    "tk", "ml", "ga", "cf", "gq", "xyz", "top", "zip", "click", "work",
    "country", "kim", "loan", "men", "review", "date", "stream", "download",
}
WORDS = (
    "login", "verify", "secure", "account", "update", "confirm", "signin",
    "password", "kyc", "reward", "wallet", "banking", "unlock", "suspend",
    "reactivate", "billing", "invoice", "payment", "refund", "gift",
)
SECOND_LEVEL = {"co", "com", "org", "net", "gov", "ac", "edu"}
HOMOGLYPHS = str.maketrans("0135lIO", "oleslIO")


def _registrable(host: str) -> str:
    labels = host.split(".")
    if len(labels) >= 3 and len(labels[-1]) == 2 and labels[-2] in SECOND_LEVEL:
        return ".".join(labels[-3:])
    if len(labels) >= 2:
        return ".".join(labels[-2:])
    return host


def grade(findings):
    score = min(sum(f["points"] for f in findings), 100)
    verdict = "High risk" if score >= 60 else "Suspicious" if score >= 30 else "Low risk"
    return {"score": score, "verdict": verdict, "level": verdict.split()[0].lower()}


def _brand_twin(name: str):
    """Return a brand whose name is ~identical to `name` after homoglyph folding."""
    folded = name.translate(HOMOGLYPHS)
    for brand in BRANDS:
        if name == brand:
            continue
        if SequenceMatcher(None, folded, brand).ratio() >= 0.84:
            return brand
    return None


def analyze(raw: str) -> dict:
    url = (raw or "").strip()
    if not url or len(url) > 2048 or re.search(r"\s", url):
        raise ValueError("Enter one web address, without spaces, up to 2048 characters.")
    if "://" not in url:
        url = "https://" + url
    try:
        parts = urlsplit(url)
        host = (parts.hostname or "").rstrip(".")
        # force port validation
        parts.port
    except ValueError:
        raise ValueError("That address is malformed. Check it and try again.")
    if parts.scheme not in ("http", "https"):
        raise ValueError("Enter a valid http or https address, like example.com.")
    if not host:
        raise ValueError("Enter a valid http or https address, like example.com.")

    try:
        ipaddress.ip_address(host)
        is_ip = True
    except ValueError:
        is_ip = False

    if not is_ip and "." not in host:
        raise ValueError("Enter a valid http or https address, like example.com.")

    domain = host if is_ip else _registrable(host)
    official = any(domain in official_set for official_set in BRANDS.values())
    findings = []

    def flag(condition, points, message):
        if condition:
            findings.append({"points": points, "message": message})

    flag(parts.scheme == "http", 15,
         "No HTTPS, so data sent to this site is not encrypted.")
    flag(is_ip, 35,
         "Uses a raw IP address instead of a domain name.")
    flag("@" in parts.netloc, 40,
         "Has '@' in the address, which hides the real destination.")
    flag("xn--" in host, 30,
         "Uses international characters that can imitate other letters.")
    flag(domain in SHORTENERS, 30,
         "Link shortener, so the final destination is hidden.")
    flag(not is_ip and host.split(".")[-1] in RISKY_TLDS, 20,
         f"The .{host.split('.')[-1]} ending is often abused.")
    sub_count = host.count(".")
    flag(not is_ip and sub_count >= 3, 20,
         "Has an unusually long chain of subdomains.")
    flag(host.count("-") >= 2, 15,
         "Domain contains several hyphens.")
    flag(len(url) > 90, 10, "Very long address.")
    try:
        port = parts.port
    except ValueError:
        port = None
    flag(port not in (None, 80, 443), 15,
         "Uses an unusual port number.")

    text = (host + parts.path).lower()
    brand = next(
        (b for b in BRANDS if b in text and domain not in BRANDS[b]),
        None,
    )
    flag(brand and not official, 40,
         f"Mentions '{brand}' but is not on its official domain.")

    hits = [w for w in WORDS if w in (text + "?" + parts.query.lower())]
    flag(hits and not official, min(10 * len(hits), 25),
         "Pressure or sign-in words: " + ", ".join(hits) + ".")

    if not is_ip:
        name = domain.split(".")[0]
        twin = _brand_twin(name)
        flag(twin and not official and not brand, 45,
             f"Looks like a misspelling of '{twin}'.")

    return {
        "url": url,
        "host": host,
        "domain": domain,
        "findings": findings,
        **grade(findings),
    }