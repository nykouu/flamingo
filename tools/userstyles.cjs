// Catppuccin's userstyles (github.com/catppuccin/userstyles), compiled to
// one plain CSS file for a browser's userContent.css, with a palette of the
// style's in place of Catppuccin's (tools/adapt-apps.py Websites writes it).
//
//   node userstyles.cjs LESS_MODULE REPO LIB OUT VARS_JSON [EXTRAS_JSON [OFF_JSON]]
//
// EXTRAS_JSON: other usercss styles, LESS or Stylus (the `stylus` package
// next to `less`), after Catppuccin's: [{"file", "vars", "append",
// "replaces"}]: "vars" over the style's defaults, "append" CSS added under
// the style's first @-moz-document, "replaces" a Catppuccin style (its
// folder) left out for it.
//
// LESS_MODULE: the folder of the `less` package; REPO: the userstyles
// checkout; LIB: the palette library to use in place of
// https://userstyles.catppuccin.com/lib/std/v1.less (and lib.less);
// VARS_JSON: the variables every style gets over its own defaults
// ({"darkFlavor": "mocha", ...}). Each style's other variables keep the
// defaults its metadata gives, as Stylus would install it. A style that
// does not compile is left out and named on stderr. Prints the count.
"use strict";
const fs = require("fs");
const path = require("path");
const [lessDir, repo, lib, out, varsJson] = process.argv.slice(2);
const less = require(lessDir);
const vars = JSON.parse(varsJson || "{}");
const extras = JSON.parse(process.argv[7] || "[]");
// (OFF_JSON, the 8th: the styles, by folder, turned off in Settings ›
// Style Applications › Websites)
const skip = new Set([...extras.map((x) => x.replaces).filter(Boolean), ...JSON.parse(process.argv[8] || "[]")]);

