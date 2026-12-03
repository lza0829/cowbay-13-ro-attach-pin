import React, { useEffect, useState } from "react";
import { get, post } from "../api.js";

export default function 只读钉() {
  const [rows, setRows] = useState([]);
  const [核, set核] = useState(null);
  const [回包, set回包] = useState(null);
  const [错, set错] = useState("");
  const 刷 = async () => {
    set错("");
    setRows(await get("/只读栏"));
  };
  useEffect(() => {
    刷().catch((e) => set错(String(e)));
  }, []);
  const 跑 = async (fn) => {
    try {
      set错("");
      const r = await fn();
      set回包(r);
      await 刷();
    } catch (e) {
      set错(String(e));
    }
  };
  const 核证 = async (快照号) => {
    try {
      set错("");
      set核(await get(`/只读核证?快照号=${encodeURIComponent(快照号)}`));
    } catch (e) {
      set错(String(e));
    }
  };
  return (
    <div className="卡">
      <h2>只读挂载钉</h2>
      <p>
        声明只读后落只读钉证（只钉- 前缀，系统生成），只读徽亮；升层代与可写差分闸钉，
        缺钉失败闭（错码 只读钉空）。解除声明同时清只读态与钉证后才许升代。
      </p>
      {错 && <p className="错">{错}</p>}
      <div className="钮行">
        <button onClick={() => 刷().catch((e) => set错(String(e)))}>刷新</button>
        <button onClick={() => 跑(() => post("/演示快照", { 卷号: "卷甲" }))}>备活快照</button>
      </div>
      {回包 && (
        <p className={回包.ok === false ? "错" : ""}>回包：{JSON.stringify(回包)}</p>
      )}
      <div className="表壳">
        <table>
          <thead>
            <tr>
              <th>快照号</th>
              <th>源卷</th>
              <th>层代</th>
              <th>态</th>
              <th>只读徽</th>
              <th>只钉号</th>
              <th>只读卷号</th>
              <th>钉时</th>
              <th>升代</th>
              <th>可写差分</th>
              <th>声明</th>
              <th>核证</th>
            </tr>
          </thead>
          <tbody>
            {rows.map((r) => (
              <tr key={r.快照号}>
                <td>{r.快照号}</td>
                <td>{r.源卷}</td>
                <td>{r.层代}</td>
                <td>{r.态}</td>
                <td>
                  <span className={r.只读徽 === "亮" ? "徽亮" : "徽灭"}>{r.只读徽}</span>
                </td>
                <td>{r.只钉号 || "—"}</td>
                <td>{r.只读卷号 || "—"}</td>
                <td>{r.钉时 || "—"}</td>
                <td>
                  <button onClick={() => 跑(() => post("/升层代", { 快照号: r.快照号 }))}>升层代</button>
                </td>
                <td>
                  <button onClick={() => 跑(() => post("/可写差分", { 快照号: r.快照号 }))}>可写差分</button>
                </td>
                <td>
                  {r.只读徽 === "亮" ? (
                    <button onClick={() => 跑(() => post("/解除只读", { 快照号: r.快照号 }))}>解除只读</button>
                  ) : (
                    <button onClick={() => 跑(() => post("/声明只读", { 快照号: r.快照号 }))}>声明只读</button>
                  )}
                </td>
                <td>
                  <button onClick={() => 核证(r.快照号)}>核证</button>
                </td>
              </tr>
            ))}
            {!rows.length && (
              <tr>
                <td colSpan="12" className="空">暂无快照，先备活快照</td>
              </tr>
            )}
          </tbody>
        </table>
      </div>
      {核 && (
        <>
          <h2 style={{ marginTop: 18 }}>核证 · {核.快照号}</h2>
          <div className="格">
            <div className="项">快照号<b>{核.快照号}</b></div>
            <div className="项">只钉号<b>{核.只钉号 || "—"}</b></div>
            <div className="项">只读钉有无<b>{核.只读钉有无}</b></div>
            <div className="项">升代结果<b>{核.升代结果}</b></div>
            <div className="项">错码<b>{核.错码 || "—"}</b></div>
            <div className="项">只读卷号<b>{核.只读卷号 || "—"}</b></div>
            <div className="项">钉时<b>{核.钉时 || "—"}</b></div>
            {Object.entries(核.核对点).map(([k, v]) => (
              <div className="项" key={k}>
                {k}
                <b>{String(v)}</b>
              </div>
            ))}
          </div>
        </>
      )}
    </div>
  );
}
