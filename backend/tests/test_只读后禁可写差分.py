import json
import os
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

# 测试用独立库
os.environ["数据目录"] = str(Path(__file__).resolve().parent / "_testdata")

from app.main import app  # noqa: E402

夹具目录 = Path(__file__).resolve().parents[2] / "fixtures"


def 读夹具(名):
    return json.loads((夹具目录 / 名).read_text(encoding="utf-8"))


@pytest.fixture()
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("数据目录", str(tmp_path))
    from app import seed
    import app.db as dbmod

    dbmod.数据目录 = Path(tmp_path)
    dbmod.库路径 = Path(tmp_path) / "影卷.db"
    seed.初始化库()
    return TestClient(app)


def 活快照(client):
    rows = [r for r in client.get("/只读栏").json() if r["态"] == "活" and r["只读徽"] == "灭"]
    if rows:
        return rows[0]["快照号"]
    return client.post("/演示快照", json={"卷号": "卷甲"}).json()["快照号"]


def 层数(client, 快照号):
    return len([r for r in client.get("/cow层叠").json() if r["快照号"] == 快照号])


def test_未声明可写差分绿(client):
    快 = 活快照(client)
    前 = 层数(client, 快)
    r = client.post("/可写差分", json={"快照号": 快}).json()
    assert r["ok"] is True and r["层号"]
    assert 层数(client, 快) == 前 + 1
    层 = [x for x in client.get("/cow层叠").json() if x["层号"] == r["层号"]]
    assert "可写差分" in 层[0]["摘要"]


def test_只读后可写差分必须红(client):
    夹 = 读夹具("ro_pin_ban_diff.json")
    快 = 活快照(client)
    前 = 层数(client, 快)
    client.post("/声明只读", json={"快照号": 快})
    r = client.post("/可写差分", json={"快照号": 快}).json()
    assert r["ok"] is False
    assert r["错码"] == 夹["期望"]["错码"]
    assert r["只钉号"].startswith("只钉-")
    assert 层数(client, 快) == 前  # 层数不动


def test_抽钉后可写差分红错码只读钉空(client):
    夹 = 读夹具("ro_pin_epoch.json")
    快 = 活快照(client)
    client.post("/声明只读", json={"快照号": 快})
    client.post("/演示抽钉", json={"快照号": 快})
    r = client.post("/可写差分", json={"快照号": 快}).json()
    assert r["ok"] is False
    assert r["错码"] == 夹["期望"]["错码"]


def test_解钉清态后可写差分绿(client):
    快 = 活快照(client)
    client.post("/声明只读", json={"快照号": 快})
    解 = client.post("/解除只读", json={"快照号": 快}).json()
    assert 解["清证"] == 1 and 解["清态"] == 1
    r = client.post("/可写差分", json={"快照号": 快}).json()
    assert r["ok"] is True and r["层号"]
