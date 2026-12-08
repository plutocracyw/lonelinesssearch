import { getStore } from "@netlify/blobs";

/*
 * 多设备自动发号：跨设备共享“已用卷号”状态。
 * 存储在站点级 Netlify Blobs（跨部署持久，凭证由运行时自动注入，无需密钥）。
 *
 * 端点：
 *   GET /.netlify/functions/assign?action=next   取最小未用段号并占用
 *   GET /.netlify/functions/assign?action=status  查看已用/剩余（调试与兜底用）
 *
 * 段数上限不写死：运行时读取同站 web_survey/schedule.csv，
 * 按其中 participant 去重计数，表有多少段就允许发多少份；重算排程表后无需改本文件。
 */

const SCHEDULE_PATH = "/web_survey/schedule.csv";
const CACHE_TTL_MS = 60_000;
/* 队列池名：需要清空已用卷号时，把版本号 +1（如 v2 -> v3），旧池自动废弃。 */
const STORE_NAME = "survey-assign-v2";

let cachedTotal = 0;
let cachedAt = 0;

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

/* 读取排程表段数（participant 去重计数），内存缓存 60 秒。 */
async function loadTotal() {
  const now = Date.now();
  if (cachedTotal > 0 && now - cachedAt < CACHE_TTL_MS) return cachedTotal;

  const base =
    process.env.URL || process.env.NETLIFY_SITE_URL || process.env.DEPLOY_URL || "";
  const resp = await fetch(base + SCHEDULE_PATH, {
    signal: AbortSignal.timeout(8000),
  });
  if (!resp.ok) throw new Error(`schedule fetch failed: ${resp.status}`);

  const lines = (await resp.text()).trim().split(/\r?\n/);
  if (lines.length < 2) throw new Error("schedule empty");
  const head = lines[0].split(",");
  const idx = head.indexOf("participant");
  if (idx < 0) throw new Error("schedule header missing participant");

  const participants = new Set();
  for (let i = 1; i < lines.length; i++) {
    if (!lines[i].trim()) continue;
    participants.add(lines[i].split(",")[idx]);
  }
  cachedTotal = participants.size;
  cachedAt = now;
  return cachedTotal;
}

function pickNext(used, total) {
  const taken = new Set(used);
  for (let no = 1; no <= total; no++) {
    if (!taken.has(no)) return no;
  }
  return null;
}

export default async (req) => {
  const url = new URL(req.url);
  const action = url.searchParams.get("action") || "next";
  const store = getStore({ name: STORE_NAME, consistency: "strong" });

  let total;
  try {
    total = await loadTotal();
  } catch (e) {
    return json({ error: "schedule unavailable", detail: String(e) }, 503);
  }

  if (action === "status") {
    const { pool } = await readPool(store);
    return json({
      total,
      used: pool.used,
      remaining: total - pool.used.length,
    });
  }

  if (action !== "next") return json({ error: "unknown action" }, 400);

  /* Blobs 无原子锁：用 ETag 条件写 + 重试，尽量避免并发覆盖导致同号。 */
  for (let attempt = 0; attempt < 5; attempt++) {
    const { pool, etag } = await readPool(store);
    const no = pickNext(pool.used, total);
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
        total,
        remaining: total - next.used.length,
      });
    } catch (e) {
      if (attempt === 4) return json({ error: "assign failed", detail: String(e) }, 500);
    }
  }
  return json({ error: "contention, please retry" }, 409);
};
