// Pull Havenby's character cards straight out of the live worker so Night Guardian never drifts from the app.
// Usage: node tools/extract_characters.mjs [path/to/_worker.js]
// Writes data/characters.local.json (all characters, gitignored) and data/characters.demo.json (3 demo voices, committed).
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const here = path.dirname(fileURLToPath(import.meta.url));
const root = path.resolve(here, "..");
const src = process.argv[2] ||
  path.resolve(root, "..", "..", "上線檔", "havenby-site", "_worker.js");
const text = fs.readFileSync(src, "utf8");

// Slice `const NAME = {...};` by brace matching (strings in these objects never contain unbalanced braces).
function grabObject(name) {
  const start = text.indexOf(`const ${name} = {`);
  if (start < 0) throw new Error(`${name} not found in ${src}`);
  let i = text.indexOf("{", start), depth = 0;
  for (let j = i; j < text.length; j++) {
    if (text[j] === "{") depth++;
    else if (text[j] === "}" && --depth === 0) return new Function(`return (${text.slice(i, j + 1)});`)();
  }
  throw new Error(`unbalanced ${name}`);
}

const PERSONA = grabObject("NPC_PERSONA");
const FAMILIES = grabObject("FAM_THEME");

const out = [];
for (const [id, persona] of Object.entries(PERSONA)) out.push({ id, family: null, persona });
for (const [pid, fam] of Object.entries(FAMILIES)) {
  for (const [role, line] of Object.entries(fam.roles)) {
    out.push({
      id: `${pid}:${role}`,
      family: fam.name,
      // family role first: it overrides the generic persona (same order as famCtx in the worker)
      persona: `${line}\n（家族：${fam.name}）${fam.theme.split("【說話與互動風格】")[1] || ""}\n（基本個性）${PERSONA[role] || ""}`.trim(),
    });
  }
}

fs.mkdirSync(path.join(root, "data"), { recursive: true });
fs.writeFileSync(path.join(root, "data", "characters.local.json"), JSON.stringify(out, null, 1));
const demoIds = ["dad", "neighbor3", "class2"]; // quiet dad, theatrical Amy, tsundere otaku: the widest spread of voices
fs.writeFileSync(path.join(root, "data", "characters.demo.json"),
  JSON.stringify(out.filter(c => demoIds.includes(c.id)), null, 1));
console.log(`extracted ${out.length} characters (${Object.keys(PERSONA).length} base + ${out.length - Object.keys(PERSONA).length} family) from ${src}`);
