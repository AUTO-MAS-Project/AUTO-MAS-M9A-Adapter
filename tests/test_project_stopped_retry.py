"""回归测试：M9A 被项目 StopTask 拦停的任务不记为已完成，重试照常补跑（#2564）。"""

from __future__ import annotations

from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from maafw_interface.runner.models import (
    MaaFWRunPlan,
    MaaFWRunResult,
    MaaFWTaskRunPlan,
)
from maafw_interface.runner.plan_transforms import MaaFWPeriodLimits

from m9a_adapter import account_run as account_run_mod
from m9a_adapter.account_run import M9AAccountRun, _confirmed_completed_tasks


def _task(name: str, entry: str) -> MaaFWTaskRunPlan:
    return MaaFWTaskRunPlan(name=name, label=name, entry=entry)


def _plan(*tasks: MaaFWTaskRunPlan) -> MaaFWRunPlan:
    return MaaFWRunPlan(
        path="M9A",
        projectName="M9A",
        controllerName="ADB",
        controllerType="Adb",
        resourceName="官服",
        resource={"name": "官服", "paths": []},
        tasks=list(tasks),
    )


def _result(
    *,
    success: bool = False,
    completed: list[str] | None = None,
    project_stopped: list[str] | None = None,
    project_stop_nodes: dict[int, str] | None = None,
    failed_task: str | None = None,
) -> MaaFWRunResult:
    return MaaFWRunResult(
        success=success,
        projectName="M9A",
        controllerName="ADB",
        resourceName="官服",
        completedTasks=list(completed or []),
        projectStoppedTasks=list(project_stopped or []),
        projectStopNodes=dict(project_stop_nodes or {}),
        failedTask=failed_task,
    )


def test_confirmed_completed_tasks_excludes_project_stopped_by_count():
    result = _result(
        completed=["每日心相", "常规作战", "领取奖励", "关闭游戏"],
        project_stopped=["每日心相", "常规作战", "领取奖励"],
        failed_task="启动游戏",
    )
    assert _confirmed_completed_tasks(result) == ["关闭游戏"]


def test_confirmed_completed_tasks_preserves_duplicate_when_only_one_stopped():
    result = _result(
        completed=["收取荒原", "常规作战", "常规作战", "关闭游戏"],
        project_stopped=["常规作战"],
    )
    assert _confirmed_completed_tasks(result) == ["收取荒原", "常规作战", "关闭游戏"]


def test_confirmed_completed_tasks_compatible_with_legacy_result_without_field():
    legacy = SimpleNamespace(completedTasks=["收取荒原", "关闭游戏"])
    assert _confirmed_completed_tasks(legacy) == ["收取荒原", "关闭游戏"]


