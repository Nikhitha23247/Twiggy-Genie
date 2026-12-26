# Twiggy Genie — Complete Execution Package

This package consolidates the original project, deterministic checkout changes, preference-memory and live-tracking modules, and repeatable verification scripts.

## Added / strengthened modules

| Module | What is included | How to verify |
|---|---|---|
| Checkout confirmation | Deterministic confirmation parser; exact saved preview ID; two separate confirmations above ₹2,000; server-side high-value approval before placement | `tests/test_checkout_confirmation.py`, `scripts/mcp_smoke_test.py` |
| Authentication | Standard-library PBKDF2 password hashing, random bearer tokens, token hashes stored in DB, existing evaluation-token contract | `tests/test_auth.py`, `scripts/smoke_test.py` |
| Guardrails | Diet matrix, allergen alias matching, profile budget, closed restaurant and invalid confirmation protection | `tests/test_guardrails.py`, `scripts/smoke_test.py` |
| MCP client test | Real Python MCP Streamable HTTP client discovers and calls required tools using bearer auth | `scripts/mcp_smoke_test.py` |
| Preference memory | Authenticated `get_order_history` MCP tool; Genie is instructed to use it for “my usual” requests | `scripts/mcp_smoke_test.py` |
| Live order tracking | Authenticated SSE endpoint and live-cart tracking UI; updates are also appended into Genie chat | `scripts/smoke_test.py` and manual UI walkthrough |
| Evaluations | Existing 25-intent evaluator; configurable API base URL and optional current model pricing from environment | `python evaluations/evaluate.py --limit 25` |
| One-command verification | PowerShell runner installs dependencies, tests, builds frontend, starts local API/MCP server, and runs REST/MCP smoke scripts | `scripts/run_verification.ps1` |

## Run on Windows

1. Extract the ZIP.
2. Open PowerShell in the extracted project folder.
3. Run:

```powershell
Copy-Item .env.example .env
notepad .env
```

Set `GEMINI_API_KEY` and replace `TWIGGY_SECRET_KEY` with a long random secret. Then run:

```powershell
.\scripts\run_verification.ps1
```

To also run 25 live Gemini intents (this consumes API quota):

```powershell
.\scripts\run_verification.ps1 -RunEvals
```

To calculate cost, set `GEMINI_INPUT_PRICE_PER_MILLION` and `GEMINI_OUTPUT_PRICE_PER_MILLION` to the current prices for the model configured in `GEMINI_MODEL`. The evaluator does not invent pricing when those values are absent.

## Verification limits

The source package includes executable tests and scripts, but a ZIP alone cannot prove successful deployment or external account connectivity. In the build environment used to prepare this archive:

- Python unit tests: 31 passed.
- MCP/Gemini application integration tests: 2 skipped because the MCP SDK was unavailable in that environment.
- Python syntax compilation: passed.
- Frontend production build: not run because `node_modules` was not installed and package installation required unavailable network access.
- REST/MCP live smoke tests and 25-intent Gemini evaluation: not run because the full dependencies, running service and Gemini credentials/network were unavailable.

Run the PowerShell verification script on your laptop to execute those remaining checks. A public GitHub repository, hosted HTTPS endpoint and real MCP Inspector/Claude Desktop/Cursor connection still need to be configured and verified using your accounts.
