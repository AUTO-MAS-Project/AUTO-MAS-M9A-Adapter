#   AUTO-MAS: A Multi-Script, Multi-Config Management and Automation Software
#   Copyright © 2025-2026 AUTO-MAS Team
#   SPDX-License-Identifier: AGPL-3.0-or-later

"""从 M9A 的控制器和运行配置计算游戏类型与桌面分身能力。"""

from __future__ import annotations

from typing import Any


def game_kind(script: Any, patch: dict[str, Any]) -> str | None:
    """托管显式选的公开 controller 决定目标类别；没选、项目没导入、读不出时返回 ``None``。"""

    from maafw_interface.interface.loader import load_interface_model_cached

    from m9a_adapter import config_view

    info = patch.get("Info") if isinstance(patch, dict) else None
    controller = (
        info.get("Controller", config_view.controller_name(script))
        if isinstance(info, dict)
        else config_view.controller_name(script)
    )
    if not controller:
        return None
    root = config_view.project_root(str(config_view.script_uid(script)), script)
    if not root.is_dir():
        return None
    interface = load_interface_model_cached(root)
    selected = next(
        (item for item in interface.controller if item.name == controller), None
    )
    if selected is None:
        return None
    return "emulator" if selected.type == "Adb" else "client"


def desktop_session(script: Any) -> bool:
    """实际生效的 controller 是 Win32 时才能在桌面分身里跑；项目没导入、读不出时不支持。"""

    from maafw_interface.interface.service import MaaFWInterfaceService
    from maafw_interface.runner.run_plan import _select_controller

    from m9a_adapter import config_view

    try:
        interface = MaaFWInterfaceService().load(
            config_view.project_root(str(config_view.script_uid(script)), script)
        )
        name, _ = config_view.run_selection(script, interface)
        return _select_controller(interface, name).type == "Win32"
    except (OSError, ValueError):
        return False


__all__ = [
    "desktop_session",
    "game_kind",
]
