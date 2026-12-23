/**
 * Copy what the web app shares with the API or takes from pdf.js.
 *
 * data/ is the single source of the contracts, the recorded answers and the eval
 * results. The copies are git-ignored. Bundling them means that the prepared
 * answers work even while the API is asleep or down.
 */
import { cp, mkdir, readFile, readdir, rm, writeFile } from "node:fs/promises";
import path from "node:path";
import { fileURLToPath } from "node:url";

const web = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const data = path.resolve(web, "../data");
const contracts = path.join(web, "public/contracts");
const generated = path.join(web, "src/generated/data");
const pdfjs = path.join(web, "public/pdfjs");
const recorded = path.join(web, "public/recorded");

const readJson = async (file) => JSON.parse(await readFile(path.join(data, file), "utf8"));
const writeJson = (file, value) => writeFile(file, JSON.stringify(value));

await Promise.all(
  [contracts, generated, pdfjs, recorded].map(async (folder) => {
    await rm(folder, { recursive: true, force: true });
    await mkdir(folder, { recursive: true });
  }),
);

const answers = Object.values(await readJson("recorded/answers.json"));
const table = await readJson("recorded/table.json");
const files = await readdir(path.join(data, "contracts"));
await Promise.all([
  ...files
    .filter((file) => file.endsWith(".pdf"))
    .map((file) => cp(path.join(data, "contracts", file), path.join(contracts, file))),
  // The first page needs one answer and the list of questions, so the others are loaded on demand.
  ...answers.map((answer) => writeJson(path.join(recorded, `${answer.id}.json`), answer)),
  writeJson(path.join(generated, "first-answer.json"), answers[0]),
  writeJson(
    path.join(generated, "questions.json"),
    answers.map(({ id, question }) => ({ id, question })),
  ),
  writeJson(path.join(generated, "contracts.json"), table.contracts),
  writeJson(path.join(generated, "review.json"), {
    ...table,
    cells: await readJson("recorded/review.json"),
    decisions: [],
  }),
  ...["retrieval", "answers", "injection"].map((name) =>
    cp(path.join(data, "evals", `${name}.json`), path.join(generated, `eval-${name}.json`)),
  ),
  // For PDFs that do not embed their fonts. The Liberation files are left out because of their
  // licence (GPL with exceptions): text in Arial or Helvetica uses the visitor's own font.
  cp(path.join(web, "node_modules/pdfjs-dist/standard_fonts"), path.join(pdfjs, "fonts"), {
    recursive: true,
    filter: (file) => !/liberation/i.test(path.basename(file)),
  }),
  cp(
    path.join(web, "node_modules/pdfjs-dist/build/pdf.worker.min.mjs"),
    path.join(pdfjs, "pdf.worker.min.mjs"),
  ),
]);
