import { existsSync, readFileSync } from "node:fs";

/** The scripts that a page loads at once, read from its built HTML. pdf.js comes later. */
function firstLoad(page) {
  const file = `.next/server/app/${page}.html`;
  if (!existsSync(file)) throw new Error("Run `npm run build` first.");
  const scripts = readFileSync(file, "utf8").matchAll(/<script src="\/_next\/([^"?]+)[^>]*>/g);
  return [...new Set([...scripts].map((match) => `.next/${match[1]}`))];
}

const limits = [
  { name: "Ask, JavaScript at first load", path: firstLoad("index"), limit: "195 kB" },
  { name: "Review, JavaScript at first load", path: firstLoad("review"), limit: "195 kB" },
  { name: "Styles", path: ".next/static/**/*.css", limit: "12 kB" },
];

export default limits;
