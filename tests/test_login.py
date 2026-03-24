"""Pure login heuristics (no Playwright browser)."""

from __future__ import annotations

from douyin_publisher.login import has_likely_douyin_auth_cookies


class FakeContext:
    def __init__(self, cookies: list[dict]) -> None:
        self._cookies = cookies

    def cookies(self) -> list[dict]:
        return list(self._cookies)


def test_auth_cookie_sessionid() -> None:
    ctx = FakeContext([{"domain": ".douyin.com", "name": "sessionid", "value": "abcd1234"}])
    assert has_likely_douyin_auth_cookies(ctx) is True


def test_auth_cookie_sid_tt() -> None:
    ctx = FakeContext([{"domain": "www.douyin.com", "name": "sid_tt", "value": "xyzxyz"}])
    assert has_likely_douyin_auth_cookies(ctx) is True


def test_auth_cookie_uid_and_guard() -> None:
    ctx = FakeContext(
        [
            {"domain": ".douyin.com", "name": "uid_tt", "value": "user1"},
            {"domain": ".douyin.com", "name": "sid_guard", "value": "guard9"},
        ],
    )
    assert has_likely_douyin_auth_cookies(ctx) is True


def test_no_douyin_cookies() -> None:
    ctx = FakeContext([{"domain": ".google.com", "name": "sessionid", "value": "x"}])
    assert has_likely_douyin_auth_cookies(ctx) is False


def test_empty_cookies() -> None:
    assert has_likely_douyin_auth_cookies(FakeContext([])) is False
