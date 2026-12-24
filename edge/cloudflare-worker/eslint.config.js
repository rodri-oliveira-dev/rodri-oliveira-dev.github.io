import parser from "@typescript-eslint/parser";
import plugin from "@typescript-eslint/eslint-plugin";

export default [
  {
    files: ["src/**/*.ts"],
    languageOptions: { parser, parserOptions: { ecmaVersion: "latest", sourceType: "module" } },
    plugins: { "@typescript-eslint": plugin },
    rules: {
      "no-constant-condition": "error",
      "no-unused-vars": "off",
      "@typescript-eslint/no-unused-vars": "error",
    },
  },
  { files: ["scripts/**/*.mjs", "test/**/*.mjs"], rules: { "no-constant-condition": "error", "no-unused-vars": "error" } },
];
