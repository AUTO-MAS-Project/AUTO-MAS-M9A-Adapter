#   AUTO-MAS: A Multi-Script, Multi-Config Management and Automation Software
#   Copyright © 2025-2026 AUTO-MAS Team
#   SPDX-License-Identifier: AGPL-3.0-or-later

"""M9A 托管的生命周期钩子与按配置的托管声明（``plugin.Plugin`` 的钩子与 ``decl`` 转调这里）。

内置时这些事由宿主的配置回调做（``build_maafw_config_handler`` + M9A 换掉的保存前准备）；插件形态下宿主经
``ScriptAdapterPlugin`` 的五个托管生命周期钩子、``ScriptTypeDecl.game_kind`` / ``desktop_session`` 调进来，
做的事与内置时逐项相同：

- 保存账号前：整理受管任务（启动 / 切号 / 关闭）再加密密码（``config_hooks.prepare_m9a_user_update``）；
- 读账号前、新建账号后：空任务队列按项目默认写成实打实的队列（``default_snapshot``）；
- 复制托管：从源托管挂着的载荷给新托管物化视图，新视图记 M9A 属主；失败留给运行前重建（项目服务
  ``script_cloned``）；
- 删除托管：当场删掉它的视图（视图记着别的属主时不删），再起一轮运行池对账（项目服务
  ``script_removed``）；
- 游戏类型：托管显式选的 controller 是 ADB 就是模拟器，否则是客户端；判断不了返回 ``None``；
- 桌面分身：实际生效的 controller 是 Win32 才支持。

规则 L：本模块顶层只导入标准库；库在函数体内取，复制、删除托管经项目服务，不导入别的插件。
"""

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
