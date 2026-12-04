const fs = require("node:fs");
const path = require("node:path");
const dir = "E:/AI接单/tools/repo-queue/requests";
const id = "rq-mx95b4jm-ytdvn0";
const full = path.join(dir, id + ".json");
const raw = fs.readFileSync(full, "utf8").replace(/^\uFEFF/, "");
const req = JSON.parse(raw);
if (req.status === "done") { process.stdout.write("ALREADY_DONE\n"); process.exit(0); }
const ageMs = Date.now() - Date.parse(req.started_at || 0);
req.status = "pending";
delete req.started_at;
req.not_before = null;
req.last_error = "orphan recovered: worker died during REST fallback, reset to pending";
fs.writeFileSync(full, JSON.stringify(req, null, 2));
process.stdout.write(JSON.stringify({ id: req.id, status: req.status, attempts: req.attempts, ageMin: Math.round(ageMs/60000) }) + "\n");