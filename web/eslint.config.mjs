import { defineConfig, globalIgnores } from "eslint/config";
import nextVitals from "eslint-config-next/core-web-vitals";
import nextTs from "eslint-config-next/typescript";

const eslintConfig = defineConfig([
  ...nextVitals,
  ...nextTs,
  globalIgnores([
    // Replaces the default ignores of eslint-config-next, so those are repeated here.
    ".next/**",
    "out/**",
    "build/**",
    "next-env.d.ts",
    "public/**",
    "src/api/schema.d.ts",
  ]),
]);

export default eslintConfig;
