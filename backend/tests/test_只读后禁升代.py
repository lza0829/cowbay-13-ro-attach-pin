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


def 栏行(client, 快照号):
    for r in client.get("/只读栏").json():
        if r["快照号"] == 快照号:
            return r
    return None


def assert_只读后禁升代(client, 快照号, 错码):
    r = client.post("/升层代", json={"快照号": 快照号}).json()
    assert r["ok"] is False
    assert r["错码"] == 错码
    return r


def test_声明成钉钉证齐徽亮(client):
    夹 = 读夹具("ro_pin_ok.json")
    快 = 活快照(client)
    r = client.post("/声明只读", json={"快照号": 快}).json()
    assert r["ok"] is True
    assert r["只钉号"].startswith(夹["钉前缀"])
    for 字段 in 夹["期望"]["钉证字段"]:
        assert r[字段], f"钉证缺字段 {字段}"
    行 = 栏行(client, 快)
    assert 行["只读徽"] == 夹["期望"]["只读徽"]
    assert 行["只钉号"] == r["只钉号"]  # 只钉号与快照号同屏
    卷 = [v for v in client.get("/卷册").json() if v["卷号"] == r["只读卷号"]]
    assert 卷 and 卷[0]["态"] == "只读" and 卷[0]["父快照"] == 快
    核 = client.get("/只读核证", params={"快照号": 快}).json()
    assert 核["快照号"] == 快 and 核["只钉号"] == r["只钉号"]
    assert 核["只读钉有无"] == "有"
    assert 核["升代结果"] == "拒:只读禁升"
    for 点 in 夹["期望"]["核对点"]:
        assert 点 in 核["核对点"], f"核证缺核对点 {点}"
    assert 核["核对点"]["卷册只读态"] == "只读"


def test_只读后禁升代(client):
    夹 = 读夹具("ro_pin_ban_epoch.json")
    快 = 活快照(client)
    代前 = 栏行(client, 快)["层代"]
    client.post("/声明只读", json={"快照号": 快})
    r = assert_只读后禁升代(client, 快, 夹["期望"]["错码"])
    assert r["只钉号"].startswith("只钉-")
    assert 栏行(client, 快)["层代"] == 代前  # 层代不动


def test_抽钉后再升代须红错码只读钉空(client):
    夹 = 读夹具("ro_pin_epoch.json")
    快 = 活快照(client)
    client.post("/声明只读", json={"快照号": 快})
    抽 = client.post("/演示抽钉", json={"快照号": 快}).json()
    assert 抽["抽去"] == 1 and 抽["余只读态"] == 夹["期望"]["余只读态"]
    assert_只读后禁升代(client, 快, 夹["期望"]["错码"])
    核 = client.get("/只读核证", params={"快照号": 快}).json()
    assert 核["只读钉有无"] == "无"
    assert 核["错码"] == 夹["期望"]["错码"]  # 错码与核证同屏
    assert 核["核对点"]["卷册只读态"] == "半桩"


def test_解钉清态清证后才许升代(client):
    快 = 活快照(client)
    client.post("/声明只读", json={"快照号": 快})
    解 = client.post("/解除只读", json={"快照号": 快}).json()
    assert 解["清证"] == 1 and 解["清态"] == 1  # 态与证同清，可点验
    行 = 栏行(client, 快)
    assert 行["只读徽"] == "灭" and 行["只钉号"] == ""
    assert not [v for v in client.get("/卷册").json() if v["态"] == "只读"]
    r = client.post("/升层代", json={"快照号": 快}).json()  # 揭钉再升代切开
    assert r["ok"] is True and r["层代"] == 行["层代"] + 1


def test_钉证半写拉起回未声明(client):
    夹 = 读夹具("ro_pin_half.json")
    快 = 活快照(client)
    client.post("/声明只读", json={"快照号": 快})
    # 注入半写钉：字段空，模拟半截落库
    from app.db import 连接
    from app.modules import 只读挂载钉

    c = 连接()
    c.execute(
        "UPDATE 只读钉证 SET 只钉号=?, 只读卷号='', 钉时='' WHERE 快照号=?",
        (夹["半钉"]["只钉号"], 快),
    )
    c.commit()
    c.close()
    c = 连接()
    只读挂载钉.拉起修齐(c)  # 拉起修齐
    c.close()
    行 = 栏行(client, 快)
    assert 行["只读徽"] == 夹["期望"]["拉起后只读徽"]  # 徽与升代按钮均回未声明态
    assert 行["只钉号"] == ""
    核 = client.get("/只读核证", params={"快照号": 快}).json()
    assert 核["核对点"]["卷册只读态"] == 夹["期望"]["卷册只读态"]
    assert 核["升代结果"] == 夹["期望"]["拉起后升代"]
    assert client.post("/升层代", json={"快照号": 快}).json()["ok"] is True


def test_邻快照钉证禁串(client):
    夹 = 读夹具("ro_pin_neighbor.json")
    甲 = 活快照(client)
    乙 = client.post("/演示快照", json={"卷号": "卷甲"}).json()["快照号"]
    钉甲 = client.post("/声明只读", json={"快照号": 甲}).json()
    # 邻快照乙无钉：升代放行，核证无钉
    assert client.post("/升层代", json={"快照号": 乙}).json()["ok"] is True
    核乙 = client.get("/只读核证", params={"快照号": 乙}).json()
    assert 核乙["只读钉有无"] == 夹["期望"]["邻钉有无"]
    # 把甲的钉证贴到乙名下：必须切开，升代失败闭
    from app.db import 连接

    c = 连接()
    c.execute(
        "INSERT INTO 只读钉证(只钉号,快照号,只读卷号,钉时) VALUES(?,?,?,?)",
        ("只钉-邻串000001", 乙, 钉甲["只读卷号"], 钉甲["钉时"]),
    )
    c.commit()
    c.close()
    r = client.post("/升层代", json={"快照号": 乙}).json()
    assert r["ok"] is False and r["错码"] == 夹["期望"]["贴串升代错码"]
    # 甲本钉不受影响
    assert 栏行(client, 甲)["只读徽"] == "亮"


def test_只钉号禁运营手填(client):
    快 = 活快照(client)
    r = client.post("/声明只读", json={"快照号": 快, "只钉号": "只钉-手填000001"})
    assert r.status_code == 422


def test_未声明升代绿(client):
    快 = 活快照(client)
    代前 = 栏行(client, 快)["层代"]
    r = client.post("/升层代", json={"快照号": 快}).json()
    assert r["ok"] is True and r["层代"] == 代前 + 1
