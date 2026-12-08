#   AUTO-MAS: A Multi-Script, Multi-Config Management and Automation Software
#   Copyright © 2025-2026 AUTO-MAS Team
#   SPDX-License-Identifier: AGPL-3.0-or-later

"""B 服登录「正常进入」进入提示分支：隐私开关门禁、唯一按钮点击、不误认标题页 START。

沿用原有登出→选号→登录→StartUp 路线，「正常进入」点完交回主循环，不直接进游戏。
"""

import asyncio

import numpy as np
import pytest

from m9a_adapter import login
from m9a_adapter.startup import M9ALoginRequired


def _frame() -> np.ndarray:
    return np.zeros((100, 100, 3), dtype=np.uint8)


class _Device:
    def __init__(self) -> None:
        self.taps: list = []

    async def tap(self, box) -> None:
        self.taps.append(box)


@pytest.fixture(autouse=True)
def _no_sleep(monkeypatch):
    async def sleep(_seconds):
        pass

    monkeypatch.setattr(login.asyncio, "sleep", sleep)


def test_normal_entry_helper_matches_only_exact_text_in_roi():
    frame = _frame()
    inside = (45, 60, 10, 4)  # 中心 (50,62) → rel(0.50,0.62)，落在中部 ROI
    # 标题页的 START 不是「正常进入」，不得命中
    assert login._normal_entry_buttons([("START", (45, 70, 10, 4))], frame) == []
    # 文字完整匹配，近似词不得命中
    assert login._normal_entry_buttons([("正常进入游戏", inside)], frame) == []
    # ROI 之外的「正常进入」不得命中（中心 x≈0.95 超出右界）
    assert login._normal_entry_buttons([("正常进入", (90, 60, 8, 4))], frame) == []
    # 唯一命中
    assert login._normal_entry_buttons([("正常进入", inside)], frame) == [inside]


def test_normal_entry_gate_off_stops_without_tap(monkeypatch):
    monkeypatch.setattr(login, "_if_agree_bilibili", lambda: False)
    device = _Device()
    button = (45, 60, 10, 4)
    with pytest.raises(M9ALoginRequired, match="正常进入"):
        asyncio.run(
            login._click_normal_entry(
                device, _frame(), [("正常进入", button)], progress=None
            )
        )
    assert device.taps == []


def test_normal_entry_gate_on_clicks_unique_button(monkeypatch):
    monkeypatch.setattr(login, "_if_agree_bilibili", lambda: True)
    device = _Device()
    button = (45, 60, 10, 4)
    asyncio.run(
        login._click_normal_entry(
            device, _frame(), [("正常进入", button)], progress=None
        )
    )
    assert device.taps == [button]


def test_normal_entry_multiple_buttons_stops(monkeypatch):
    monkeypatch.setattr(login, "_if_agree_bilibili", lambda: True)
    device = _Device()
    items = [("正常进入", (40, 60, 8, 4)), ("正常进入", (55, 60, 8, 4))]
    with pytest.raises(M9ALoginRequired, match="唯一"):
        asyncio.run(login._click_normal_entry(device, _frame(), items, progress=None))
    assert device.taps == []


def test_main_loop_clicks_normal_entry_then_continues(monkeypatch):
    """主循环认出「正常进入」→点它→下一帧回标题页，沿用原有路线（不直接进游戏）。"""
    monkeypatch.setattr(login, "_if_agree_bilibili", lambda: True)
    frame = _frame()
    button = (45, 60, 10, 4)
    device = _Device()
    frames = iter(
        [
            [("正常进入", button)],  # 第一帧：进入提示
            [("START", (45, 70, 10, 4))],  # 点完后回到标题页
        ]
    )
    ocr_calls = []

    async def ocr(_device):
        items = next(frames)
        ocr_calls.append(items)
        return frame.copy(), items

    monkeypatch.setattr(login, "_ocr", ocr)
    # ensure_logged_in 内部自建 _Device，替换成记录点击的 mock
    monkeypatch.setattr(login, "_Device", lambda *a, **k: device)
    # 标题页登出路径打桩：确认走到原有路线（登出），而不是直接进游戏
    logged_out = []

    async def logout(_device, _frame, *, progress):
        logged_out.append(True)
        raise M9ALoginRequired("stop-after-logout")

    monkeypatch.setattr(login, "_logout_to_login_panel", logout)
    monkeypatch.setattr(login, "_TITLE_SETTLE_POLLS", 1)
    monkeypatch.setattr(login, "_wait_foreground", _noop_foreground)
    monkeypatch.setattr(login, "_homepage_visible", lambda _f: False)

    script = _script_config()
    user = _user_config()
    with pytest.raises(M9ALoginRequired, match="stop-after-logout"):
        asyncio.run(
            login.ensure_logged_in(
                script_config=script,
                user_config=user,
                resource_name="B 服",
                package_name=login.BILIBILI_PACKAGE,
                adb_path="adb",
                adb_address="127.0.0.1:5555",
                progress=None,
            )
        )
    assert device.taps == [button]  # 点了「正常进入」
    assert logged_out == [True]  # 随后走原有登出路线，而非直接进游戏


async def _noop_foreground(_device, _package, *, progress):
    return None


def _script_config():
    from types import SimpleNamespace

    return SimpleNamespace(
        Run=SimpleNamespace(LoginMode="Mas"),
        Game=SimpleNamespace(WaitTime=60),
    )


def _user_config():
    from types import SimpleNamespace

    return SimpleNamespace(Info=SimpleNamespace(Id="豆芽01"))
