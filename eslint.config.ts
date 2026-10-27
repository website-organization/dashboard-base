import eslint from "@eslint/js";
import imports from "eslint-plugin-import";
import accessibility from "eslint-plugin-jsx-a11y";
import unusedImports from "eslint-plugin-unused-imports";
import typescript from "typescript-eslint";

export default typescript.config(
  { ignores: ["dist/**", "node_modules/**", ".local/**"] },
  eslint.configs.recommended,
  ...typescript.configs.recommendedTypeChecked,
  {
    files: ["**/*.ts", "**/*.tsx"],
    languageOptions: { parserOptions: { projectService: true, tsconfigRootDir: import.meta.dirname } },
    plugins: { import: imports, "unused-imports": unusedImports, "jsx-a11y": accessibility },
    settings: { "import/resolver": { typescript: { project: "./tsconfig.json" } } },
    rules: {
      ...accessibility.flatConfigs.recommended.rules,
      "unused-imports/no-unused-imports": "error",
      "import/no-unresolved": "error",
      "import/named": "error",
      "import/no-duplicates": "error",
    },
  },
);
