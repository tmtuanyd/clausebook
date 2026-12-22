/**
 * Copy what the web app shares with the API or takes from pdf.js.
 *
 * data/ is the single source of the contracts, the recorded answers and the eval
 * results. The copies are git-ignored. Bundling them means that the prepared
 * answers work even while the API is asleep or down.
 */
import { cp, mkdir, readdir } from "node:fs/promises";
import path from "node:path";
import { fileURLToPath } from "node:url";

const web = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const data = path.resolve(web, "../data");
const contracts = path.join(web, "public/contracts");
const generated = path.join(web, "src/generated/data");
const pdfjs = path.join(web, "public/pdfjs");

await Promise.all([contracts, generated, pdfjs].map((folder) => mkdir(folder, { recursive: true })));

const files = await readdir(path.join(data, "contracts"));
await Promise.all([
  ...files
    .filter((file) => file.endsWith(".pdf"))
    .map((file) => cp(path.join(data, "contracts", file), path.join(contracts, file))),
  cp(path.join(data, "recorded"), generated, { recursive: true }),
  ...["retrieval", "answers", "injection"].map((name) =>
    cp(path.join(data, "evals", `${name}.json`), path.join(generated, `eval-${name}.json`)),
  ),
  // Old filings use fonts such as Courier without embedding them.
  cp(path.join(web, "node_modules/pdfjs-dist/standard_fonts"), path.join(pdfjs, "fonts"), {
    recursive: true,
  }),
  cp(
    path.join(web, "node_modules/pdfjs-dist/build/pdf.worker.min.mjs"),
    path.join(pdfjs, "pdf.worker.min.mjs"),
  ),
]);
