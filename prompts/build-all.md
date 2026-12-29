# Build everything

Complete these four tasks in order. Read each file only when you reach it, and do exactly what it says:

1. `prompts/1-core.md`
2. `prompts/2-code-runner.md`
3. `prompts/3-storage-and-commands.md`
4. `prompts/4-interviewer.md`

After each task, run these on the whole project and fix every problem before starting the next one:

```
.venv/bin/ruff check src tests
.venv/bin/ruff format --check src tests
.venv/bin/mypy
.venv/bin/pytest
```

Never weaken, skip or delete a test to make it pass. Do not commit or push. If you are blocked, stop and explain why.

When all four are done, compare the code with `docs/HLD.md` and `docs/LLD.md` section by section. Fix any mismatch in the code. Then report what you built, the final check results with coverage, and anything in the design that you could not follow.
