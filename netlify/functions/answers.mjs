import { getStore } from "@netlify/blobs";

/*
 * 问卷答卷在线接收与导出（站点级 Netlify Blobs，跨部署持久，凭证运行时自动注入）。
 *
 * 端点（与站点同源，前端直接 fetch）：
 *   POST  /.netlify/functions/answers                提交一份完整答卷（整份打包，按编号覆盖）
 *   GET   /.netlify/functions/answers?action=status   查看份数 / 总行数概览（公开，不含明细）
 *   GET   /.netlify/functions/answers?action=list    后台核对清单（需导出令牌）
 *   GET   /.netlify/functions/answers?action=export  导出合并 CSV（需导出令牌）
 *
 * 令牌：环境变量 ANSWERS_EXPORT_TOKEN；未配置时 list/export 拒绝访问，避免公开下载人口学信息。
 * 存储：每个受访者一个 JSON blob，key = responses/<participant_id>.json。
 * 更换存储版本（需清空旧答卷）时，把 STORE_NAME 版本号 +1。
 */

const STORE_NAME = "survey-answers-v1";

const FIELDS = [
  "participant_id", "age", "gender", "living_alone", "activity_convenience",
  "trial", "dimension", "image_A", "image_B", "choice", "timestamp",
];

const ID_RE = /^P\d{3}$/;

const json = (data, status = 200, extraHeaders = {}) =>
  new Response(JSON.stringify(data), {
    status,
    headers: { "Content-Type": "application/json; charset=utf-8", ...extraHeaders },
  });

const csvEscape = (v) => {
  const s = String(v ?? "");
  return /[",\r\n]/.test(s) ? '"' + s.replace(/"/g, '""') + '"' : s;
};

function rowsToCsv(rows) {
  const lines = [FIELDS.join(",")];
  for (const r of rows) {
    lines.push(FIELDS.map((f) => csvEscape(r[f])).join(","));
  }
  /* UTF-8 BOM，Excel 直接打开不乱码 */
  return "﻿" + lines.join("\r\n");
}

/* 校验并归一化一份提交；返回 { info, rows } 或抛出错误信息。 */
function normalize(payload) {
  if (!payload || typeof payload !== "object") throw new Error("body must be JSON");
  const info = payload.info;
  const rows = Array.isArray(payload.rows) ? payload.rows : null;
  if (!info || typeof info !== "object") throw new Error("missing info");
  if (!rows || rows.length === 0) throw new Error("missing rows");

  const participant_id = String(info.participant_id || "").trim();
  if (!ID_RE.test(participant_id)) throw new Error("invalid participant_id");

  const cleanRows = [];
  for (const r of rows) {
    if (!r || typeof r !== "object") throw new Error("row must be object");
    for (const f of ["trial", "dimension", "image_A", "image_B", "choice"]) {
      if (r[f] === undefined || r[f] === null || r[f] === "") throw new Error(`row missing ${f}`);
    }
    cleanRows.push({
      participant_id,
      age: info.age ?? "",
      gender: info.gender ?? "",
      living_alone: info.living_alone ?? "",
      activity_convenience: info.activity_convenience ?? "",
      trial: r.trial,
      dimension: r.dimension,
      image_A: r.image_A,
      image_B: r.image_B,
      choice: r.choice,
      timestamp: r.timestamp ?? "",
    });
  }

  return {
    info: {
      participant_id,
      schedule_no: info.schedule_no ?? "",
      age: info.age ?? "",
      gender: info.gender ?? "",
      living_alone: info.living_alone ?? "",
      activity_convenience: info.activity_convenience ?? "",
    },
    rows: cleanRows,
  };
}

function exportToken(req) {
  const expected = process.env.ANSWERS_EXPORT_TOKEN || "";
  if (!expected) return { ok: false, reason: "export token not configured" };
  const auth = req.headers.get("authorization") || "";
  const bearer = auth.startsWith("Bearer ") ? auth.slice(7) : "";
  const query = new URL(req.url).searchParams.get("token") || "";
  return { ok: bearer === expected || query === expected };
}

async function listResponses(store) {
  const { blobs } = await store.list({ prefix: "responses/" });
  const responses = [];
  for (const b of blobs) {
    const meta = await store.getWithMetadata(b.key, { type: "json" });
    const data = meta?.data;
    responses.push({
      participant_id: data?.info?.participant_id ?? b.key.replace(/^responses\//, "").replace(/\.json$/, ""),
      rowCount: Array.isArray(data?.rows) ? data.rows.length : 0,
      submittedAt: data?.submittedAt ?? meta?.metadata?.submittedAt ?? null,
    });
  }
  responses.sort((a, b) => a.participant_id.localeCompare(b.participant_id));
  return responses;
}

export default async (req) => {
  const url = new URL(req.url);
  const action = url.searchParams.get("action") || "status";
  const store = getStore({ name: STORE_NAME, consistency: "strong" });

  /* ---------- 提交一份答卷 ---------- */
  if (req.method === "POST") {
    let payload;
    try {
      payload = await req.json();
    } catch (e) {
      return json({ error: "invalid JSON body" }, 400);
    }
    let normalized;
    try {
      normalized = normalize(payload);
    } catch (e) {
      return json({ error: String(e.message || e) }, 400);
    }

    const key = `responses/${normalized.info.participant_id}.json`;
    const submittedAt = new Date().toISOString();
    try {
      await store.setJSON(key, {
        info: normalized.info,
        rows: normalized.rows,
        submittedAt,
      }, { metadata: { submittedAt, rowCount: normalized.rows.length } });
    } catch (e) {
      return json({ error: "store failed", detail: String(e) }, 500);
    }
    return json({ ok: true, participant_id: normalized.info.participant_id, rows: normalized.rows.length });
  }

  /* ---------- 概览（公开） ---------- */
  if (action === "status") {
    let responses;
    try {
      responses = await listResponses(store);
    } catch (e) {
      return json({ error: "list failed", detail: String(e) }, 500);
    }
    return json({
      count: responses.length,
      totalRows: responses.reduce((n, r) => n + r.rowCount, 0),
    });
  }

  /* ---------- 清单 / 导出（需令牌） ---------- */
  const auth = exportToken(req);
  if (!auth.ok) return json({ error: "unauthorized", reason: auth.reason }, 401);

  if (action === "list") {
    const responses = await listResponses(store);
    return json({ responses });
  }

  if (action === "export") {
    const { blobs } = await store.list({ prefix: "responses/" });
    const allRows = [];
    for (const b of blobs) {
      const meta = await store.getWithMetadata(b.key, { type: "json" });
      const data = meta?.data;
      if (data && Array.isArray(data.rows)) allRows.push(...data.rows);
    }
    allRows.sort((a, b) =>
      a.participant_id.localeCompare(b.participant_id) || Number(a.trial) - Number(b.trial)
    );
    const csv = rowsToCsv(allRows);
    const stamp = submittedStamp();
    return new Response(csv, {
      status: 200,
      headers: {
        "Content-Type": "text/csv; charset=utf-8",
        "Content-Disposition": `attachment; filename="answers_${stamp}.csv"`,
      },
    });
  }

  return json({ error: "unknown action" }, 400);
};

function submittedStamp() {
  return new Date().toISOString().slice(0, 19).replace(/[:T]/g, "-");
}
