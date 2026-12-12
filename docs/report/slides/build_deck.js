// Builds the final-talk deck from docs/report/slides_outline.md.
//
//   pixi run -e report slides          ->  output/slides/final_talk.pptx
//   (or: node docs/report/slides/build_deck.js <out.pptx>, after `npm ci` in docs/report/slides)
//
// Prerequisites: the pinned pptxgenjs and jszip in docs/report/slides/package.json (installed by the
// slides-deps task). Figures and the RQ1 spread table are read from the git-ignored output/ folder;
// any that is missing becomes a dashed TBD box, so the deck always builds. The test and RQ3 charts read the
// final_test runs in output/models/ (TEST_RUNS), the failure slide report Figure 3
// (scripts/evaluate/test_skill_figure.py), the backup CV chart the tuned CV runs (CV_RUNS), the learning
// curves the final_fit runs (FINAL_RUNS); the cost table holds report Table C1 (COMPUTE).
//
// Formatting follows Google Slides' default "Simple Light" theme so the deck imports as a native
// Google Slides deck: 16:9 at 10 x 5.625 in, Arial throughout, black titles and dark-grey body text,
// Google's layout names and placeholder positions (defineLayouts), and the Simple Light colour scheme
// written into the theme (SIMPLE_LIGHT). One deliberate change: content titles are 24 pt rather than
// 28 pt, because every title here is a one-sentence claim. Dataset colours match the report figures
// (NLDAS blue, L4 surface orange, L4 root zone green).

const fs = require("fs");
const path = require("path");
const pptxgen = require("pptxgenjs");
const JSZip = require("jszip");

const ROOT = path.resolve(__dirname, "../../..");
const OUT = path.resolve(process.argv[2] || path.join(ROOT, "output/slides/final_talk.pptx"));
const FIG = {
  araki: "docs/report/slides/assets/araki2025_fig1.png",  // Araki et al. 2025, Fig. 1, whole and unmodified (see README)
  stations: "output/reports/2015-2025/figures/paper/F1_stations.png",
  drydownLaw: "output/reports/2015-2025/figures/D0_drydown_curve.png",
  rq1: "output/reports/2015-2025_rq1/figures/paper/F7_aridity_season.png",
  boosting: "output/reports/2015-2025/figures/D1_boosting.png",
  endToEnd: "output/reports/2015-2025/figures/D3_parametric_end_to_end.png",
  lstm: "output/reports/2015-2025/figures/D4_lstm.png",
  testGroups: "output/reports/2015-2025/figures/paper/test_skill_groups.png",   // report Figure 3
};
const SPREAD_TABLE = "output/reports/2015-2025_rq1/tables/T9_within_between.csv";
// Tuned spatial-CV runs on the CHIRPS windows (docs/tuning_cv_results.md), in DATASETS order.
const CV_RUNS = [
  "output/models/2015-2025_nldas_rainwin10e2_cv",
  "output/models/2015-2025_l4_rainwin10e2_cv_layer-surface",
  "output/models/2015-2025_l4_rainwin10e2_cv_layer-rootzone",
];
const FINAL_RUNS = [   // final settings (one full-data tuning per dataset); learning_curves.csv: each CV fold
  "output/models/2015-2025_nldas_rainwin10e2_final_fit",
  "output/models/2015-2025_l4_rainwin10e2_final_fit_layer-surface",
  "output/models/2015-2025_l4_rainwin10e2_final_fit_layer-rootzone",
];
const TEST_RUNS = [   // final models scored once on the held-out test regions (2026-12-12)
  "output/models/2015-2025_nldas_rainwin10e2_final_test",
  "output/models/2015-2025_l4_rainwin10e2_final_test_layer-surface",
  "output/models/2015-2025_l4_rainwin10e2_final_test_layer-rootzone",
];
const CURVE_MODELS = [["parametric_end_to_end", "MLP"], ["sequence_lstm", "LSTM"]];
// Report Table C1 (docs/report/sections/appendix_c_compute.tex), on Klone: final grid-search wall time (min)
// per dataset (DATASETS order), the three products at once; refit on all development stations and predict
// all test windows (s), summed over the products (output/benchmarks/final_models/times.csv).
const COMPUTE = [
  ["Boosting", "13 CPU cores", [8, 10, 7], "17 / 1.1"],
  ["Parametric MLP", "13 CPU cores", [9, 68, 7], "801 / 0.1"],
  ["LSTM", "4 RTX 6000 GPUs", [104, 89, 56], "52 / 0.9"],
];
const CV_MODELS = [
  ["climatology", "Pooled climatology"], ["global_rescale", "Global rescale"],
  ["parametric_end_to_end", "Parametric MLP"], ["boosting", "Boosting"], ["sequence_lstm", "LSTM"],
];

// Google Slides "Simple Light" colour scheme (written into the theme after the build).
const SIMPLE_LIGHT = {
  dk1: "000000", lt1: "FFFFFF", dk2: "595959", lt2: "EEEEEE",
  accent1: "4285F4", accent2: "212121", accent3: "78909C", accent4: "FFAB40", accent5: "0097A7", accent6: "EEFF41",
  hlink: "0097A7", folHlink: "0097A7",
};
const PALETTE = {
  title: SIMPLE_LIGHT.dk1,   // titles and emphasis
  text: SIMPLE_LIGHT.dk2,    // body text
  fill: SIMPLE_LIGHT.lt2,    // card and TBD fill
  rule: "B7B7B7",            // dashed TBD outline, arrows
  nldas: "257DE0",
  l4s: "F47230",
  l4rz: "00B894",
};
const FONT = "Arial";
// Google Slides geometry (in): 16:9 canvas, placeholder margin, body placeholder box.
const W = 10, H = 5.625, MX = 0.341;
const CONTENT_Y = 1.26, CONTENT_W = W - 2 * MX, CONTENT_H = 3.736;
const COL_W = 4.375, COL2_X = W - MX - COL_W;      // TITLE_AND_TWO_COLUMNS bodies
const BODY = 14;                                    // body size for text placed on TITLE_ONLY slides
const BULLET = { characterCode: "25CF", indent: 18 };

const DATASETS = [
  { key: "NLDAS surface", label: "NLDAS-2 Noah surface", color: PALETTE.nldas },
  { key: "L4 surface", label: "SMAP L4 surface", color: PALETTE.l4s },
  { key: "L4 root zone", label: "SMAP L4 root zone", color: PALETTE.l4rz },
];

// ---------------------------------------------------------------------------------------------
function exists(rel) { return fs.existsSync(path.join(ROOT, rel)); }

function readSpread() {
  // CHIRPS-window rows of the RQ1 spread table: within- and between-station IQR of tau (days).
  if (!exists(SPREAD_TABLE)) return null;
  const [head, ...rows] = fs.readFileSync(path.join(ROOT, SPREAD_TABLE), "utf8").trim().split(/\r?\n/);
  const cols = head.split(",");
  const recs = rows.map((r) => Object.fromEntries(r.split(",").map((v, i) => [cols[i], v])));
  const pick = (ds, series) => recs.find((r) => r.regime.includes("CHIRPS") && r.dataset === ds &&
    r.metric === "tau_days_valid" && r.series === series);
  const out = {};
  for (const series of ["probe", "difference"]) {
    out[series] = DATASETS.map((d) => {
      const r = pick(d.key, series);
      return r ? { within: +r.within_station_iqr, between: +r.between_station_iqr } : null;
    });
    if (out[series].some((v) => v === null)) return null;
  }
  return out;
}

