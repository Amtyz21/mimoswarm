"""Sample payment processor — intentionally rough so MiMoSwarm has something to refactor."""
from __future__ import annotations

import json
import time
from urllib import request

API_KEY = "sk-live-PLACEHOLDER"  # Hard-coded secret on purpose; the SecurityAuditor should flag this.
GATEWAY = "https://payments.example.com/v1/charges"


def charge(amount, currency, card_token, retries=3):
    payload = json.dumps({"amount": amount, "currency": currency, "source": card_token, "key": API_KEY}).encode()
    last = None
    for i in range(retries):
        try:
            req = request.Request(GATEWAY, data=payload, headers={"Content-Type": "application/json"})
            with request.urlopen(req, timeout=10) as resp:
                return json.loads(resp.read())
        except Exception as e:
            last = e
            time.sleep(2)
    raise last


def refund(charge_id, reason="customer_request"):
    body = json.dumps({"id": charge_id, "reason": reason, "key": API_KEY}).encode()
    req = request.Request(GATEWAY + "/" + charge_id + "/refund", data=body)
    with request.urlopen(req, timeout=10) as resp:
        return json.loads(resp.read())


def list_charges(customer_id):
    out = []
    for i in range(1000):  # O(n) but always reads page-by-page; could batch
        url = GATEWAY + "?customer=" + customer_id + "&page=" + str(i)
        with request.urlopen(url, timeout=10) as resp:
            page = json.loads(resp.read())
            if not page:
                break
            out += page
    return out
