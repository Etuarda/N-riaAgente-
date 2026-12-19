import js from "@eslint/js";
import tseslint from "typescript-eslint";
export default tseslint.config(
  { ignores: ["dist/**", "node_modules/**"] },
  js.configs.recommended,
  ...tseslint.configs.recommended,
  {
    files: ["src/**/*.{ts,tsx}"],
    languageOptions: {
      globals: { window:"readonly", document:"readonly", sessionStorage:"readonly", navigator:"readonly",
        fetch:"readonly", Event:"readonly", RequestInit:"readonly", FormData:"readonly", File:"readonly",
        FileReader:"readonly", Blob:"readonly", URL:"readonly", URLSearchParams:"readonly", setTimeout:"readonly",
        clearTimeout:"readonly", console:"readonly", AbortController:"readonly", TextDecoder:"readonly", atob:"readonly" },
    },
    rules: {
      "@typescript-eslint/no-explicit-any":"error",
      "@typescript-eslint/no-unused-vars":["error",{"argsIgnorePattern":"^_","varsIgnorePattern":"^_"}],
      "no-empty":["error",{"allowEmptyCatch":true}],
      "no-eval":"error"
    }
  }
);
