"""humanize 模块（关闭模式下行为可预期）。"""

from __future__ import annotations

import os
from unittest.mock import MagicMock

import pytest

from douyin_publisher import humanize


@pytest.fixture
def human_off(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("DOUYIN_PY_HUMAN_MODE", "off")


def test_human_wait_fixed_when_off(human_off: None) -> None:
    page = MagicMock()
    humanize.human_wait(page, 500, spread=0.5)
    page.wait_for_timeout.assert_called_once_with(500)


def test_typing_delays_deterministic_when_off(human_off: None) -> None:
    assert humanize.typing_char_delay_ms() == 18
    assert humanize.typing_title_char_delay_ms() == 14
    assert humanize.typing_chunk_chars() == 72
    assert humanize.typing_between_chunk_ms() == 120