// A usercss metadata @var's default, as a LESS value.
function defaults(meta) {
  const out = {};
  for (const line of meta.split("\n")) {
    const m = line.match(/^@var\s+(\w+)\s+([\w-]+)\s+(?:"[^"]*"|'[^']*'|\S+)\s+(.*)$/);
    if (!m) continue;
    const [, type, name, rest] = m;
    let v = null;
    if (type === "select") {
      const opts = [...rest.matchAll(/"([^"]*)"/g)].map((x) => x[1]);
      const pick = opts.find((o) => o.endsWith("*")) || opts[0] || "";
      v = pick.replace(/\*$/, "").split(":")[0];
    } else if (type === "checkbox") {
      v = rest.trim();
    } else if (type === "range" || type === "number") {
      const a = rest.match(/\[\s*([-\d.]+)\s*(?:,[^,\]]*){0,3}(?:,\s*['"]([^'"]*)['"])?\s*\]/);
      v = a ? a[1] + (a[2] || "") : rest.trim();
    } else if (type === "color") {
      v = rest.trim().replace(/^["']|["']$/g, "");
    } else {
      // (text: as Stylus gives it to LESS, the text itself)
      const t = rest.trim();
      v = t.replace(/^"(.*)"$/s, "$1").replace(/^'(.*)'$/s, "$1");
    }
    out[name] = v;
  }
  return out;
}

// Every declaration !important. A userContent.css is a user stylesheet,
// which loses to the site's own CSS unless !important; Stylus puts the same
// styles in as the site's (author) CSS, where they win by coming last. So
// that they win here too, each declaration is made !important, but not
// inside @keyframes, @font-face, @page or @property, where !important is
// not allowed (the declaration would be dropped).
const importantPlugin = {
  install(lessLib, pluginManager) {
    class Important {
      constructor() {
        this._visitor = new lessLib.visitors.Visitor(this);
        this.isReplacing = false;
        this.isPreEvalVisitor = false;
        this.inside = 0;
      }
      run(root) {
        return this._visitor.visit(root);
      }
      exempt(n) {
        return /keyframes|font-face|^@page|^@property|counter-style/.test(n.name || "");
      }
      visitAtRule(n) {
        if (this.exempt(n)) this.inside++;
        return n;
      }
      visitAtRuleOut(n) {
        if (this.exempt(n)) this.inside--;
      }
      visitDeclaration(n) {
        if (!this.inside && !n.variable && !(n.important || "").trim()) n.important = " !important";
        return n;
      }
    }
    pluginManager.addVisitor(new Important());
  },
};

// One of the other styles: compiled by its own preprocessor with its
// variables, then through LESS (plain CSS is LESS) for the !important.
async function extra(x) {
  let src = fs.readFileSync(x.file, "utf8");
  const mm = src.match(/\/\*\s*==UserStyle==([\s\S]*?)==\/UserStyle==\s*\*\//);
  const meta = mm ? mm[1] : "";
  if (mm) src = src.replace(mm[0], "");
  const v = Object.assign(defaults(meta.replace(/\[\s*\n([\s\S]*?)\]/g, (m, b) => "[" + b.replace(/\n\s*/g, " ") + "]")), x.vars || {});
  const pre = ((meta.match(/@preprocessor\s+(\w+)/) || [])[1] || "default").toLowerCase();
  let css;
  if (pre === "stylus") {
    const stylus = require(path.join(path.dirname(lessDir), "stylus"));
    const head = Object.entries(v).map(([k, val]) => `${k} = ${val}`).join("\n");
    css = await new Promise((ok, no) =>
      stylus(head + "\n" + src, { filename: x.file }).render((e, r) => (e ? no(e) : ok(r))));
  } else if (pre === "less") {
    const head = Object.entries(v).map(([k, val]) => `@${k}: ${val};`).join("\n");
    css = (await less.render(head + "\n" + src, { filename: x.file, math: "parens-division" })).css;
  } else {
    css = src;
  }
  if (x.append) {
    const doc = src.match(/@-moz-document\s[^{]*\{/);
    if (doc) css += "\n" + doc[0] + "\n" + x.append + "\n}\n";
  }
  const r = await less.render(css, { filename: x.file, compress: true, plugins: [importantPlugin] });
  const name = (meta.match(/@name\s+(.*)/) || [, path.basename(x.file)])[1].trim();
  return `/* ${name} */\n` + r.css
    .replace(/@(media|supports|container)([^{]*)\{/g, (m, k, q) => `@${k}${q.replace(/\s*!important/g, "")}{`)
    .replace(/(\s*!important){2,}/g, " !important");
}

async function main() {
  const dirs = fs.readdirSync(path.join(repo, "styles")).sort();
  const parts = [];
  let n = 0;
  for (const d of dirs) {
    const file = path.join(repo, "styles", d, "catppuccin.user.less");
    if (!fs.existsSync(file) || skip.has(d)) continue;
    let src = fs.readFileSync(file, "utf8");
    const mm = src.match(/\/\*\s*==UserStyle==([\s\S]*?)==\/UserStyle==\s*\*\//);
    const meta = mm ? mm[1] : "";
    if (mm) src = src.replace(mm[0], "");
    const v = Object.assign(defaults(meta), vars);
    // (the library from here; other imports are Catppuccin's own palettes
    // from the web, which would bring their colours back: left out)
    src = src.replace(/@import\s+"https:\/\/userstyles\.catppuccin\.com\/lib\/[^"]*";/g, `@import "${lib}";`);
    src = src.replace(/@import\s*\(css\)\s*url\([^)]*\)[^;]*;/g, "");
    src = src.replace(/@import\s+url\([^)]*\)[^;]*;/g, "");
    const head = Object.entries(v).map(([k, x]) => `@${k}: ${x};`).join("\n");
    try {
      const r = await less.render(head + "\n" + src, { filename: file, math: "parens-division", compress: true, plugins: [importantPlugin] });
      const name = (meta.match(/@name\s+(.*)/) || [, d])[1].trim();
      // (the visitor reaches media queries' features too, and a value
      // that carried its own !important gets a second: both undone)
      const css = r.css
        .replace(/@(media|supports|container)([^{]*)\{/g, (m, k, q) => `@${k}${q.replace(/\s*!important/g, "")}{`)
        .replace(/(\s*!important){2,}/g, " !important");
      parts.push(`/* ${name} */\n${css}`);
      n++;
    } catch (e) {
      process.stderr.write(`${d}: ${(e.message || e).toString().split("\n")[0]}\n`);
    }
  }
  for (const x of extras) {
    try {
      parts.push(await extra(x));
      n++;
    } catch (e) {
      process.stderr.write(`${path.basename(x.file)}: ${(e.message || e).toString().split("\n")[0]}\n`);
    }
  }
  fs.writeFileSync(out + ".tmp", parts.join("\n"));
  fs.renameSync(out + ".tmp", out);
  process.stdout.write(String(n) + "\n");
}
main().catch((e) => {
  process.stderr.write(String(e) + "\n");
  process.exit(1);
});
