"""Target 5 helpers for anything that behaves like requests.Session.

One test, two measurements (see the outline):
  cookies   log in once, then every minute load a quotes page: still "Logout"?
  sticky IP every minute hit httpbin.org/ip in the same session: same exit IP?
"""
from __future__ import annotations

import requests
from bs4 import BeautifulSoup

from .recorder import Recorder
from .runner import parse_ip, run_session_ticks
from .targets import SESSION_PASSWORD, SESSION_USERNAME, session_urls


def is_logged_in(html: str | None) -> bool:
    if not html:
        return False
    return 'href="/logout"' in html or ">Logout<" in html


def login_requests(sess: requests.Session, timeout: float, verify: bool = True) -> tuple[bool, str]:
    urls = session_urls()
    r = sess.get(urls["login"], timeout=timeout, verify=verify)
    token_el = BeautifulSoup(r.text, "html.parser").select_one('input[name="csrf_token"]')
    if not token_el:
        return False, f"no csrf_token on login page (HTTP {r.status_code})"
    r2 = sess.post(urls["login"], timeout=timeout, verify=verify, allow_redirects=True,
                   data={"csrf_token": token_el.get("value", ""),
                         "username": SESSION_USERNAME, "password": SESSION_PASSWORD})
    ok = is_logged_in(r2.text)
    return ok, f"login POST HTTP {r2.status_code}"


def requests_session_test(rec: Recorder, sess: requests.Session, minutes: int, interval: int,
                          timeout: float, verify: bool = True, note: str = "") -> dict:
    urls = session_urls()
    try:
        ok, msg = login_requests(sess, timeout, verify)
    except Exception as exc:  # one retry after a DNS failure on the tester's own connection
        from .runner import LOCAL_DNS_ERRORS
        if not any(m in str(exc) for m in LOCAL_DNS_ERRORS):
            raise
        import time
        time.sleep(5)
        ok, msg = login_requests(sess, timeout, verify)
        msg += " (retried once after a local DNS error)"
    rec.log(f"T5 login: {'OK' if ok else 'FAILED'} ({msg})")

    def tick(i: int) -> dict:
        page = (i % 10) + 1
        r = sess.get(urls["page_tmpl"].format(n=page), timeout=timeout, verify=verify)
        logged = is_logged_in(r.text)
        ip = None
        try:
            ip = parse_ip(sess.get(urls["ip"], timeout=timeout, verify=verify).text)
        except Exception as exc:
            return {"logged_in": logged, "ip": None, "status": r.status_code,
                    "note": f"ip check failed: {exc}"}
        return {"logged_in": logged, "ip": ip, "status": r.status_code, "note": f"page {page}"}

    return run_session_ticks(rec, tick, minutes, interval,
                             {"login_ok": ok, "cookie_handling": "client-side cookie jar", "note": note})


def ip_only_session_test(rec: Recorder, fetch_ip, minutes: int, interval: int, note: str) -> dict:
    """For stateless APIs: no login possible, only the sticky-IP half of the test."""
    def tick(i: int) -> dict:
        status, text = fetch_ip()
        return {"logged_in": None, "ip": parse_ip(text), "status": status, "note": note}

    return run_session_ticks(rec, tick, minutes, interval,
                             {"login_ok": None, "cookie_handling": "not supported (stateless API)",
                              "note": note}, stateless=True)