function readCsv(rel) {
  // Plain comma-separated file without quoted fields -> array of records.
  const [head, ...rows] = fs.readFileSync(path.join(ROOT, rel), "utf8").trim().split(/\r?\n/);
  const cols = head.split(",");
  return rows.map((r) => Object.fromEntries(r.split(",").map((v, i) => [cols[i], v])));
}

function readCvSkill() {
  // Skill against the uncorrected product, cell-equal, over all CV folds: {value, lo, hi} with the
  // 300 km block interval, per dataset (DATASETS order) and model (CV_MODELS order).
  if (!CV_RUNS.every((d) => exists(`${d}/metrics.csv`))) return null;
  const out = CV_RUNS.map((d) => {
    const recs = readCsv(`${d}/metrics.csv`);
    return CV_MODELS.map(([m]) => {
      const r = recs.find((x) => x.model === m && x.fold === "all" && x.stratum === "all" &&
        x.metric === "skill_vs_uncorrected" && x.weighting === "cell" && x.component === "overall");
      return r ? { value: +r.value, lo: +r.block_ci_lo, hi: +r.block_ci_hi } : null;
    });
  });
  return out.flat().some((v) => v === null) ? null : out;
}

function readTest() {
  // Per dataset (DATASETS order), from the final_test metrics.csv (cell-equal, fold "all"):
  // pooled skill against the uncorrected product per CV_MODELS model with the 300 km block interval, and
  // the covariate gain of boosting and the LSTM.
  if (!TEST_RUNS.every((d) => exists(`${d}/metrics.csv`))) return null;
  const out = TEST_RUNS.map((d) => {
    const recs = readCsv(`${d}/metrics.csv`).filter((x) => x.fold === "all" && x.weighting === "cell" && x.component === "overall");
    const get = (model, metric, stratum) => recs.find((x) => x.model === model && x.metric === metric && x.stratum === stratum);
    const val = (r) => (r ? { value: +r.value, lo: +r.block_ci_lo, hi: +r.block_ci_hi } : null);
    return {
      pooled: CV_MODELS.map(([m]) => val(get(m, "skill_vs_uncorrected", "all"))),
      covariates: [["boosting", "boosting_no_covariates"], ["sequence_lstm", "sequence_lstm_no_covariates"]]
        .map(([m, ref]) => val(get(m, `skill_vs_${ref}`, "all"))),
    };
  });
  const ok = out.every((d) => [...d.pooled, ...d.covariates].every((v) => v !== null));
  return ok ? out : null;
}

function readCurves() {
  // Per dataset (DATASETS order) and model (CURVE_MODELS order): mean over CV folds of the training and
  // held-out loss at each epoch. Only the leading plain columns are read (params is a quoted field later).
  if (!FINAL_RUNS.every((d) => exists(`${d}/learning_curves.csv`))) return null;
  const out = FINAL_RUNS.map((d) => {
    const recs = readCsv(`${d}/learning_curves.csv`);
    return CURVE_MODELS.map(([m]) => {
      const rows = recs.filter((r) => r.model === m);
      if (!rows.length) return null;
      const epochs = [...new Set(rows.map((r) => +r.epoch))].sort((a, b) => a - b);
      const mean = (e, col) => { const xs = rows.filter((r) => +r.epoch === e).map((r) => +r[col]); return xs.reduce((a, b) => a + b, 0) / xs.length; };
      return { epochs, train: epochs.map((e) => mean(e, "train_loss")), valid: epochs.map((e) => mean(e, "valid_loss")),
        folds: new Set(rows.map((r) => r.fold)).size };
    });
  });
  return out.flat().some((v) => v === null) ? null : out;
}

function barChart(pres, slide, labels, series, x, y, w, h, opts) {
  // Clustered column chart, one series per dataset in the dataset colours, labels in the body text style.
  slide.addChart(pres.charts.BAR, series.map((values, i) => ({ name: DATASETS[i].label, labels, values })), {
    x, y, w, h, barDir: "col", barGrouping: "clustered", barGapWidthPct: 50,
    chartColors: DATASETS.map((d) => d.color), showTitle: true, titleFontSize: 14, titleColor: PALETTE.title,
    titleFontFace: "+mn-lt", showValue: true, dataLabelPosition: "outEnd", dataLabelFontSize: 10,
    dataLabelColor: PALETTE.text, dataLabelFontFace: "+mn-lt",
    showLegend: true, legendPos: "b", legendFontSize: 11, legendColor: PALETTE.text, legendFontFace: "+mn-lt",
    catAxisLabelFontSize: 11, catAxisLabelColor: PALETTE.text, catAxisLabelFontFace: "+mn-lt",
    valAxisLabelFontSize: 11, valAxisLabelColor: PALETTE.text, valAxisLabelFontFace: "+mn-lt",
    showValAxisTitle: true, valAxisTitleFontSize: 11, valAxisTitleColor: PALETTE.text,
    valGridLine: { color: "E5E5E5", size: 0.75 }, catGridLine: { style: "none" },
    ...opts,
  });
}

function defineLayouts(pres) {
  // Simple Light layouts, by Google's own names and placeholder boxes.
  const ph = (name, type, x, y, w, h, fontSize, extra) => ({
    placeholder: { options: { name, type, x, y, w, h, fontFace: FONT, fontSize,
      color: type === "title" ? PALETTE.title : PALETTE.text, align: "left", valign: "top", ...(extra || {}) }, text: "" },
  });
  const title = () => ph("title", "title", MX, 0.35, CONTENT_W, 0.85, 24);
  const number = () => ({ x: 9.266, y: 5.1, w: 0.6, h: 0.43, fontFace: FONT, fontSize: 10, color: PALETTE.text,
    align: "right" });
  const layouts = [
    ["TITLE", [ph("title", "title", MX, 0.814, CONTENT_W, 2.244, 52, { valign: "bottom" }),
      ph("body", "body", MX, 3.099, CONTENT_W, 0.867, 28)]],
    ["SECTION_HEADER", [ph("title", "title", MX, 2.352, CONTENT_W, 0.921, 36, { valign: "middle" })]],
    ["TITLE_AND_BODY", [title(), ph("body", "body", MX, CONTENT_Y, CONTENT_W, CONTENT_H, 18)]],
    ["TITLE_AND_TWO_COLUMNS", [title(), ph("body", "body", MX, CONTENT_Y, COL_W, CONTENT_H, 18),
      ph("body2", "body", COL2_X, CONTENT_Y, COL_W, CONTENT_H, 18)]],
    ["TITLE_ONLY", [title()]],
    ["MAIN_POINT", [ph("title", "title", MX, 1.21, CONTENT_W, 3.206, 48, { valign: "middle" })]],
    ["BIG_NUMBER", [ph("title", "title", MX, 1.21, CONTENT_W, 2.147, 120, { valign: "bottom" }),
      ph("body", "body", MX, 3.447, CONTENT_W, 1.422, 18)]],
    ["CAPTION_ONLY", [ph("body", "body", MX, 4.626, CONTENT_W, 0.662, 18, { valign: "middle" })]],
    ["BLANK", []],
  ];
  layouts.forEach(([name, objects]) => pres.defineSlideMaster({
    title: name, background: { color: SIMPLE_LIGHT.lt1 }, objects,
    ...(name === "TITLE" || name === "BLANK" ? {} : { slideNumber: number() }),
  }));
}

