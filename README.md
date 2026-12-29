# PhishGuard
    python -m venv venv
    source venv/bin/activate      # Windows: venv\Scripts\activate
    pip install -r requirements.txt
    python app.py                 # open http://127.0.0.1:5000
    python -m pytest              # run tests

API: POST /api/scan with JSON {"url": "example.com"}

Limits: rule-based checks on the address only. A "Low risk" result does not prove a site is safe.
History is shared by all visitors, so run it locally or add user accounts before deploying.
