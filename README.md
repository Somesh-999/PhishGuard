<div align="center">

# 🛡️ PhishGuard

**Read the link before it reads you.**

An explainable, rule-based phishing-link and message scanner — paste a URL, SMS, or email and see *which* warning signs it carries, *why* each one matters, and *what to do next*.

[![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![Flask](https://img.shields.io/badge/Flask-3.x-000000?logo=flask&logoColor=white)](https://flask.palletsprojects.com/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](./LICENSE)
[![Tests](https://img.shields.io/badge/tests-pytest-0A9EDC?logo=pytest&logoColor=white)](./test_app.py)
[![PRs Welcome](https://img.shields.io/badge/PRs-welcome-brightgreen.svg)](./CONTRIBUTING.md)

</div>

---

## 📖 Table of contents

- [Why PhishGuard](#-why-phishguard)
- [Features](#-features)
- [Screenshots](#-screenshots)
- [Quick start](#-quick-start)
- [How scoring works](#-how-scoring-works)
- [JSON API](#-json-api)
- [Live checks](#-live-checks)
- [Security model](#-security-model)
- [Project structure](#-project-structure)
- [Configuration](#-configuration)
- [Running the tests](#-running-the-tests)
- [Deployment](#-deployment)
- [Roadmap](#-roadmap)
- [License](#-license)

---

## 💡 Why PhishGuard?

Most link scanners are black boxes: they return a number and move on. PhishGuard is different in three ways:

| | Typical scanner | **PhishGuard** |
|---|---|---|
| **Explanation** | "Malicious" | Every point is shown with its reason and weight |
| **Page fetching** | Opens the URL to look at it | **Never requests page content** — analysis is pure string inspection |
| **Live checks** | Full page load | Only DNS, TLS certificate, and public RDAP — **SSRF-guarded** |
| **Persistence** | Sends URLs to a cloud | Local SQLite; query strings stripped before saving |
| **UX** | Utilitarian form | Animated score dial, 3D tilt cards, dark/light theme, reduced-motion support |

PhishGuard is designed to be **transparent by construction** — you can read `detector.py` in five minutes and understand exactly why a link scored what it did.

---

## ✨ Features

### Scanning

- **URL analysis** — HTTPS, raw IPs, `@`-in-authority tricks, IDN/punycode homographs, shorteners, risky TLDs, subdomain chains, hyphen abuse, brand-in-subdomain spoofing, misspelling detection via `SequenceMatcher`, pressure words, unusual ports
- **Message analysis** — extracts up to 10 unique links from an SMS or email, dedupes them, and scores four social-engineering cue categories:
  - Creates urgency
  - Asks for secrets (OTP, password, PIN, CVV, card number)
  - Promises money or prizes
  - Mentions identity checks (KYC, Aadhaar, PAN)
- **Explainable scoring** — every finding carries `{points, message}`. Nothing is a mystery.

### Live checks (optional, off by default in the API)

- **DNS** — resolves the host, reports the IP; refuses private / loopback / link-local / multicast ranges before any socket is opened
- **TLS** — connects on port 443 with correct SNI (`server_hostname`), reports the certificate issuer, or flags an invalid/mismatched certificate
- **Domain age** — queries public RDAP (`rdap.org`), flags domains younger than 90 days

### History & dashboard

- SQLite-backed scan history (WAL mode, indexed by `created`)
- Per-row **delete** and a CSRF-protected **Clear history**
- **CSV export** of the full history
- Query strings and fragments are **stripped** before saving — no tokens or tracking IDs hit disk

### UI / UX

- Animated conic-gradient **score dial** with eased count-up
- Pointer-driven **3D tilt** and **spotlight** on result cards
- **Scroll-reveal** via `IntersectionObserver`
- **Magnetic** primary buttons
- **Dark / light theme** toggle, persisted in `localStorage`, respects `prefers-color-scheme`, applied before first paint (no flash)
- **Particle network** background that pauses when the tab is hidden
- **Animated "Anatomy of a phishing link"** panel with 7 clickable fragments, severity coloring, keyboard navigation (arrow keys), and a "How to verify a link safely" checklist
- Everything gated by `prefers-reduced-motion`

### Accessibility

- Skip-to-content link, semantic landmarks, `aria-current` on nav
- `role="status"` + `aria-live="polite"` on the scan overlay and verdict
- Focus-visible rings everywhere
- Screen-reader-only labels on the icon-only delete buttons

### Security

- CSP, `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy`, `Permissions-Policy`
- HttpOnly + `SameSite=Lax` session cookies; optional `COOKIE_SECURE=1`
- CSRF token on every mutating form
- SSRF guard on live checks (no private IPs)
- Max request body 16 KB, max URL length 2048, max scan text 5000 chars

---

## 🖼️ Screenshots

> Add your screenshots to `docs/` and reference them here.

| Scanner (dark) | Scanner (light) |
|---|---|
| ![Scanner dark](docs/screenshot-scanner-dark.png) | ![Scanner light](docs/screenshot-scanner-light.png) |

| Verdict | Dashboard |
|---|---|
| ![Verdict](docs/screenshot-verdict.png) | ![Dashboard](docs/screenshot-dashboard.png) |

---

## 🚀 Quick start

### Requirements

- Python **3.10+**
- `pip`

### Install & run

```bash
git clone https://github.com/<your-username>/phishguard.git
cd phishguard

python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate

pip install -r requirements.txt
cp .env.example .env               # then edit SECRET_KEY
python app.py
```

Open **<http://127.0.0.1:5000>**.

### One-liner (no clone)

```bash
pip install flask && curl -sL https://raw.githubusercontent.com/<your-username>/phishguard/main/app.py -o app.py
```

> You still need the other files (`detector.py`, `scanner.py`, `intel.py`, `templates/`, `static/`) — cloning is recommended.

### Try these samples

| Input | Expected verdict |
|---|---|
| `https://www.google.com` | Low risk · 0 |
| `https://bit.ly/abc` | Suspicious · 30 |
| `http://paypal.verify-account-login.xyz` | High risk · 100 |
| `URGENT: your KYC expires today. Verify at http://paypa1-secure.xyz/login or be blocked.` | High risk · 75 |

More examples: see [`examples.md`](./examples.md) (50 ordered test cases).

---

## 🧮 How scoring works

Every finding adds points. The per-URL score is `min(sum(findings), 100)`.

| Band | Score | Verdict |
|---|---|---|
| 🟢 **Low risk** | 0–29 | Few warning signs. Not a guarantee of safety. |
| 🟡 **Suspicious** | 30–59 | Verify through the official app or website. |
| 🔴 **High risk** | 60–100 | Do not open it or share any details. |

### URL rules (in `detector.py`)

| Rule | Points | Why |
|---|---|---|
| No HTTPS | +15 | Data not encrypted in transit |
| Raw IP address | +35 | No domain to verify |
| `@` in authority | +40 | Hides the real destination |
| IDN / punycode (`xn--`) | +30 | Homograph attacks |
| Link shortener | +30 | Final destination hidden |
| Risky TLD (`.xyz`, `.top`, `.tk`, …) | +20 | Frequently abused |
| Subdomain chain (≥3 dots) | +20 | Brand names stuffed into subdomains |
| ≥2 hyphens in host | +15 | Common in spoofs |
| URL length > 90 | +10 | Hides the real domain |
| Non-standard port | +15 | Legitimate sites use 80/443 |
| Brand in host but not official domain | +40 | `paypal.com.evil.xyz` |
| Pressure / sign-in words | +10 each, capped +25 | `login`, `verify`, `account`, … |
| Misspelling of a brand | +45 | `paypa1`, `g00gle`, `amaz0n` |

### Message rules (in `scanner.py`)

For multi-word input, cue categories add **+15 each** to the aggregate verdict (separate from per-URL scores):

- Urgency — `urgent`, `immediately`, `within 24`, `expires`, `suspended`, `blocked`
- Secrets — `otp`, `password`, `pin`, `cvv`, `card number`
- Prizes — `winner`, `lottery`, `prize`, `reward`, `cashback`, `refund`
- Identity checks — `kyc`, `verify your`, `aadhaar`, `pan card`

The aggregate verdict is `grade(max(per-URL scores) + 15 × cue_count)`.

> **Note:** the JSON API (`/api/scan`) returns the **per-URL** verdict only. The web UI shows the aggregate verdict for messages.

---

## 🔌 JSON API

### `POST /api/scan`

**Request**

```json
{ "url": "http://paypal.verify-account-login.xyz" }
```

**Response (200)**

```json
{
  "url": "http://paypal.verify-account-login.xyz",
  "host": "paypal.verify-account-login.xyz",
  "domain": "verify-account-login.xyz",
  "findings": [
    {"points": 15, "message": "No HTTPS, so data sent to this site is not encrypted."},
    {"points": 20, "message": "The .xyz ending is often abused."},
    {"points": 20, "message": "Has an unusually long chain of subdomains."},
    {"points": 15, "message": "Domain contains several hyphens."},
    {"points": 40, "message": "Mentions 'paypal' but is not on its official domain."},
    {"points": 10, "message": "Pressure or sign-in words: login."}
  ],
  "score": 100,
  "verdict": "High risk",
  "level": "high"
}
```

**Errors**

```json
{ "error": "Send JSON like {\"url\": \"example.com\"}." }   // HTTP 400
{ "error": "That address is malformed. Check it and try again." }   // HTTP 400
```

**Example**

```bash
curl -s -X POST http://127.0.0.1:5000/api/scan \
  -H 'Content-Type: application/json' \
  -d '{"url":"http://paypal.verify-account-login.xyz"}' | jq
```

### Other routes

| Method | Path | Description |
|---|---|---|
| `GET` | `/` | Scanner page |
| `POST` | `/` | Submit scan (`url` form field, optional `live`) |
| `GET` | `/history` | Dashboard |
| `POST` | `/history` | Clear all history (CSRF) |
| `POST` | `/history/delete/<id>` | Delete one row (CSRF) |
| `GET` | `/export.csv` | Download full history as CSV |

---

## 🌐 Live checks

When **Live DNS & TLS checks** is enabled (or `live=true` in a scan), the scanner runs three checks **only on the first 3 URLs** of a message:

1. **DNS** — `socket.getaddrinfo(host, 443)`. Reports the resolved IP.
   - If the name does not resolve → `"DNS: the name did not resolve (offline, removed or mistyped)."`
2. **TLS** — connects to the IP with `server_hostname=host` (SNI-correct).
   - Valid cert → reports issuer organization
   - Invalid/mismatched cert → **+35 points**
3. **RDAP** — `https://rdap.org/domain/<registrable-domain>`
   - Reports domain age in days
   - Age < 90 days → **+30 points**

**SSRF guard:** before any socket is opened, every resolved IP is checked with `ipaddress.ip_address(ip).is_global`. If **any** IP is private, loopback, link-local, or multicast, live checks are skipped and a fact is recorded:

> "Points to a private or local network, so live checks were skipped."

---

## 🔒 Security model

| Concern | Mitigation |
|---|---|
| SSRF | `is_global` check on every resolved IP before any socket |
| Data exfiltration via history | Query strings and fragments stripped before `INSERT` |
| CSRF | Session-bound token on `/history` POST and `/history/delete/<id>` |
| Clickjacking | `X-Frame-Options: DENY` + CSP `frame-ancestors 'none'` |
| XSS | Jinja autoescape + strict CSP (no `unsafe-inline` scripts) |
| MIME sniffing | `X-Content-Type-Options: nosniff` |
| Session hijacking | `SESSION_COOKIE_HTTPONLY`, `SameSite=Lax`, optional `Secure` |
| Request flooding | `MAX_CONTENT_LENGTH = 16 KB`, URL ≤ 2048 chars, scan text ≤ 5000 chars |
| Oversized link lists | At most 10 URLs scanned per message (`skipped` count reported) |
| Slow RDAP | Per-call 4 s timeouts |

**What PhishGuard does NOT do:**

- It never requests the page body of a scanned URL
- It never follows redirects
- It never submits forms
- It never sends the scanned text to a third party (only the registrable domain goes to `rdap.org` during live checks)

---

## 🗂️ Project structure

```
phishguard/
├── app.py                  # Flask app: routes, DB, CSRF, security headers
├── detector.py             # Pure-function URL analysis (no network)
├── intel.py                # Optional live checks: DNS, TLS, RDAP (SSRF-guarded)
├── scanner.py              # Message-level extraction, cue scoring, aggregation
├── test_app.py             # Pytest suite
├── requirements.txt
├── .env.example
├── .gitignore
├── README.md
├── LICENSE
├── templates/
│   ├── base.html           # Layout, nav, theme bootstrap, JSON-LD
│   ├── index.html          # Scanner + anatomy panel + results
│   └── history.html        # Dashboard + per-row delete + theme toggle
└── static/
    ├── style.css           # Design tokens, dark + light themes, animations
    ├── effects.js          # Dial, tilt, reveal, theme, particles, delete anim
    └── favicon.svg
```

**Architecture in one line:** `app.py` → `scanner.scan()` → (`detector.analyze()` + optional `intel.live_checks()`), results persisted to SQLite and rendered by Jinja.

---

## ⚙️ Configuration

All configuration is via environment variables.

| Variable | Default | Purpose |
|---|---|---|
| `SECRET_KEY` | random per process | **Set in production** — session signing |
| `DATABASE` | `scans.db` | SQLite file path (use `/tmp/scans.db` on Vercel) |
| `COOKIE_SECURE` | `0` | Set to `1` behind HTTPS |
| `FLASK_DEBUG` | `0` | Set to `1` only for local dev |

Copy `.env.example` to `.env` and fill in `SECRET_KEY`:

```bash
python -c "import secrets; print(secrets.token_hex(32))"
```

---

## 🧪 Running the tests

```bash
pip install -r requirements.txt
pytest -q
```

The suite covers:

- Detector verdicts (low / high, homograph, official-domain spoofing)
- Page routes, CSRF enforcement, API 400s
- Per-row delete (missing CSRF → 400, valid → 302, unknown id → 404)
- Security headers

---

## ☁️ Deployment

### Render (recommended for SQLite persistence)

1. Push the repo to GitHub
2. Render → **New → Web Service** → connect the repo
3. **Build:** `pip install -r requirements.txt`
4. **Start:** `gunicorn app:app --bind 0.0.0.0:$PORT --workers 2 --timeout 30`
5. Env: `SECRET_KEY=<generated>`, `COOKIE_SECURE=1`
6. For persistent history, mount a disk at `/var/data` and set `DATABASE=/var/data/scans.db`

### Fly.io

Add `Dockerfile` + `fly.toml` (see the deployment notes in the project wiki) and mount a volume at `/data`.

### Vercel (⚠️ history will not persist)

Flask deploys to Vercel with zero config, but **Vercel has no persistent filesystem** — SQLite in `/tmp` is wiped on every cold start and redeployment.

If you deploy to Vercel:

1. Set `DATABASE=/tmp/scans.db` (the project root is read-only)
2. Set `SECRET_KEY` and `COOKIE_SECURE=1`
3. Accept that history, stats, and delete/clear features reset on cold starts

To keep the dashboard working on Vercel, swap SQLite for a hosted Postgres (Neon, Supabase) — the code already isolates all DB access in the `db()` context manager, so it is a localized change.

### Docker (anywhere)

```dockerfile
FROM python:3.12-slim
WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
RUN useradd -m app && chown -R app /app
USER app
ENV PORT=8000
EXPOSE 8000
CMD ["gunicorn", "app:app", "--bind", "0.0.0.0:8000", "--workers", "2"]
```

---

## 🗺️ Roadmap

- [ ] Optional Postgres backend for serverless deployments
- [ ] Bulk scan endpoint (`POST /api/scan/batch`)
- [ ] Allowlist / blocklist import (CSV)
- [ ] Score explanation export in CSV report
- [ ] i18n for messages (Hindi, Spanish)
- [ ] Optional community blocklist lookup (opt-in, with clear privacy note)

Have an idea? Open an issue — PRs welcome.

---

## 🤝 Contributing

1. Fork the repo
2. Create a branch: `git checkout -b feature/your-feature`
3. Run tests: `pytest -q`
4. Commit with a clear message
5. Open a PR

Please keep `detector.py` pure (no network) and add a test when you add a rule.

---

## 📄 License

[MIT](./LICENSE) © PhishGuard contributors

---

<div align="center">

**PhishGuard** — explainable phishing analysis, one point at a time.

If this project helped you, consider ⭐ starring the repo.

</div>
