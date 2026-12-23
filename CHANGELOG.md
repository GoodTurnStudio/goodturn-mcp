# Changelog

This repository is a snapshot of the running server. Dates are when each change went live.

## 1.1.0 (23 December 2026)

Brings the repository up to date with the server since 4 October.

- 27 products and 256 tools (was 25 and 118). New: Fair Fare and Art Spotter
- 9 October: Job Spotter account tools behind OAuth 2.1 (PKCE, protected resource metadata); searching stays open without an account. Ready-made prompts
- 2 October: job cards inside Claude and ChatGPT (MCP Apps); POST operations with a JSON body
- 9 November: tools that need one of two inputs say which, because most calls to them were arriving empty
- 19 December: an email box on the job cards, and fare-drop alerts
- 23 December: a company can be searched and followed on its own; job cards show visa sponsors and when a job was last seen on the employer's own site
- Safety: batches limited to one tool call, path inputs checked, and answers that carry personal details are never reused
- Usage is counted in totals only, never what a person typed

## 1.0.0 (28 September 2026)

- First release: 25 products, one MCP server each and one for all, registry entries and Claude plugins
