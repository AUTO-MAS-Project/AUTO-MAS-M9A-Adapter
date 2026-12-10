#   AUTO-MAS: A Multi-Script, Multi-Config Management and Automation Software
#   Copyright © 2025-2026 AUTO-MAS Team
#   SPDX-License-Identifier: AGPL-3.0-or-later

"""从 M9A 的控制器和运行配置计算游戏类型与桌面分身能力。"""

from __future__ import annotations

from typing import Any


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
]
