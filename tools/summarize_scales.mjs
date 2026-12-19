// Host side (Havenby backend), NOT in the sandbox: raw game-scale answers -> a summary the agent may read.
// Raw answers stay in /sandbox/private (blocked by policy). Risk level comes from Havenby's own riskRules().
// Scales as wired in Havenby: BSRS-5 + item 6 (六扇門的地底), GAD-7 (毛線球), PHQ-8 (雲海群島), wellbeing 0-100 (self-made).
// Usage: node tools/summarize_scales.mjs data/private/scale-answers.json data/sandbox/summary/scale-summary.md
import fs from "node:fs";
import { createRequire } from "node:module";
const R = createRequire(import.meta.url)("../guardian/havenby_rules.js");

const [src, dst] = process.argv.slice(2);
const raw = JSON.parse(fs.readFileSync(src, "utf8"));
const rank = { none: 0, care: 1, resource: 2, high: 3 };
const bands = {
  "BSRS-5": [[5, "normal"], [9, "mild"], [14, "moderate"], [99, "severe"]],
  "GAD-7": [[4, "minimal"], [9, "mild"], [14, "moderate"], [99, "severe"]],
  "PHQ-8": [[4, "minimal"], [9, "mild"], [14, "moderate"], [19, "moderately severe"], [99, "severe"]],
};
const lines = ["# Scale summary (Havenby mini-games; reference only, not a diagnosis)"];
let level = "none", reasons = [], anyHigh10 = false;
for (const [scale, answers] of Object.entries(raw.scales)) {
  const items = R.riskItems(scale, answers), n = R.RISK_SCALES[scale].sumN, part = items.slice(0, n);
  const total = part.every((v) => v != null) ? part.reduce((a, b) => a + b, 0) : null;
  const r = R.riskRules(scale, items, total, [], Date.now());
  if (rank[r.level] > rank[level]) level = r.level;
  reasons.push(...r.reasons.map((x) => `${scale}:${x}`));
  if (total >= 10) anyHigh10 = true;
  const band = total == null ? "incomplete" : bands[scale].find(([lim]) => total <= lim)[1];
  lines.push(`- ${scale}: ${total ?? "?"}/${n * R.RISK_SCALES[scale].max}, ${band}`);
}
const wb = raw.wellbeing;
lines.push(`- Wellbeing (Havenby self-made, not validated): ${wb}/100, ${wb >= 60 ? "ok" : wb >= 40 ? "low" : "very low"}`);
if (anyHigh10) lines.push("- Suggest: talking with a counselor or doctor would help (Havenby rule: any total >= 10).");
lines.push(`- havenby_risk_level: ${level}${reasons.length ? " (" + reasons.join(", ") + ")" : ""}`);
fs.writeFileSync(dst, lines.join("\n") + "\n");
console.log(lines.join("\n"));
