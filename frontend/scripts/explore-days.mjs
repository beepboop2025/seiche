// The dollar funding rules of the front page, for the pages that load no app.
//
//     node scripts/explore-days.mjs            writes public/research-ui/explore/funding-days.js
//     node scripts/explore-days.mjs --check    fails when that file is not what src/fundingDays.ts says
//
// src/fundingDays.ts decides what a published board may be drawn as, and what one day of it says. The static pages draw
// the same board, so they read it with the same file: its types are taken off here and nothing else is changed. Edit the
// TypeScript file, never the copy.
import { readFileSync, writeFileSync } from "node:fs";
import ts from "typescript";

const at = (path) => new URL(path, import.meta.url);
const COPY = at("../public/research-ui/explore/funding-days.js");

export function plainScript() {
  const source = readFileSync(at("../src/fundingDays.ts"), "utf8");
  const { outputText } = ts.transpileModule(source, { compilerOptions: { module: ts.ModuleKind.ES2022, target: ts.ScriptTarget.ES2022, removeComments: false } });
  return `// Made from frontend/src/fundingDays.ts by frontend/scripts/explore-days.mjs: change it there, then run that script.\n${outputText.trimEnd()}\n`;
}

if (process.argv[1] && import.meta.url === new URL(`file://${process.argv[1]}`).href) {
  const want = plainScript();
  if (process.argv.includes("--check")) {
    if (readFileSync(COPY, "utf8") !== want) { console.error("public/research-ui/explore/funding-days.js is not what src/fundingDays.ts says; run node scripts/explore-days.mjs"); process.exitCode = 1; }
  } else {
    writeFileSync(COPY, want);
    console.log(`${want.split("\n").length - 1} lines written`);
  }
}
