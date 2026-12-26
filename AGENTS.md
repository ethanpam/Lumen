# Lumen

Paste a math or coding problem, get an animated lesson. Flask + Manim backend, React frontend.

Setup, commands and layout are in `README.md`. What follows is only what a check cannot enforce.

- **A mistake becomes a check.** When you are corrected, or fix a bug, add a lint rule, a type or a test that fails without the fix. Add a line here only if none of those can catch it.
- **Everything in a render request is hostile**: params, expressions, LaTeX and tool calls come from strangers. Attacks belong in `backend/tests/test_render_security.py`.
- **Prove it by running it.** For a visible change, run the app, look at the result, and say in the pull request what you ran and what you did not.
- **Work lands in `main` by pull request. The owner merges.** `prod` is what is deployed and only receives merges from `main`.
- Persistent user data goes under `LUMEN_DATA_DIR`. Rate limits, jobs in progress and live rooms are in memory, so the backend must stay a single process.
