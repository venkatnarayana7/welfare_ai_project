import { resolve } from "node:path";
import { spawn } from "node:child_process";
import { setTimeout as wait } from "node:timers/promises";
import { existsSync } from "node:fs";
import assert from "node:assert/strict";

const port = Number(process.env.PORT || 3000);
const site = "http://127.0.0.1:" + port;
const api = "http://127.0.0.1:8000";
const smoke = process.argv.includes("--smoke");
const groq = process.argv.includes("--groq");
const search = groq || process.argv.includes("--search");
const children = [];
let failure;
function launch(command, args, cwd) {
  const child = spawn(command, args, { cwd, stdio: "inherit" });
  children.push(child);
  child.on("error", err => { failure = err; });
  child.on("exit", code => { failure = new Error(command + " exited (" + code + ")"); });
  return child;
}
function stop() {
  for (const child of children) if (child.exitCode === null) child.kill();
}
process.once("exit", stop);
process.once("SIGINT", () => process.exit(0));
process.once("SIGTERM", () => process.exit(0));

async function getJSON(url) {
  const res = await fetch(url, { signal: AbortSignal.timeout(3000) });
  if (!res.ok) throw Error(url + " returned " + res.status);
  return res.json();
}
async function ready(url, validate, attempts = 60) {
  for (let n = 0; n < attempts; n++) {
    if (failure) throw failure;
    try {
      const data = await getJSON(url);
      if (validate(data)) return data;
    } catch { /* Wait for startup. */ }
    await wait(500);
  }
  throw Error("Service unavailable at " + url);
}

const existing = await getJSON(api + "/health").catch(() => null);
if (existing && smoke) throw Error("Smoke test requires port 8000 to be free.");
if (!existing && !process.argv.includes("--full")) {
  const python = process.env.PORTAL_PYTHON || ["./.venv/Scripts/python.exe", "./.venv/bin/python"].find(p => existsSync("backend/" + p));
  if (!python) throw Error("Missing backend virtual environment. See START-HERE.txt.");
  console.log(search ? "Preparing local search. Initial indexing can take several minutes." : "Checking local demo documents...");
  launch(resolve("backend", python), ["-m", search ? "app.local_search" : "app.demo", ...(groq ? ["--groq"] : [])], "backend");
}
const health = await ready(api + "/health", h => ["local-rules", "local-search"].includes(h.mode) || h.checks?.database === "ok", search ? 1800 : 60);
if (search && health.mode !== "local-search") throw Error("Stop the service on port 8000 before starting local search.");
if (process.argv.includes("--full") && health.mode) throw Error("Stop the demo before starting Docker.");
if (health.mode && health.groq && !groq) throw Error("Stop the other portal on port 8000 before switching Groq mode.");
console.log(health.groq ? "Live Groq answers with local document retrieval." : "Local mode: " + health.mode);
if (groq && !health.groq) console.warn("Groq is unavailable. Showing local evidence only.");
launch(process.execPath, ["node_modules/next/dist/bin/next", "start", "-H", "127.0.0.1", "-p", String(port)], ".");
const schemes = await ready(site + "/api/v1/schemes", Array.isArray);
console.log(site, schemes.length, "schemes");
if (!schemes.length) console.warn("No active rules. See docs/DEPLOYMENT.md for source review and indexing.");
if (smoke) {
  assert.equal((await getJSON(site + "/api/v1/answer-mode")).mode, groq ? "groq" : search ? "search" : "rules");
  assert.equal(schemes.length, 16);
  for (const path of ["/", "/chat", "/schemes", "/admin/sign-in"]) {
    assert.equal((await fetch(site + path)).status, 200, path);
  }
  assert.equal((await fetch(site + "/login")).status, 404);
  const reply = await fetch(site + "/api/v1/chat", {
    method: "POST", headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ message: "How much money do farmers get every year under PM-KISAN?", profile: { occupation: "farmer", age: 45 } }),
  });
  assert.equal(reply.status, 200);
  const answer = await reply.json();
  console.log("English response", answer.status, answer.pipeline, answer.answer.slice(0, 180));
  assert.ok(answer.recommendations.some(card => card.scheme_name.includes("PM-KISAN")));
  if (search) {
    assert.ok(health.chunks > 0);
    assert.ok(answer.grounded && answer.citations.some(c => c.document_title.includes("PM-KISAN") && c.source_url && c.page));
    const localPdf = answer.citations.find(c => c.local_pdf)?.local_pdf;
    assert.ok(localPdf);
    const pdf = await fetch(site + localPdf);
    assert.equal(pdf.headers.get("content-type"), "application/pdf");
    assert.equal(Buffer.from(await pdf.arrayBuffer()).subarray(0, 5).toString(), "%PDF-");
    const ask = async message => {
      const response = await fetch(site + "/api/v1/chat", {
        method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ message }),
      });
      assert.equal(response.status, 200);
      return response.json();
    };
    const telugu = await ask("పీఎం కిసాన్ కింద రైతులకు ఎంత డబ్బు ఇస్తారు?");
    assert.equal(telugu.language, "te");
    assert.ok(telugu.citations.some(c => c.document_title.includes("PM-KISAN")));
    if (groq) {
      for (const response of [answer, telugu]) {
        console.log(response.language, response.pipeline, response.answer.slice(0, 210));
        assert.equal(response.pipeline, "rag", "Groq answer was not validated");
        assert.match(response.answer, /\[\d+\]/);
        assert.match(response.disclaimer, /Groq/);
      }
    }
    const unsupported = await ask("How much is the PM Internship stipend?");
    assert.equal(unsupported.status, "no_evidence");
    assert.equal(unsupported.citations.length, 0);
    console.log("English and Telugu source checks and unsupported-scheme refusal passed.");
    console.log("Verified passage citations from", health.chunks, "indexed passages.");
  }
  console.log("Guest portal smoke test passed.");
  stop();
} else {
  if (process.platform === "win32") {
    const browser = spawn("explorer.exe", [site], { detached: true, stdio: "ignore" });
    browser.on("error", () => console.warn("Open " + site + " in your browser."));
    browser.unref();
  }
  while (!failure) await wait(1000);
  throw failure;
}
