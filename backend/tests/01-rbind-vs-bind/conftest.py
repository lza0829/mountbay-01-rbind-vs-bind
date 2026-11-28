# -*- coding: utf-8 -*-
"""01-rbind-vs-bind 压测公共底座：进程内真起 uvicorn，httpx 并发打。"""
from __future__ import annotations

import json
import os
import shutil
import socket
import sys
import tempfile
import threading
import time
from pathlib import Path

import pytest

后端根 = Path(__file__).resolve().parents[2]
仓库根 = 后端根.parent
数据目录 = Path(tempfile.mkdtemp(prefix="载界测-"))
os.environ["数据目录"] = str(数据目录)
os.environ["预置目录"] = str(仓库根 / "fixtures")
sys.path.insert(0, str(后端根))

import httpx  # noqa: E402
import uvicorn  # noqa: E402

from app import seed  # noqa: E402
from app.db import 库路径, 连接  # noqa: E402
from app.main import app  # noqa: E402
from app.modules import tip_01_rbind_vs_bind as 绑定递归  # noqa: E402

夹具根 = 仓库根 / "fixtures" / "01-rbind-vs-bind"


def 读夹具(名: str) -> dict:
    return json.loads((夹具根 / 名).read_text(encoding="utf-8"))


def 空闲端口() -> int:
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    p = s.getsockname()[1]
    s.close()
    return p


@pytest.fixture()
def 服务():
    """每个用例全新库 + 独立端口真服务；钩子用后必复位。"""
    if 库路径.exists():
        库路径.unlink()
    seed.初始化库()
    绑定递归.演练故障钩子 = None
    cfg = uvicorn.Config(app, host="127.0.0.1", port=空闲端口(), log_level="error")
    srv = uvicorn.Server(cfg)
    t = threading.Thread(target=srv.run, daemon=True)
    t.start()
    for _ in range(200):
        if srv.started:
            break
        time.sleep(0.05)
    else:
        raise RuntimeError("服务未起")
    with httpx.Client(base_url=f"http://127.0.0.1:{cfg.port}", timeout=10) as cli:
        yield cli
    srv.should_exit = True
    t.join(timeout=10)
    绑定递归.演练故障钩子 = None


@pytest.fixture()
def 名空间键(服务):
    return 服务.post("/演示/入册", json={"别名": "夹具名空间"}).json()["名空间键"]


@pytest.fixture()
def 直查():
    """绕过接口直查库，用于幽灵投影/半截账等底层断言。"""
    def _查(sql, args=()):
        with 连接() as c:
            return [dict(r) for r in c.execute(sql, args).fetchall()]

    return _查


def pytest_sessionfinish(session, exitstatus):
    shutil.rmtree(数据目录, ignore_errors=True)
