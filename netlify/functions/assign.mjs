import { getStore } from "@netlify/blobs";

/*
 * 多设备自动发号：跨设备共享“已用卷号”状态。
 * 存储在站点级 Netlify Blobs（跨部署持久，凭证由运行时自动注入，无需密钥）。
 *
 * 端点：
 *   GET /.netlify/functions/assign?action=next   取最小未用段号并占用
 *   GET /.netlify/functions/assign?action=status  查看已用/剩余（调试与兜底用）
 *
 * 注意：TOTAL_SEGMENTS 必须与 web_survey/schedule.csv 的段数一致；
 * 重算排程表后，请同步修改这里的数字。
 */
const TOTAL_SEGMENTS = 329;

const json = (data, status = 200) =>
  new Response(JSON.stringify(data), {
    status,
    headers: { "Content-Type": "application/json; charset=utf-8" },
  });

async function readPool(store) {
  const meta = await store.getWithMetadata("pool", { type: "json" });
  const pool =
    meta && meta.data && Array.isArray(meta.data.used) ? meta.data : { used: [] };
  return { pool, etag: meta?.etag ?? null };
}

function pickNext(used) {
  const taken = new Set(used);
  for (let no = 1; no <= TOTAL_SEGMENTS; no++) {
    if (!taken.has(no)) return no;
  }
  return null;
}

export default async (req) => {
  const url = new URL(req.url);
  const action = url.searchParams.get("action") || "next";
  const store = getStore({ name: "survey-assign", consistency: "strong" });

  if (action === "status") {
    const { pool } = await readPool(store);
    return json({
      total: TOTAL_SEGMENTS,
      used: pool.used,
      remaining: TOTAL_SEGMENTS - pool.used.length,
    });
  }

  if (action !== "next") return json({ error: "unknown action" }, 400);

  /* Blobs 无原子锁：用 ETag 条件写 + 重试，尽量避免并发覆盖导致同号。 */
  for (let attempt = 0; attempt < 5; attempt++) {
    const { pool, etag } = await readPool(store);
    const no = pickNext(pool.used);
    if (no === null) return json({ error: "no segment left" }, 409);

    const next = { used: [...pool.used, no], updatedAt: new Date().toISOString() };
    try {
      const res = await store.setJSON(
        "pool",
        next,
        etag ? { onlyIfMatch: etag } : {}
      );
      if (res && res.modified === false) continue; // 已被并发改动，重读重试
      return json({
        no,
        id: "P" + String(no).padStart(3, "0"),
        total: TOTAL_SEGMENTS,
        remaining: TOTAL_SEGMENTS - next.used.length,
      });
    } catch (e) {
      if (attempt === 4) return json({ error: "assign failed", detail: String(e) }, 500);
    }
  }
  return json({ error: "contention, please retry" }, 409);
};
