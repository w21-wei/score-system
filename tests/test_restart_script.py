# -*- coding: utf-8 -*-
"""重启脚本卫生回归（契约见 REQUIREMENTS.md《restart-server.ps1 一键重启脚本》）。
锁定三条红线：脚本存在且完整 / 绝不许无差别杀 python（会误杀测试进程，摔过两次）/
探活三连齐备（前端有响应 + 无凭据 401 + 大屏 200）。"""

from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def test_restart_script_exists_with_startup_and_healthcheck():
    script = ROOT / "restart-server.ps1"
    assert script.exists(), "一键重启脚本失踪了"
    content = script.read_text(encoding="utf-8-sig")   # 容忍 BOM（PowerShell 惯例）
    assert "server.py" in content                      # 有启动
    assert "bigscreen" in content                      # 探活含公开大屏
    assert "/api/students" in content                  # 探活含 API
    assert "401" in content                            # 探活断言门卫 401


def test_restart_script_never_kills_python_indiscriminately():
    """安全红线：脚本的可执行行里绝不允许出现无差别杀 python 的写法。
    全量测试跑的时候 Stop-Process python* 会误杀 pytest 进程（摔过两次）。
    注释行（# 开头）可以提及红线本身——扫非注释行才算数。"""
    import re

    content = (ROOT / "restart-server.ps1").read_text(encoding="utf-8-sig")
    code_lines = [ln for ln in content.splitlines() if not ln.strip().startswith("#")]
    assert not any(re.search(r"Stop-Process.*python", ln) for ln in code_lines)
    # 精确匹配必须以命令行为依据（只杀 server.py 的 python）
    assert "server.py*" in content
