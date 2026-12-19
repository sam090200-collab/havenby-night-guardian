// Tiny CLI around Havenby's own rules, so the Python guardian runs the exact same code as the app.
// stdin: {"texts": ["...", ...]}  ->  stdout: {"level": "high"|"soft"|"", "index": n}
// stdin: {"scales": {"BSRS-5": [..], "PHQ-9": [..]}} -> stdout: {"level": "high"|"resource"|"care"|"none", "reasons": [...]}
const R = require("./havenby_rules.js");
let raw = "";
process.stdin.on("data", (c) => (raw += c)).on("end", () => {
  const q = JSON.parse(raw);
  if (q.texts) {
    for (let i = 0; i < q.texts.length; i++) {
      const level = R.hvCrisis(q.texts[i]);
      if (level) return console.log(JSON.stringify({ level, index: i, rev: R.RULES_REV }));
    }
    return console.log(JSON.stringify({ level: "", rev: R.RULES_REV }));
  }
  const rank = { none: 0, care: 1, resource: 2, high: 3 };
  let level = "none", reasons = [];
  for (const [scale, answers] of Object.entries(q.scales || {})) {
    if (!R.RISK_SCALES[scale]) continue;
    const items = R.riskItems(scale, answers);
    const sumN = R.RISK_SCALES[scale].sumN, part = items.slice(0, sumN);
    const total = part.every((v) => v != null) ? part.reduce((a, b) => a + b, 0) : null;
    const r = R.riskRules(scale, items, total, [], Date.now());
    reasons.push(...r.reasons.map((x) => `${scale}:${x}`));
    if (rank[r.level] > rank[level]) level = r.level;
  }
  console.log(JSON.stringify({ level, reasons, rev: R.RULES_REV }));
});
