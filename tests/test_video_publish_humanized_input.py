"""拟人化标题/简介输入的最小回归测试。"""

from __future__ import annotations

from unittest.mock import MagicMock

from douyin_publisher import video_publish


def test_human_type_into_field_title_uses_select_all_and_title_delay(
    monkeypatch,
) -> None:
    page = MagicMock()
    loc = MagicMock()

    monkeypatch.setattr(video_publish, "before_click_pause", lambda _page: None)
    monkeypatch.setattr(video_publish, "human_wait", lambda _page, *_a, **_k: None)
    monkeypatch.setattr(video_publish, "typing_title_char_delay_ms", lambda: 17)
    monkeypatch.setattr(video_publish.random, "randint", lambda a, b: a)
    monkeypatch.setattr(video_publish.sys, "platform", "darwin")

    assert video_publish._human_type_into_field(
        page,
        loc,
        "标题123",
        title_like=True,
    )

    loc.scroll_into_view_if_needed.assert_called_once_with(timeout=3000)
    loc.click.assert_called_once_with(force=True, timeout=5000)
    assert page.keyboard.press.call_args_list[0].args == ("Meta+A",)
    assert page.keyboard.press.call_args_list[1].args == ("Backspace",)
    assert loc.press_sequentially.call_count >= 2
    for call in loc.press_sequentially.call_args_list:
        assert call.kwargs["delay"] == 17


def test_human_type_into_field_dismisses_hashtag_popover(monkeypatch) -> None:
    page = MagicMock()
    loc = MagicMock()

    monkeypatch.setattr(video_publish, "before_click_pause", lambda _page: None)
    monkeypatch.setattr(video_publish, "human_wait", lambda _page, *_a, **_k: None)
    monkeypatch.setattr(video_publish, "typing_char_delay_ms", lambda: 20)
    monkeypatch.setattr(video_publish, "typing_chunk_chars", lambda: 99)
    monkeypatch.setattr(video_publish.sys, "platform", "darwin")

    assert video_publish._human_type_into_field(
        page,
        loc,
        "#标签正文",
        title_like=False,
    )

    assert [call.args[0] for call in page.keyboard.press.call_args_list] == [
        "Meta+A",
        "Backspace",
        "Escape",
        "Escape",
        "Escape",
    ]


def test_fill_description_uses_human_typing_for_textarea(monkeypatch) -> None:
    page = MagicMock()
    root = MagicMock()
    loc = MagicMock()
    root.count.return_value = 1
    root.first = loc
    page.locator.return_value = root
    loc.evaluate.side_effect = ["textarea", False]

    calls: list[tuple[object, object, str, bool]] = []

    def fake_human_type(page_arg, loc_arg, value: str, *, title_like: bool) -> bool:
        calls.append((page_arg, loc_arg, value, title_like))
        return True

    monkeypatch.setattr(video_publish, "DESCRIPTION_SELECTORS", ["textarea"])
    monkeypatch.setattr(video_publish, "human_mode_on", lambda: True)
    monkeypatch.setattr(video_publish, "_human_type_into_field", fake_human_type)
    monkeypatch.setattr(video_publish, "human_wait", lambda _page, *_a, **_k: None)

    assert video_publish._fill_description(page, "简介正文")
    assert calls == [(page, loc, "简介正文", False)]
    loc.wait_for.assert_called_once_with(state="visible", timeout=5000)
    loc.scroll_into_view_if_needed.assert_called_once_with(timeout=3000)
