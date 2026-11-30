# TODO

- [ ] **Fallback OpenRouter keys for the jev model** (`typesafe/jev-router`): accept several API keys
  (e.g. `OPENROUTER_API_KEYS=key1,key2,...` in `.env`) and switch to the next key when one fails
  (out of credit, rate-limited, invalid). Today a single `OPENROUTER_API_KEY` is used in
  `bot/services/judge.py`.
