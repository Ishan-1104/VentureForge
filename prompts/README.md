# prompts/

This folder holds raw system prompt text, one file per LLM role.

It is deliberately **not** a Python package (no `__init__.py`) - prompts are
data, not code. Agents and the judge model load these files at runtime
rather than embedding prompt text as inline string literals, which keeps
prompt iteration separate from logic changes.

Expected files (added during Phase 4 and Phase 6):

- `idea_validation_prompt.md`
- `market_research_prompt.md`
- `product_strategy_prompt.md`
- `business_strategy_prompt.md`
- `investor_pitch_prompt.md`
- `judge_prompt.md` - kept separate from the five agent prompts above,
  since the judge is a distinct sixth LLM role that must never share
  prompt or conversation context with the agent it is grading.
