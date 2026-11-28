import React, { useEffect, useState } from "react";
import { get } from "../api.js";

export default function 载界验() {
  const [v, setV] = useState(null);
  const [err, setErr] = useState("");
  const load = () => get("/载界验").then(setV).catch((e) => setErr(String(e)));
  useEffect(() => { load(); }, []);
  return (
    <div className="牌">
      <h2>载界验</h2>
      <p>核对名空间、挂载与忙点账是否自洽。</p>
      <div className="行"><button onClick={load}>重新核对</button></div>
      {err && <p className="bad">{err}</p>}
      {v && (
        <>
          <p className={v.valid ? "ok" : "bad"}>{v.valid ? "通过" : "未过"} · {v.说明}</p>
          <div className="格网">
            <div className="格"><span className="静">名空间</span><b>{v.名空间数}</b></div>
            <div className="格"><span className="静">已挂</span><b>{v.已挂数}</b></div>
            <div className="格"><span className="静">忙点</span><b>{v.忙点数}</b></div>
          </div>
          {v.挂载明细 && v.挂载明细.length > 0 && (
            <table className="表">
              <thead><tr><th>挂载号</th><th>目标</th><th>模式</th><th>子路径条数</th><th>投影</th></tr></thead>
              <tbody>
                {v.挂载明细.map((m) => (
                  <tr key={m.挂载号}>
                    <td className="path">{m.挂载号}</td>
                    <td className="path">{m.目标路径}</td>
                    <td>{m.模式}</td>
                    <td>{m.子路径条数}</td>
                    <td>{m.valid ? "一致" : "对不上"}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
          {v.issues && v.issues.length > 0 && (
            <ul className="bad">
              {v.issues.map((i) => (
                <li key={i}>{i}</li>
              ))}
            </ul>
          )}
        </>
      )}
    </div>
  );
}