@pytest.mark.asyncio
async def test_project_stopped_tasks_stay_in_retry_plan_and_skip_period_records(
    monkeypatch,
):
    """对应 #2564：同轮混合「按设计正常结束（ODR_CombatUnsupported）」与「保护性拦停」：
    - 保护性拦停的任务留在下一轮重试计划且不写周期完成；
    - 按设计正常结束的「黄昏的音序」与真正完成的「收取荒原」照旧写入周期完成并在重试中跳过。"""

    import json

    base_plan = _plan(
        _task("启动游戏", "StartUp"),
        _task("收取荒原", "Wilderness"),
        _task("黄昏的音序", "SeriesOfDusks"),
        _task("每日心相", "Psychube"),
        _task("常规作战", "Combat"),
        _task("领取奖励", "Awards"),
        _task("关闭游戏", "Close1999"),
    )

    run = object.__new__(M9AAccountRun)
    run.base_run_plan = base_plan
    run.run_plan = base_plan
    run.script_config = object()
    run.cur_user_config = object()
    run.cur_user_log = None
    run._completed_this_run = []
    run._retry_rerun_duplicates = []

    saved_records: list[str] = []
    monkeypatch.setattr(
        account_run_mod.config_view,
        "period_limits",
        lambda _cfg: MaaFWPeriodLimits(
            daily=frozenset(
                {"收取荒原", "黄昏的音序", "每日心相", "常规作战", "领取奖励"}
            )
        ),
    )
    monkeypatch.setattr(
        account_run_mod.config_view,
        "period_records_raw",
        lambda _cfg: saved_records[-1] if saved_records else "",
    )

    async def fake_set_period_records(_cfg, value: str) -> None:
        saved_records.append(value)

    monkeypatch.setattr(
        account_run_mod.config_view, "set_period_records", fake_set_period_records
    )

    # 第一轮：启动游戏失败，收取荒原真完成，黄昏的音序经 ODR_CombatUnsupported 按设计正常结束，
    # 每日心相/常规作战/领取奖励被 ReturnMainGuard 保护性拦停，关闭游戏真完成
    first_result = _result(
        success=False,
        completed=[
            "收取荒原",
            "黄昏的音序",
            "每日心相",
            "常规作战",
            "领取奖励",
            "关闭游戏",
        ],
        project_stopped=["黄昏的音序", "每日心相", "常规作战", "领取奖励"],
        project_stop_nodes={1: "ODR_CombatUnsupported", 2: "", 3: "", 4: ""},
        failed_task="启动游戏",
    )

    confirmed = _confirmed_completed_tasks(first_result)
    await run._mark_period_tasks_completed(confirmed)
    await run._refresh_plan(confirmed)

    # 周期完成记录：真完成的「收取荒原」与按设计收尾的「黄昏的音序」保留，保护性拦停三项未写入
    assert saved_records
    daily_records = json.loads(saved_records[-1]).get("daily", {})
    assert "收取荒原" in daily_records
    assert "黄昏的音序" in daily_records
    assert "每日心相" not in daily_records
    assert "常规作战" not in daily_records
    assert "领取奖励" not in daily_records

    # 下一轮重试计划中：「收取荒原」与「黄昏的音序」照旧跳过，保护性拦停的三项仍留在计划里
    next_task_names = [t.name for t in run.run_plan.tasks]
    assert "收取荒原" not in next_task_names
    assert "黄昏的音序" not in next_task_names
    assert "每日心相" in next_task_names
    assert "常规作战" in next_task_names
    assert "领取奖励" in next_task_names
    skipped_names = [t.name for t in run.run_plan.skippedTasks]
    assert skipped_names == ["收取荒原", "黄昏的音序"]


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("project_stopped", "expected_logged_in"),
    [
        (["启动游戏"], False),
        ([], True),
    ],
)
async def test_startup_task_project_stopped_controls_login_checked(
    monkeypatch, project_stopped: list[str], expected_logged_in: bool
):
    """首任务（登录）被项目 StopTask 拦停时不得误判为已登录；真正完成时照常记已登录。"""

    plan = _plan(_task("启动游戏", "StartUp"), _task("关闭游戏", "Close1999"))
    reply_result = _result(
        success=False,
        completed=["启动游戏"],
        project_stopped=project_stopped,
        failed_task="关闭游戏",
    )

    class _Reply(dict):
        failed = False

    fake_reply = _Reply(result=reply_result.model_dump())
    fake_op = SimpleNamespace(run=AsyncMock(return_value=fake_reply))
    fake_client = SimpleNamespace(operation=lambda *_a, **_kw: fake_op)
    monkeypatch.setattr(account_run_mod, "service_client", lambda _name: fake_client)
    monkeypatch.setattr(
        account_run_mod, "plan_request", lambda *_a, **_kw: {"mock": True}
    )
    monkeypatch.setattr(
        account_run_mod, "project_log_secret_variants", lambda *_a, **_kw: []
    )
    monkeypatch.setattr(
        account_run_mod.config_view, "task_time_limit_raw", lambda _cfg: (None, None)
    )
    monkeypatch.setattr(
        account_run_mod.config_view, "all_task_snapshots", lambda _cfg: []
    )
    monkeypatch.setattr(account_run_mod.config_view, "run_time_limit", lambda _cfg: 0)
    monkeypatch.setattr(
        account_run_mod.config_view, "loop_guard_raw", lambda _cfg: None
    )
    monkeypatch.setattr(account_run_mod.config_view, "game_wait_time", lambda _cfg: 0)

    run = object.__new__(M9AAccountRun)
    run.run_plan = plan
    run._startup = SimpleNamespace(entry="StartUp", deadline=9999999999.0)
    run._login_checked = False
    run._plan_op = None
    run._attempt_native_errors = []
    run._worker_agent_plans = []
    run._adb_state = SimpleNamespace(profile=None)
    run._history_temp = SimpleNamespace(name=".")
    run._emulator_started_at = None
    run._disk_quiet = False
    run.device = None
    run.project_path = account_run_mod.Path(".")
    run.maafw_runtime_pool_root = account_run_mod.Path(".")
    run.maafw_runtime_pool_id = "pool"
    run.interface_model = None
    run.script_info = SimpleNamespace(script_id="m9a-test")
    run.script_config = object()
    run.cur_user_config = object()
    run.cur_user_log = None
    run._require_account = lambda: "acc"
    run._project_context = AsyncMock(return_value={})
    run._secret_log_variants = lambda: []
    run._log_redaction_notice = lambda: None
    run._on_service_event = lambda *_a, **_kw: None
    run._script_adb_env = AsyncMock(return_value={})

    result = await run._run_maafw(SimpleNamespace())

    assert result.projectStoppedTasks == project_stopped
    assert run._login_checked is expected_logged_in
    assert (run._startup is None) is expected_logged_in
