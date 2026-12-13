# Ask Catalog

Click **Ask Catalog** next to the library search, or open **Integrations → Ask Catalog**.
The button doesn’t change or send your current library search. Type a title or a question such as
“Which drive has Jurassic Park?” and choose **Search locally**. Results come
from the same read-only query layer as the local MCP connector. Click a result
to reveal its cataloged drive and relative location; double-click or use
**Copy selected location** to copy it. No drive has to be connected.

## Optional AI provider

**AI settings** accepts an OpenAI-compatible base URL and your provider's exact
model ID. The Gemini, OpenAI, and local Ollama presets only fill the URL.
Use the model ID available in your account or local installation. An API key
is optional where the provider does not require one.

- [Gemini OpenAI compatibility](https://aistudio.google.com/docs/openai)
- [Ollama OpenAI compatibility](https://docs.ollama.com/api/openai-compatibility)

The profile file stores only endpoint and model. A key, if saved, is kept in
the system vault and scoped to the exact endpoint, so changing services cannot
send an old key to a new provider. HTTPS is required except for local loopback
servers. Redirects are refused.
If the vault is unavailable, **Use for this session** keeps a key in memory only until Drive Catalog quits.

**Use AI** shows the exact question, endpoint, and model before sending. The
model only turns that question into one validated search term or a list-drives
request. Drive Catalog runs that request locally, never sends the results back,
and never gives the model write access. Provider requests may be billed, and
the text you explicitly send may be processed by that provider.