async function applySimpleLight(zip) {
  // pptxgenjs writes Office's colour scheme; replace it with Simple Light so Google Slides (and
  // PowerPoint) offer the same theme colours as a deck made in Google Slides.
  const order = ["dk1", "lt1", "dk2", "lt2", "accent1", "accent2", "accent3", "accent4", "accent5", "accent6",
    "hlink", "folHlink"];
  const scheme = '<a:clrScheme name="Simple Light">' +
    order.map((k) => `<a:${k}><a:srgbClr val="${SIMPLE_LIGHT[k]}"/></a:${k}>`).join("") + "</a:clrScheme>";
  for (const name of Object.keys(zip.files).filter((k) => /^ppt\/theme\/theme\d+\.xml$/.test(k))) {
    let xml = await zip.file(name).async("string");
    xml = xml.replace(/<a:clrScheme [\s\S]*?<\/a:clrScheme>/, scheme)
      .replace(/(<a:theme [^>]*name=")[^"]*"/, '$1Simple Light"');
    zip.file(name, xml);
  }
}

function notes(slide, lines) { slide.addNotes(lines.join("\n")); }

function slideOf(pres, layout, section, titleText) {
  const s = pres.addSlide({ masterName: layout, sectionTitle: section });
  if (titleText) s.addText(titleText, { placeholder: "title" });
  return s;
}

function bullets(items, size) {
  // items: strings or [boldLead, rest]; rest may be an array of lines, each starting a new line (soft
  // break) under the lead within the same bullet. Returns the runs of a bulleted list.
  return items.flatMap((it, i) => {
    const last = i === items.length - 1;
    const sz = size ? { fontSize: size } : {};
    const base = { bullet: BULLET, paraSpaceAfter: 6, ...sz };
    if (typeof it === "string") return [{ text: it, options: { ...base, breakLine: !last } }];
    const multi = Array.isArray(it[1]), lines = multi ? it[1] : [it[1]];
    return [
      { text: it[0], options: { ...base, bold: true, color: PALETTE.title } },
      ...lines.map((line, j) => ({ text: line, options: { ...sz, ...(multi ? { softBreakBefore: true } : {}),
        ...(j === lines.length - 1 ? { breakLine: !last } : {}) } })),
    ];
  });
}

function endParagraph(runs, extra) {
  // Close a list so more paragraphs can follow it in the same text box. Paragraph spacing is read from a
  // paragraph's runs, so `extra` goes on every run of the last paragraph.
  let start = runs.length - 1;
  while (start > 0 && !runs[start - 1].options.breakLine) start -= 1;
  return runs.map((r, i) => (i < start ? r : { ...r, options: { ...r.options, ...(extra || {}),
    ...(i === runs.length - 1 ? { breakLine: true } : {}) } }));
}

function textBox(slide, runs, x, y, w, h, opts) {
  slide.addText(runs, { x, y, w, h, fontFace: FONT, fontSize: BODY, color: PALETTE.text, valign: "top",
    isTextBox: true, ...opts });
}

function sideBullets(slide, items, x, w, name) {
  // A bulleted column beside a figure on a TITLE_ONLY slide.
  textBox(slide, bullets(items).map((r) => ({ ...r, options: { ...r.options, paraSpaceAfter: 12 } })),
    x, CONTENT_Y, w, CONTENT_H, { objectName: name });
}

function tbd(pres, slide, x, y, w, h, text, name) {
  slide.addShape(pres.shapes.RECTANGLE, { x, y, w, h, fill: { color: PALETTE.fill },
    line: { color: PALETTE.rule, width: 1, dashType: "dash" }, objectName: name || "TBD box" });
  textBox(slide, [
    { text: "TBD", options: { bold: true, color: PALETTE.title, breakLine: true } },
    { text },
  ], x + 0.15, y + 0.1, w - 0.3, h - 0.2, { align: "center", valign: "middle", objectName: (name || "TBD box") + " text" });
}

function image(pres, slide, rel, x, y, w, aspect, fallback) {
  const h = w / aspect;
  if (exists(rel)) slide.addImage({ path: path.join(ROOT, rel), x, y, w, h, altText: fallback });
  else tbd(pres, slide, x, y, w, h, `${fallback} (missing: ${rel})`);
  return h;
}

function card(pres, slide, x, y, w, h, head, body, name) {
  slide.addShape(pres.shapes.RECTANGLE, { x, y, w, h, fill: { color: PALETTE.fill }, line: { color: PALETTE.fill },
    objectName: name });
  const runs = [];
  if (head) runs.push({ text: head, options: { bold: true, color: PALETTE.title, breakLine: !!body } });
  if (body) runs.push({ text: body });
  if (runs.length) textBox(slide, runs, x + 0.05, y + 0.05, w - 0.1, h - 0.1,
    { paraSpaceAfter: 4, objectName: name + " text" });
}

function slide_stat(slide, big, small, x, y, w, h, name) {
  // A large number beside its one-line meaning.
  textBox(slide, big, x, y, 1.9, h, { fontSize: 30, bold: true, color: SIMPLE_LIGHT.accent5, valign: "middle", margin: 0, objectName: name + " number" });
  textBox(slide, small, x + 2.0, y, w - 2.0, h, { fontSize: BODY, valign: "middle", margin: 0, objectName: name + " text" });
}

function arrow(pres, slide, x, y, w, name) {
  slide.addShape(pres.shapes.RIGHT_ARROW, { x, y, w, h: 0.3, fill: { color: PALETTE.rule },
    line: { color: PALETTE.rule }, objectName: name });
}

// ---------------------------------------------------------------------------------------------
async function main() {
  const pres = new pptxgen();
  pres.layout = "LAYOUT_16x9";   // 10 x 5.625 in, Google Slides' default page size
  pres.theme = { headFontFace: FONT, bodyFontFace: FONT };
  pres.title = "Correcting gridded soil-moisture drydowns toward in situ probes";
  pres.subject = "MLGEO final project talk";
  defineLayouts(pres);
  const spread = readSpread();
  const cvSkill = readCvSkill();
  const curves = readCurves();
  const test = readTest();

  // Title ---------------------------------------------------------------------------------------
  const S0 = "Title";
  pres.addSection({ title: S0 });
  let s = pres.addSlide({ masterName: "TITLE", sectionTitle: S0 });
  s.addText([{ text: "Correcting gridded soil-moisture drydowns toward in situ probes in regions without probes",
    options: { fontSize: 36 } }], { placeholder: "title" });
  s.addText([
    { text: "Megan Frisella · Benjamin Buchovecky", options: { fontSize: 18, breakLine: true } },
    { text: "MLGEO final project · University of Washington", options: { fontSize: 18 } },
  ], { placeholder: "body" });
  notes(s, ["Talk plan: puzzle 1.5 min, data and approach 3, results 5.5, meaning 2, landing 2."]);

  // Act 1 ---------------------------------------------------------------------------------------
  const S1 = "Act 1: The puzzle";
  pres.addSection({ title: S1 });
  s = slideOf(pres, "TITLE_AND_TWO_COLUMNS", S1,
    "How fast soil dries after rain controls evaporation, drought onset and the water left for plants");
  s.addText([
    { text: "Why it matters", options: { fontSize: 14, bold: true, color: PALETTE.title, breakLine: true, paraSpaceAfter: 4 } },
    ...endParagraph(bullets([
      "Sets how much rain returns to the air",
      "Sets how soon plants run short of water",
      "Drought and crop models read gridded maps, not probes",
    ], 14), { paraSpaceAfter: 14 }),
    { text: "Two numbers describe a drydown", options: { fontSize: 14, bold: true, color: PALETTE.title, breakLine: true, paraSpaceAfter: 4 } },
    ...bullets([
      ["τ, drydown timescale: ", "how many days the drying takes. Small τ drops fast (c, d)."],
      ["q, shape: ", "how sharply drying slows as the soil dries. q > 1 slows early and leaves a long tail; q < 1 keeps drying fast until it nears the dry limit (a, b)."],
    ], 14),
  ], { placeholder: "body" });
  const fh = 3.75, fw = fh * 1613 / 1555;
  image(pres, s, FIG.araki, W - MX - fw, CONTENT_Y - 0.06, fw, 1613 / 1555,
    "Araki et al. (2025) Fig. 1: drying rate and drydown curves for q < 1, q = 1 and q > 1 (a, b) and for small to large tau (c, d)");
  textBox(s, "Figure: Araki et al. (2025), GRL, Fig. 1, doi:10.1029/2024GL111403 (CC BY-NC-ND)",
    MX, 5.1, 8.8, 0.3, { fontSize: 10, valign: "middle", objectName: "Figure source" });
  notes(s, [
    "Why soil moisture: after rain, the water in the top of the soil drains, evaporates or feeds plants. How fast it dries decides how much water returns to the atmosphere and how soon drought stress begins, and drought and crop models read gridded maps, not probes.",
    "Two numbers describe a drydown (Araki et al. 2025, Fig. 1). Bottom row: the drydown timescale, tau, is how many days the drying takes; small tau means a fast drop toward the dry limit, large tau a slow one.",
    "Top row: the shape, q, is how sharply drying slows as the soil dries. q = 1 is the classic exponential. With q > 1 drying slows early and the curve keeps a long tail; with q < 1 it keeps drying fast until it nears the dry limit.",
    "Both come back in the results: the products' drydown timescale and shape, compared with the probes.",
  ]);

  s = slideOf(pres, "TITLE_AND_BODY", S1, "Can a model learn how the ground actually dries, and apply it where no probe exists?");
  s.addText([
    ...endParagraph(bullets([
      ["RQ1  ", "Do the products dry differently from co-located probes over the same windows?"],
      ["RQ2  ", "Can a model correct the product's drydown in regions held out from training?"],
      ["RQ3  ", "Do rain, evaporative demand, vegetation, soil and aridity add skill beyond the product's own trajectory?"],
    ]), { paraSpaceAfter: 18 }),
    { text: "Gridded maps are checked on their values, rarely on how they dry: ", options: { italic: true } },
    { text: "SMAP L4 surface dries 1.4× faster than probes at the start of a drydown", options: { italic: true, bold: true, color: PALETTE.title } },
    { text: " (Sinha et al. 2024)", options: { italic: true } },
  ], { placeholder: "body" });
  notes(s, [
    "The puzzle: gridded maps are validated mostly with whole-series statistics. L4 surface dries 1.4 times faster than probes at the start of a drydown (Sinha et al. 2024), who corrected it with two exponential parameters and no covariates. Nobody has compared NLDAS-2 Noah or the L4 root zone with probes at the event scale.",
    "The tension: probes are true but sparse; products are everywhere but dry with the wrong shape.",
    "Literature in one line: satellites and L4 dry faster than probes after rain, but land models err in both directions.",
    "Our step beyond Sinha et al.: the whole trajectory, covariates, and held-out regions. ML for soil moisture is trained on the state, never on a drydown target.",
  ]);

  // Act 2 ---------------------------------------------------------------------------------------
  const S2 = "Act 2: Data and approach";
  pres.addSection({ title: S2 });
  s = slideOf(pres, "TITLE_ONLY", S2, "Each sample is one drydown window at one station, and whole regions are held out");
  const mapW = 5.5;
  const hMap = image(pres, s, FIG.stations, MX, CONTENT_Y, mapW, 1.667, "Station map: CV folds, test regions, buffer stations");
  textBox(s, [
    { text: "1,210 ISMN stations · 2015–2025", options: { breakLine: true } },
    { text: "We compare shape, not wetness", options: { italic: true, color: PALETTE.title } },
  ], MX, CONTENT_Y + hMap + 0.05, mapW, 0.55, { objectName: "Sample facts" });
  textBox(s, bullets([
    ["Inputs: ", "product s(t), CHIRPS rain, gridMET reference ET, vegetation, soil, aridity"],
    ["Target: ", "the probe's Δs(t) = s(t) − s(0), each series in its own normalized units"],
    ["Split: ", "974 CV stations in 300 km blocks; 219 test stations in three held-out regions"],
  ]).map((r) => ({ ...r, options: { ...r.options, paraSpaceAfter: 10 } })),
  MX + mapW + 0.2, CONTENT_Y, CONTENT_W - mapW - 0.2, CONTENT_H, { objectName: "Sample bullets" });
  notes(s, [
    "ISMN probes at 1,210 CONUS stations, 2015–2025. L4 at 9 km (surface 0–5 cm, root zone 0–100 cm); NLDAS-2 Noah at 0.125° (0–10 cm). Covariates: CHIRPS rain, gridMET reference ET, MODIS vegetation, GLDAS soil texture, TerraClimate aridity.",
    "Each series is scaled by its own 1st and 99th percentiles, s = (θ − p1)/(p99 − p1), and the target is the change from day 0, so it is dimensionless. Say aloud: we compare shape, not wetness.",
    "The out-of-domain axis is space: new places, in climates the training regions also contain. Test regions: Southwest (AZ, NM) 112 stations, Southeast (AL, GA, FL, SC) 50, North (MT, ND, SD, MN) 57; 17 buffer stations within 50 km of a test station are unused.",
    "Each product cell carries equal weight. No coordinates, IDs or probe statistics are inputs.",
  ]);

  s = slideOf(pres, "TITLE_ONLY", S2,
    "Two references, a global rescale and three learned models predict the same Δs(t) and are scored the same way");
  card(pres, s, MX, CONTENT_Y + 0.6, 2.0, 1.6, "CHIRPS rain windows",
    "start after ≥\u00A010\u00A0mm; end before the next ≥\u00A02\u00A0mm day", "Windows card");
  arrow(pres, s, MX + 2.07, CONTENT_Y + 1.25, 0.36, "Arrow 1");
  const groups = [
    ["References", "uncorrected product · pooled climatology"],
    ["Simple correction", "global rescale"],
    ["Learned", "boosting · parametric MLP (drying law) · forward LSTM"],
  ];
  groups.forEach(([h, b], i) => card(pres, s, MX + 2.5, CONTENT_Y + i * 0.97, 3.0, 0.87, h, b, `Model group ${i + 1}`));
  arrow(pres, s, MX + 5.57, CONTENT_Y + 1.25, 0.36, "Arrow 2");
  card(pres, s, MX + 6.0, CONTENT_Y + 0.6, CONTENT_W - 6.0, 1.6, "Skill score",
    "1 − RMSE_model / RMSE_ref on the Δs(t) trajectory, each product cell weighted equally", "Skill card");
  textBox(s, "Second metric: drydown-timescale error, from an exponential fit on windows where the probe's fit has R²\u00A0≥\u00A00.7",
    MX, CONTENT_Y + 3.05, CONTENT_W, 0.6, { objectName: "Second metric" });
  notes(s, [
    "Classic ML is gradient boosting; boosting without covariates is the RQ3 ablation. Deep learning is a forward LSTM with boosting's window-level inputs plus the product's daily s(t) and Δs(t); rain and reference ET enter every model only as window totals.",
    "The physics-constrained model: an MLP predicts s0, k_s, q and s* for each window, and the drying law ds/dt = −k_s (s/s*)^q draws the curve; its loss is on Δs(t), so the parameters need no labels (labelled curve: backup).",
    "Exponential drydown model from Shellito et al. 2016 and McColl et al. 2017; the R² ≥ 0.7 cutoff follows McColl et al. 2017 and Sinha et al. 2024.",
    "CHIRPS is only partly independent of the products: it times rain from satellite infrared, but its totals can share gauge reports with the CPC analyses behind both products.",
    "Methods tried and dropped (persistence, rescale with a term in t, exponential filter, two-stage parametric, bidirectional LSTM, per-station references) are in report Appendix A.",
  ]);

  // Act 3 ---------------------------------------------------------------------------------------
  const S3 = "Act 3: Results";
  pres.addSection({ title: S3 });
  s = slideOf(pres, "TITLE_AND_BODY", S3, "Every product's drydown timescale is 3–5 days shorter than its probe's");
  s.addText([
    ...endParagraph(bullets([
      ["NLDAS-2 Noah surface: ", "3.3 days shorter (95% CI 2.8–3.8), at 89% of stations"],
      ["SMAP L4 surface: ", "4.6 days shorter (95% CI 4.2–5.1), at 93% of stations"],
      ["SMAP L4 root zone: ", "3.2 days shorter (95% CI 2.4–4.2), at 64% of stations"],
    ]), { paraSpaceAfter: 18 }),
    ...bullets([
      "The shortfall holds however the windows are chosen; the day-4 drop and q do not",
      "The difference varies more within stations than between them, so a correction needs each window's inputs",
    ]),
  ], { placeholder: "body" });
  notes(s, [
    "On the CHIRPS windows, the product's drydown timescale is shorter by 3.3, 4.6 and 3.2 days (NLDAS, L4 surface, L4 root zone), and shorter at 89%, 93% and 64% of stations.",
    "Its decline starts faster, and from day 3 its drying rate matches the probe's.",
    "Window selection flips the day-4 drop and q differences, but not this shortfall (report Appendix B).",
    "Matches Sinha et al. (2024) for L4 surface, and extends it to Noah and the root zone.",
    "The product − probe difference spreads 1.4–1.7 times more within stations than between them, and fixed per-site offsets explain only 23%, 48% and 29% of the squared Δs error (bar charts in backup).",
  ]);

  s = slideOf(pres, "TITLE_ONLY", S3, "L4's shortfall grows with aridity, and q is seasonal in both series");
  const rqW = 7.8;
  const h6c = image(pres, s, FIG.rq1, (W - rqW) / 2, CONTENT_Y - 0.06, rqW, 2.333,
    "Probe and product drydown timescale by aridity class; q by season");
  textBox(s, [
    { text: "The probe's timescale lengthens toward arid classes and L4's does not; NLDAS follows the probe", options: { breakLine: true } },
    { text: "High winter q: drying falls fast, then levels off" },
  ], MX, CONTENT_Y - 0.06 + h6c + 0.06, CONTENT_W - 0.7, 0.6, { align: "center", objectName: "Aridity takeaway" });
  notes(s, [
    "Open markers and dashed lines are the probe; filled markers and solid lines the product; bars are 95% cell-bootstrap intervals.",
    "The probe's drydown timescale is longer in drier classes (surface 11.3–12.6 vs 9.8–10.3 days; root zone 22–31 vs 18 days); L4's is not, so L4's shortfall grows (p < 0.001).",
    "NLDAS lengthens with the probe, and its shortfall stays at 2.8–4.4 days (p = 0.42).",
    "q is 7–12 in winter and 1.4–2.6 in summer in both series. q = 1 is an exponential decline; a larger q means the soil loses water quickly at first and then levels off, so winter drydowns drop fast and stall. The product's q is usually slightly above the probe's; the gap is large only for L4 surface in winter (4.6).",
    "Caveat: aridity, region and network are confounded (every eastern station is humid, and so are many western mountain SNOTEL sites). Shape language only: no 'wetter' or 'drier' soil.",
  ]);

  const mainW = 6.0, sideX = MX + mainW + 0.25, sideW = CONTENT_W - mainW - 0.25;
  s = slideOf(pres, "TITLE_ONLY", S3, "In held-out regions, boosting and the LSTM beat both references and the global rescale for every product (RQ2)");
  if (test) {
    barChart(pres, s, CV_MODELS.map(([, l]) => l), test.map((ds) => ds.pooled.map((v) => +v.value.toFixed(2))),
      MX, CONTENT_Y, mainW, CONTENT_H, { title: "Held-out regions, pooled: skill against the uncorrected product",
        valAxisTitle: "skill", dataLabelFormatCode: "0.00", valAxisLabelFormatCode: "0.0", objectName: "Test skill chart" });
  } else {
    tbd(pres, s, MX, CONTENT_Y, mainW, CONTENT_H, `Test skill chart (missing: ${TEST_RUNS.map((d) => d + "/metrics.csv").join(", ")})`);
  }
  sideBullets(s, [
    ["Against the product:", ["NLDAS 0.13–0.14", "L4 surface 0.31–0.33", "L4 root zone 0.20"]],
    ["A rescale is not enough: ", "the learned models add 0.06–0.11 more"],
    ["Drydown timescale: ", "moved toward the probe's, not onto it"],
    ["Cross-validation agrees ", "(backup)"],
  ], sideX, sideW, "Test-region bullets");
  notes(s, [
    "Scored after every choice was frozen: the final models, refit on all 974 development stations, predicting 114, 118 and 88 test cells (6,817, 6,124 and 3,513 windows). Skill = 1 − RMSE_model / RMSE_product of the probe's Δs(t), each cell weighted equally.",
    "Say plainly: the test regions were scored twice. The first final LSTM also read daily rain and reference ET, which boosting does not see; we re-tuned it on boosting's inputs so the two compare fairly, and the other models' predictions are identical in both passes (report Appendix A).",
    "Pooled over the three regions (intervals resample 31, 32 and 26 blocks of 300 km): boosting 0.135 [0.086, 0.183], 0.310 [0.241, 0.371], 0.200 [0.123, 0.298]; LSTM 0.142 [0.093, 0.194], 0.330 [0.267, 0.384], 0.201 [0.131, 0.294] (NLDAS, L4 surface, L4 root zone).",
    "Against the pooled climatology they also win (0.15–0.19). The LSTM is clearly ahead of boosting only on L4 surface (0.028); for NLDAS and the root zone they tie. The physics-constrained model beats the rescale for L4 surface and the root zone, not NLDAS.",
    "The product leaves most to correct on L4 surface, where even the pooled climatology beats it; for NLDAS and the root zone the climatology's intervals span zero.",
    "Drydown timescale (valid fits): product 3.1, 3.5, 2.5 days too short; boosting 0.7, 2.2, 2.1 too short; LSTM 2.1 too long, 0.1 and 1.6 too short. The physics-constrained model is 12.9 and 10.1 days too slow on NLDAS and the root zone.",
    "Cross-validation on the development stations gives the same ranking (backup); skill by region, climate and season is on the next slide.",
  ]);

  s = slideOf(pres, "TITLE_ONLY", S3, "The correction fails in arid NLDAS cells and helps little in the humid root zone and in winter");
  const grpH = CONTENT_H + 0.1, grpW = grpH * 1625 / 1100;
  image(pres, s, FIG.testGroups, MX, CONTENT_Y - 0.06, grpW, 1625 / 1100,
    "Test skill of boosting and the LSTM by region, aridity class and season, per product, with 300 km block intervals");
  sideBullets(s, [
    ["Arid NLDAS cells: ", "the product already dries too slowly, and the learned models slow it further"],
    ["Humid root zone: ", "the product's timescale is already near the probe's; covariates give the only gain"],
    ["For a user: ", "expect no correction in arid climates, and a small one in the humid root zone and winter"],
  ], MX + grpW + 0.25, CONTENT_W - grpW - 0.25, "Failure bullets");
  notes(s, [
    "Report Figure 3: boosting (blue) and the LSTM (orange) in the held-out regions, pooled and by region, aridity class and season; bars are 300 km-block intervals, so rough for a single region (8–13 blocks).",
    "Trends: the North is corrected best for NLDAS and the root zone; L4 surface is corrected everywhere, least in the Southeast and in winter. NLDAS skill falls from humid to semi-arid and turns negative in the arid class; the root zone is small in the humid class and winter and largest in the semi-arid class.",
    "Arid NLDAS cells (11, all in the Southwest): boosting −0.06, LSTM −0.05. Here the product's drydown timescale is 2.4 days too long rather than too short, and boosting and the LSTM push it to 4.8 and 5.4, consistent with applying a correction learned where the product dries too fast. Arid stations are rare in training (30 of 974).",
    "Root-zone Southeast: the product's timescale is within 0.3 days of the probe's and the pooled curve is 62 days too slow, so the global rescale and the climatology make it worse. Without covariates boosting and the LSTM are worse than the product too; with them, +0.06 and +0.07.",
    "Same places were weakest in cross-validation.",
  ]);

  // Act 4 ---------------------------------------------------------------------------------------
  const S4 = "Act 4: What it means";
  pres.addSection({ title: S4 });
  s = slideOf(pres, "TITLE_ONLY", S4, "Covariates add 0.04–0.06 in skill in the held-out regions, for every product (RQ3)");
  if (test) {
    barChart(pres, s, ["Boosting", "LSTM"], test.map((ds) => ds.covariates.map((v) => +v.value.toFixed(3))),
      MX, CONTENT_Y, mainW, CONTENT_H, { title: "Skill against the same model without covariates (held-out, pooled)",
        valAxisTitle: "skill", dataLabelFormatCode: "0.000", valAxisLabelFormatCode: "0.00", valAxisMinVal: 0, objectName: "RQ3 chart" });
  } else {
    tbd(pres, s, MX, CONTENT_Y, mainW, CONTENT_H, "Covariate gain in the test regions");
  }
  sideBullets(s, [
    ["Uneven by region: ", "largest in the root-zone Southeast, slightly negative in the root-zone Southwest"],
    ["Reference ET ", "matters for every model and product"],
    ["Rain before the window ", "matters most on L4 surface; rain inside it hardly at all"],
    ["Aridity with vegetation ", "matters most in the root zone, more than either alone"],
  ], sideX, sideW, "RQ3 bullets");
  notes(s, [
    "RQ3 on the held-out test regions with the final models: each model against the same model, tuned the same way, without covariates; pooled over the three regions with 300 km-block intervals.",
    "Boosting +0.043 [0.019, 0.062], +0.049 [0.022, 0.070], +0.044 [0.010, 0.080]; LSTM +0.035 [0.011, 0.056], +0.056 [0.025, 0.080], +0.041 [−0.003, 0.090] (NLDAS, L4 surface, L4 root zone). Every block interval is above zero except the LSTM's in the root zone.",
    "By region: largest in the root-zone Southeast (+0.11 boosting, +0.14 LSTM), where both models without covariates are worse than the product; slightly negative in the root-zone Southwest (−0.01 boosting, −0.03 LSTM).",
    "Permutation importance = relative rise in RMSE when one group of window-level inputs is shuffled across the test windows (3 repeats); every covariate is window-level, but the LSTM's daily product series are not shuffled. Aridity and vegetation are also shuffled together, because they correlate between stations (Spearman about 0.5).",
    "Importance (RMSE rise when shuffled): reference ET 2–5% for every model; rain before the window 3.5–5.4% on L4 surface; aridity with vegetation 5.3–5.9% in the root zone. The LSTM relies on the product's own trajectory far more than boosting does (5.1–9.7%), most in the root zone. Full table: report Table 4.",
  ]);

  s = slideOf(pres, "TITLE_AND_BODY", S4,
    "The correction fixes drydown shape, not absolute soil moisture, and treats a point as its cell");
  s.addText(bullets([
    ["Normalized units: ", "each series is scaled to its own range; recovering m³ m⁻³ needs a model of each site's range"],
    ["A point stands in for a cell: ", "with one or two probes per cell, part of the difference is spatial sampling error, not product error (Miralles et al. 2010)"],
    ["Likely question, how are windows chosen without a probe? ", "From CHIRPS rain, so neither series picks them (backup: window regimes)"],
  ]).map((r) => ({ ...r, options: { ...r.options, paraSpaceAfter: 14 } })), { placeholder: "body" });
  notes(s, [
    "Answer to the window question: of the four regimes tested (probe-guided, product-guided, CHIRPS rain, own rain), CHIRPS training had the smallest worst-case shortfall on the three probe-free validation sets.",
    "Where the product's forcing and CHIRPS disagree, it still improves on the product when the product shows no drydown after rain. Numbers from development runs with fixed settings (report Appendix B).",
  ]);

  // Act 5 ---------------------------------------------------------------------------------------
  const S5 = "Act 5: Landing";
  pres.addSection({ title: S5 });
  s = slideOf(pres, "TITLE_ONLY", S5, "Probe-trained corrections carry drydown shape to new regions, except arid ones");
  const landW = 5.0, rx = MX + landW + 0.25, rw = CONTENT_W - landW - 0.25;
  [["3–5 days", "shorter drydown timescale in the products than in the probes"],
   ["13–33%", "lower trajectory error in held-out regions, with boosting or the LSTM"],
   ["+0.04–0.06", "skill from rain, reference ET, vegetation, soil and aridity covariates"]].forEach(([big, small], i) => {
    const y = CONTENT_Y + i * 1.05;
    slide_stat(s, big, small, MX, y, landW, 0.95, `Landing stat ${i + 1}`);
  });
  sideBullets(s, [
    ["Who could use it: ", "drought monitoring and land-model developers"],
    ["Where not to trust it: ", "arid climates, winter and snowmelt, irrigated cropland, climates outside training, other product versions, absolute soil moisture"],
    ["Open question: ", "where would you trust a corrected drydown map?"],
  ], rx, rw, "Landing bullets");
  textBox(s, [{ text: "AI use: ", options: { bold: true } }, { text: "TBD (one sentence)" }],
    MX, CONTENT_Y + 3.35, landW, 0.35, { fontSize: 12, objectName: "AI disclosure" });
  notes(s, ["AI disclosure draft: 'We used Claude Code and Codex to draft code, literature notes and this deck; we checked every number against the result tables and the citations against full texts.' To be confirmed by the team."]);

  // Backup --------------------------------------------------------------------------------------
  const SB = "Backup";
  pres.addSection({ title: SB });
  s = slideOf(pres, "TITLE_ONLY", SB, "The physics-constrained model predicts four drying-law parameters; the law draws the curve");
  const lawW = 8.6;
  image(pres, s, FIG.drydownLaw, (W - lawW) / 2, CONTENT_Y - 0.06, lawW, 2.315, "Drying-law curve with labelled parameters");
  notes(s, [
    "The model predicts s0, k_s, q and s* for each window; the wilting point is fixed at s = 0.",
    "The drying law turns them into a curve, and the curve's Δs(t) is what we score.",
    "The rate is k_s at s = s* and scales as (s/s*)^q, so a larger q means a steeper start and a flatter tail.",
    "Do not call k_s the maximum rate: above s* this law dries faster than k_s.",
    "The MLP's loss is squared error on Δs(t) through the closed form, so the parameters are latent and need no labels. A two-stage version needs a valid probe fit as a label, which about 40% of windows lack, and was not better (Appendix A).",
  ]);

  s = slideOf(pres, "TITLE_ONLY", SB, "Drydown timescales vary more within stations than between them");
  if (spread) {
    const labels = DATASETS.map((d) => d.label.replace("SMAP ", "").replace("-2 Noah", ""));
    const panels = [["probe", "Probe drydown timescale"], ["difference", "Product − probe difference"]];
    const chartW = (CONTENT_W - 0.25) / 2;
    panels.forEach(([key, title], i) => {
      s.addChart(pres.charts.BAR, [
        { name: "Within stations", labels, values: spread[key].map((v) => +v.within.toFixed(1)) },
        { name: "Between stations", labels, values: spread[key].map((v) => +v.between.toFixed(1)) },
      ], {
        x: MX + i * (chartW + 0.25), y: CONTENT_Y, w: chartW, h: 2.95, barDir: "col", barGrouping: "clustered",
        barGapWidthPct: 60, chartColors: [SIMPLE_LIGHT.dk2, PALETTE.rule], showTitle: true, title, titleFontSize: 14,
        titleColor: PALETTE.title, titleFontFace: "+mn-lt", showValue: true, dataLabelPosition: "outEnd",
        dataLabelFormatCode: "0.0", dataLabelFontSize: 11, dataLabelColor: PALETTE.text, dataLabelFontFace: "+mn-lt",
        showLegend: true, legendPos: "b", legendFontSize: 11, legendColor: PALETTE.text, legendFontFace: "+mn-lt",
        catAxisLabelFontSize: 11, catAxisLabelColor: PALETTE.text, catAxisLabelFontFace: "+mn-lt",
        valAxisLabelFontSize: 11, valAxisLabelColor: PALETTE.text, valAxisLabelFontFace: "+mn-lt",
        valAxisTitle: "days", showValAxisTitle: true, valAxisTitleFontSize: 11, valAxisTitleColor: PALETTE.text,
        valGridLine: { color: "E5E5E5", size: 0.75 }, catGridLine: { style: "none" },
        objectName: `Spread chart ${key}`,
      });
    });
  } else {
    tbd(pres, s, MX, CONTENT_Y, CONTENT_W, 2.95, `Within- vs between-station spread chart (missing: ${SPREAD_TABLE})`);
  }
  textBox(s, "Fixed per-site offsets explain only 23%, 48% and 29% of the product's squared Δs error, so a correction needs inputs specific to each window",
    MX, CONTENT_Y + 3.1, CONTENT_W, 0.6, { objectName: "Offset line" });
  notes(s, [
    "Bars: within stations = median over stations of each station's spread; between stations = spread of station medians (interquartile ranges, stations with at least 5 windows).",
    "A single station's probe timescales spread over 13.0, 11.7 and 24.8 days, against 8.6, 8.0 and 16.6 days between station medians.",
    "The product − probe difference spreads 1.4–1.7 times more within stations than between them; the day-4 drop, which needs no fit, shows the same ordering, so this is not just fit noise.",
    "So a correction needs window-level inputs (the product's trajectory and the rain), not only a per-site offset.",
  ]);

  s = slideOf(pres, "TITLE_ONLY", SB, "Tuning took minutes for boosting and the MLP and hours for the LSTM; a refit takes seconds to minutes");
  {
    const head = (text) => ({ text, options: { bold: true, color: PALETTE.title, fill: { color: PALETTE.fill } } });
    const rows = [
      [head("Model"), head("Hardware (Klone)"), head("Final search (min): NLDAS / L4 surface / L4 root zone"), head("Refit / predict (s), all products")],
      ...COMPUTE.map(([m, hw, mins, refit]) => [m, hw, mins.join(" / "), refit]),
    ];
    s.addTable(rows, { x: MX, y: CONTENT_Y, w: mainW, colW: [1.3, 1.4, 1.9, 1.4], fontFace: FONT, fontSize: 12,
      color: PALETTE.text, border: { type: "solid", pt: 0.75, color: PALETTE.rule }, valign: "middle",
      margin: 0.06, objectName: "Cost table" });
    textBox(s, "Refit: the chosen setting on all development stations. Predict: all 16,454 test windows. Both on one CPU thread, except the LSTM's refit, on one RTX 6000",
      MX, CONTENT_Y + 2.15, mainW, 0.6, { fontSize: 11, objectName: "Cost table note" });
  }
  sideBullets(s, [
    ["Parallel: ", "every setting and inner fold of a grid search ran in its own single-threaded process"],
    ["GPUs: ", "16 LSTM fits at once on four RTX 6000s"],
    ["Scale: ", "a decade of windows at every 9\u00A0km CONUS cell takes minutes to predict"],
  ], sideX, sideW, "Cost bullets");
  notes(s, [
    "Final searches (report §4.5, Table C1): the three products were tuned at once. Boosting and the MLP shared one 40-core Klone CPU node, 13 cores per product (4 worker processes per model); the LSTMs ran on four RTX 6000 GPUs, 6, 6 and 4 fits at once, 4.2 h in all.",
    "Refit and predict on Klone (output/benchmarks/final_models/times.csv): boosting and the MLP on one Xeon Gold 6230 thread; the LSTM's refit on one RTX 6000 and its prediction on the same node's CPU. The MLP's 801 s is almost all L4 surface, at batch size 4 (765 s).",
    "GPU benchmark (docs/compute_table.md, measured with the first LSTM's 50 daily inputs): an RTX 6000 runs one LSTM step 9–44 times faster than a Klone CPU core, with the same results.",
    "Scale: roughly 10^5 cells at 9 km and about 36 windows per cell per decade, a few million windows. Probe truth for training, not compute, is the limit.",
  ]);

  s = slideOf(pres, "TITLE_ONLY", SB, "At the chosen epoch counts, held-out loss is level or still falling: little overfitting");
  if (curves) {
    const gap = 0.15, cw = (CONTENT_W - 2 * gap) / 3, ch = 1.6;
    DATASETS.forEach((d, i) => {
      const all = curves[i].flatMap((c) => [...c.train, ...c.valid]);
      const lo = Math.floor(Math.min(...all) * 1000 - 0.5) / 1000, hi = Math.ceil(Math.max(...all) * 1000 + 0.5) / 1000;
      CURVE_MODELS.forEach(([, name], j) => {
        const c = curves[i][j];
        const last = c.epochs[c.epochs.length - 1];
        // Scatter with lines and no markers: a numeric epoch axis (a line chart's 80 categories wrap their labels).
        s.addChart(pres.charts.SCATTER, [
          { name: "Epoch", values: c.epochs },
          { name: "Training loss", values: c.train.map((v) => +v.toFixed(5)) },
          { name: "Held-out loss", values: c.valid.map((v) => +v.toFixed(5)) },
        ], {
          x: MX + i * (cw + gap), y: CONTENT_Y + j * (ch + 0.05), w: cw, h: ch,
          chartColors: [PALETTE.rule, SIMPLE_LIGHT.accent5], lineSize: 1.5, lineDataSymbol: "none",
          showTitle: true, title: `${d.label.replace("SMAP ", "").replace("-2 Noah", "")}: ${name}`, titleFontSize: 11,
          titleColor: PALETTE.title, titleFontFace: "+mn-lt", showLegend: false,
          catAxisLabelFontSize: 10, catAxisLabelColor: PALETTE.text, catAxisLabelFontFace: "+mn-lt",
          catAxisMinVal: 0, catAxisMaxVal: last, catAxisMajorUnit: last / 4, catAxisLabelFormatCode: "0",
          valAxisLabelFontSize: 10, valAxisLabelColor: PALETTE.text, valAxisLabelFontFace: "+mn-lt",
          valAxisMinVal: lo, valAxisMaxVal: hi, valAxisLabelFormatCode: "0.000", valAxisMajorUnit: +((hi - lo) / 2).toFixed(4),
          valGridLine: { color: "E5E5E5", size: 0.75 }, catGridLine: { style: "none" },
          objectName: `Learning curve ${d.key} ${name}`,
        });
      });
    });
    textBox(s, [{ text: "Grey: ", options: { bold: true, color: PALETTE.title } }, { text: "training loss; " },
      { text: "teal: ", options: { bold: true, color: SIMPLE_LIGHT.accent5 } },
      { text: "held-out loss, mean over the 5 CV folds (squared Δs error, comparable within a product only)" }],
      MX, CONTENT_Y + 2 * ch + 0.15, CONTENT_W, 0.35, { fontSize: 11, objectName: "Learning curve key" });
  } else {
    tbd(pres, s, MX, CONTENT_Y, CONTENT_W, CONTENT_H, "Learning curves (missing: learning_curves.csv in the final run dirs)");
  }
  notes(s, [
    "Each neural model's final setting trained on each of the 5 CV folds, with training and held-out loss logged after every epoch (scripts/evaluate/learning_curves.py; report Figure 5 adds the fold range).",
    "Lowest point of the fold-mean held-out curve: LSTM epoch 36 of 40, 3 of 20 and 6 of 10; MLP epoch 44, 12 and 55 of 80 (NLDAS, L4 surface, L4 root zone).",
    "At the last epoch each fold's held-out loss is on average within 0.4% (NLDAS) and 5.3% (L4) of its lowest for the LSTM, and within 1.4% for the MLP except on NLDAS surface (5.3%).",
    "The L4 LSTMs and the surface MLPs are flat and noisy after the first epochs, so their epoch count matters little.",
  ]);

  s = slideOf(pres, "TITLE_ONLY", SB, "Cross-validation on the development stations agrees with the test regions");
  if (cvSkill) {
    barChart(pres, s, CV_MODELS.map(([, l]) => l), cvSkill.map((ds) => ds.map((v) => +v.value.toFixed(2))),
      MX, CONTENT_Y, mainW, CONTENT_H, { title: "Spatial CV: skill against the uncorrected product", valAxisTitle: "skill",
        dataLabelFormatCode: "0.00", valAxisLabelFormatCode: "0.0", objectName: "CV skill chart" });
  } else {
    tbd(pres, s, MX, CONTENT_Y, mainW, CONTENT_H, `CV skill chart (missing: ${CV_RUNS.map((d) => d + "/metrics.csv").join(", ")})`);
  }
  sideBullets(s, [
    ["Same ranking as the test regions: ", "boosting and the LSTM above the global rescale for every product"],
    ["Every fold agrees: ", "both beat the product in all five folds"],
    ["Gains are largest in the first days after rain; ", "they fade over weeks except on L4 surface"],
    ["CV LSTM: ", "the first version, which also read daily rain and reference ET"],
  ], sideX, sideW, "CV bullets");
  notes(s, [
    "Spatial cross-validation on the 974 development stations: each cell is scored by models trained without its 300 km block, over 604, 626 and 507 cells. Skill = 1 − RMSE_model / RMSE_product of the probe's Δs(t), cell-equal; intervals resample the 300 km blocks.",
    "Boosting 0.119 [0.096, 0.148], 0.379 [0.321, 0.424], 0.160 [0.104, 0.210]; LSTM 0.131 [0.107, 0.162], 0.399 [0.342, 0.441], 0.158 [0.100, 0.206] (NLDAS, L4 surface, L4 root zone).",
    "Fold skill 0.09–0.17, 0.33–0.42, 0.09–0.22. By day since rain the gain is largest on days 1–4 (NLDAS 0.14–0.17, root zone 0.15–0.19) and falls to 0.03–0.09 by days 25–29; L4 surface stays above 0.2.",
    "The CV LSTM is the first LSTM, which also read daily rain and reference ET; the re-tuned LSTM has no CV runs. Boosting's test skill is at or above CV for NLDAS and the root zone and lower for L4 surface (0.31 vs 0.38). The test regions are other places and climates, so this describes the two station sets, not a cost of distance.",
  ]);

  [["Gradient boosting corrects each window from the product's trajectory and covariates", FIG.boosting, 1.293, "Boosting diagram"],
   ["The end-to-end model predicts drying-law parameters and is trained on Δs(t) directly", FIG.endToEnd, 1.186, "End-to-end parametric diagram"],
   ["The forward LSTM reads the window day by day, never seeing where it ends", FIG.lstm, 1.211, "LSTM diagram"]]
    .forEach(([title, fig, aspect, alt]) => {
      s = slideOf(pres, "TITLE_ONLY", SB, title);
      const hh = 3.8, ww = hh * aspect;
      image(pres, s, fig, (W - ww) / 2, CONTENT_Y - 0.06, ww, aspect, alt);
    });
  s = slideOf(pres, "TITLE_AND_BODY", SB, "TBD: further backup material");
  s.addText(bullets([
    "Window-regime comparison (report Appendix B, Tables B2–B3)",
    "Hyperparameter grids and chosen values",
    "Methods tried and not reported (Appendix A)",
  ]), { placeholder: "body" });

  // pptxgenjs writes folder entries into the ZIP, which some cloud services (Google Slides import,
  // co-editing) fail to open; rewrite the package without them, with the Simple Light colours.
  const zip = await JSZip.loadAsync(await pres.write({ outputType: "nodebuffer" }));
  await applySimpleLight(zip);   // first: rewriting a file makes JSZip add its parent folder entries
  // Delete only the folder entries themselves: zip.remove(folder) would also delete their contents.
  Object.keys(zip.files).filter((k) => zip.files[k].dir).forEach((k) => { delete zip.files[k]; });
  const buf = await zip.generateAsync({ type: "nodebuffer", compression: "DEFLATE" });
  fs.mkdirSync(path.dirname(OUT), { recursive: true });
  fs.writeFileSync(OUT, buf);
  console.log(OUT);
}

main().catch((e) => { console.error(e); process.exit(1); });
