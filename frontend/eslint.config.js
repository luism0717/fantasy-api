import js from "@eslint/js";
import reactHooks from "eslint-plugin-react-hooks";
import unicorn from "eslint-plugin-unicorn";
import globals from "globals";
import tseslint from "typescript-eslint";

export default tseslint.config(
  { ignores: ["dist", "src/api/schema.d.ts", "src/components/ui"] },
  js.configs.recommended,
  tseslint.configs.recommended,
  reactHooks.configs.flat.recommended,
  {
    languageOptions: { globals: globals.browser },
    plugins: { unicorn },
    rules: {
      "no-restricted-globals": [
        "error",
        { name: "fetch", message: "Call the API through `api` in src/api/client.ts." },
      ],
      // Feature folders are kebab-case (design doc section 7); only file names are checked.
      "unicorn/filename-case": [
        "error",
        { cases: { pascalCase: true, camelCase: true }, checkDirectories: false },
      ],
    },
  },
);
