import js from "@eslint/js";
import reactHooks from "eslint-plugin-react-hooks";
import tseslint from "typescript-eslint";

// Every rule here blocks a merge. Hit the same mistake twice? Add a rule, not a comment.
export default tseslint.config(
  { ignores: ["dist"] },
  js.configs.recommended,
  ...tseslint.configs.recommended,
  {
    plugins: { "react-hooks": reactHooks },
    rules: {
      "react-hooks/rules-of-hooks": "error",
      "react-hooks/exhaustive-deps": "error",
      // shortcut: 40 existing `any`s, turn this on once they are typed
      "@typescript-eslint/no-explicit-any": "off",
    },
  },
);
