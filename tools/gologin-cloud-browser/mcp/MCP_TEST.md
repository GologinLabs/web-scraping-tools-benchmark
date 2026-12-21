# Manual test: Claude driving a Gologin profile through MCP

This guide lets you watch an AI agent (Claude Desktop, Claude Code or Cursor) drive a Gologin Cloud Browser profile yourself. For a repeatable, scripted version of the same tool calls, run `agent_test.py` instead.

## 1. Requirements

- Node.js 18 or newer (`node -v`). Install from nodejs.org if missing.
- Claude Desktop (or Cursor).
- Your Gologin API token (Gologin app > Settings > API) and the same profile ID used in `../.env`.

## 2. Connect the two MCP servers

gologin-mcp manages profiles (create, start, stop, proxies, cookies) and has no tool for opening pages. Playwright MCP, connected to the profile's Cloud Browser address, opens and reads the pages. The agent needs both.

1. Copy `pw-gologin.example.json` to a file outside the repo (it will hold your token) and fill in your token and profile ID. Keep the address in this file: on Windows, `npx` splits a URL on the command line at the `&`.
2. **Claude Desktop:** Settings > Developer > Edit Config. Paste the `mcpServers` block from `claude_desktop_config.example.json`, put your token in `API_TOKEN` and the full path of your `pw-gologin.json` after `--config`, save, and restart Claude Desktop. **Claude Code:** put the same block in `.mcp.json` in your project. **Cursor:** add it to Cursor's MCP configuration.

For a scripted, repeatable version of this test (no language model), run `agent_test.py` (see `../README.md`).

Never commit the edited config; the example file only holds a placeholder.

## 3. Prompts (use them word for word)

Start a new chat for each prompt. Start your screen recorder before sending prompt 4.

1. "What's my Gologin account status?" (confirms the connection)
2. "Show my browser profiles." (confirm the test profile is listed)
3. "Start profile `<PROFILE_ID>` in the cloud."
4. "Using profile `<PROFILE_ID>`, open https://www.bayut.com/property/details-12407213.html and tell me the listing title, price with period, bedrooms, bathrooms and area."
5. "Using the same profile, open https://www.decathlon.co.uk/p/mens-mountain-and-trekking-padded-and-hooded-jacket-mt500-10degc/331150/c98c98m8619766 and tell me the title, current price, star rating and review count."
6. "Stop profile `<PROFILE_ID>`."

If the Bayut listing was replaced (see `TARGET_BAYUT_URL`), use the same URL as the scripted tests.

## 4. Record results

Fill one row per target in `mcp_results_template.csv`:

- `outcome`: pass (all five fields right), partial, blocked, or error, using the same rules as the scripts.
- `fields_returned`: what Claude reported, checked against the live page.
- `gif_file`: the recording's file name. Caption it "Tested: [Month] 2026 · Claude + Gologin MCP on Bayut: [result]".

Note anything the agent could not do, with the tool call it got stuck on.
