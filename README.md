<div align="center">

<h1>
  <a href="https://www.youtube.com/@aifieldwork?sub_confirmation=1" title="Subscribe to AI Fieldwork on YouTube">
  <picture>
    <source media="(prefers-color-scheme: light)" srcset="assets/orbitdeck-wordmark-light.svg">
    <img src="assets/orbitdeck-wordmark-dark.svg" alt="OrbitDeck" width="610">
  </picture>
  </a>
</h1>

[![License: AGPL v3](https://img.shields.io/badge/License-AGPL_v3-2e7d32.svg?style=for-the-badge)](https://github.com/junaidrajpoot/orbitdeck/blob/main/LICENSE)
[![Python 3.14](https://img.shields.io/badge/python-3.14-3776ab.svg?style=for-the-badge&logo=python&logoColor=white)](https://www.python.org/downloads/)
[![Package Manager: uv](assets/package-manager-uv.svg)](https://github.com/astral-sh/uv)
[![Testing: Pytest](https://img.shields.io/badge/Testing-Pytest-ad1457.svg?style=for-the-badge)](https://github.com/pytest-dev/pytest)
[![Type Checker: Pyrefly](https://img.shields.io/badge/Type%20Checker-pyrefly-fdd835.svg?style=for-the-badge)](https://github.com/pyrefly-org/pyrefly)
[![Formatter: Ruff](https://img.shields.io/badge/Formatter-ruff-bf4b00.svg?style=for-the-badge)](https://github.com/astral-sh/ruff)
[![Logging: Loguru](https://img.shields.io/badge/logging-loguru-00695c.svg?style=for-the-badge)](https://github.com/Delgan/loguru)

[Quick Start](#quick-start) · [Providers](#choose-a-provider) · [Connecting](#integrations) · [API](#use-the-api-directly) · [Manage](#manage-your-installation)

</div>

<p align="center">
  <em>Independent open-source project. Not affiliated with or endorsed by Google, Anthropic or OpenAI. Antigravity, Gemini, Claude and GPT are trademarks of their owners.</em>
</p>

**OrbitDeck** lets you use **Google Antigravity free** of API charges with free-tier
models from OpenRouter, NVIDIA NIM, Gemini and more. Its menu has **Opus 5.6**,
**Sonnet 5.6**, **Fable 5.2** and **GPT-6.3 Astra** choices, plus the Gemini names,
each mapped to a strong free model you choose. Add your keys, press **Connect**
once, and the menu appears in Antigravity.

> **The names are labels.** "Claude Opus 5.6" or "GPT-6 Astra" in the menu runs on
> the model *you* put behind it, such as a strong free model from OpenRouter or
> NVIDIA. OrbitDeck does not give access to Claude or GPT. Its Lineup page always
> shows which model really answers, and a model asked what is behind its name says so.
> Gemini names run on Google's own model once you add a free Gemini key, where
> Google offers that model for free.

## Features

- **Lineup.** Default, then the Gemini, Claude and ChatGPT names, then the models your providers offer. Hide any name, or put any model behind it.
- **Plugins and apps.** Install Antigravity plugins from a searchable list or a GitHub address, and connect Blender, Roblox Studio, a browser or Context7, all by clicking.
- **Token meter.** See the tokens you used this month against the free tokens your keys allow, per day and per provider.
- **77 providers**, including free, paid, subscription and local ones.
- **Backups.** When a model is rate limited, down or silent, the next one takes over, often in the middle of a job.
- One connection covers the Antigravity app, the IDE and the `agy` CLI. Nothing in Antigravity is patched, and **Disconnect** puts your earlier settings back.
- Other tools can call OrbitDeck through the Anthropic, OpenAI and Gemini formats. See [Use The API Directly](#use-the-api-directly).
- Runs on Windows, macOS and Linux, with a tray or menu-bar app on Windows and macOS.

<div align="center">
  <img src="assets/home-page.png" alt="The OrbitDeck lineup: names on the left, a preview of Antigravity's menu on the right" width="860">
</div>

## How Many Free Tokens?

The limits that providers publish add up to about **289 million tokens a month**
if you add a key for each of them (checked 2026-12-31; request limits are counted
as 4,000 tokens each). Some services state only a speed, such as NVIDIA's 40
requests a minute. Sending requests at full speed all month would reach about
**15 billion** tokens. The Dashboard shows that ceiling per provider at the top. Normal
work uses far less, so your own meter counts only the stated limits.

Use one account per provider, as their terms ask. Limits are set by each provider
and can change at any time.

## Before You Connect

- **Antigravity's built-in models are replaced while you are connected.** Switch back on the Dashboard at any time.
- **The gateway setting OrbitDeck uses is built into Antigravity, but Google does not document it for personal use.** Google's plans page lists custom endpoints in the app as unsupported, so an Antigravity update could change or remove it.
- **Other devices on your network can reach OrbitDeck by default.** They can use its models without a token, but not open its settings. To limit it to your own computer, set **Host** to `127.0.0.1` under **Settings**, or turn on **Require the access token**.
- **Read [Google's Antigravity terms](https://antigravity.google/terms) and decide for yourself.** OrbitDeck does not modify Antigravity and never uses your Google sign-in, but Google has not said that this setup is allowed.

## What OrbitDeck Adds

### Lineup

The **Lineup** page is Antigravity's model menu, in this order:

1. **Default**, the model that answers whenever nothing else is chosen.
2. The Gemini, Claude and ChatGPT names. Pick a model beside a name, or leave it
   empty to use Default. Turn off the names you do not want.
3. The models your own providers offer. Turn off **Also list my providers' models**
   to leave them out.

Antigravity shows 32 entries at most. When your providers offer more, OrbitDeck
lists the strongest models of each one, shared evenly. Hide names you do not use to
make room, or pick any other model behind a name.

The preview on the right shows the menu with company logos. Antigravity draws no icons
for models added this way, so on a Mac **Connect** adds a small font with the logos to
your own Fonts folder, and **Disconnect** removes it. Windows and Linux show a coloured
symbol instead. Turn off **Company logos in Antigravity** to send plain names.

Turn on **Also show the real model in Antigravity** to add the answering model after
each name there as well.

### Plugins

The **Plugins** page adds skills and tools to Antigravity:

- **Apps**: Blender, Roblox Studio, a browser (Playwright) and Context7 docs.
- **Find plugins**: Anthropic's public plugin list, converted for Antigravity by
  Google's own `agy` command. Parts made only for Claude Code may not carry over.
- **Any GitHub address** that holds a plugin.

A plugin can run code on your computer with your access. Install only what you trust.
Plugins need Git and the free `agy` command; the page shows how to get it.

### Token meter

The **Dashboard** counts the tokens each answer reports, on your computer only. It
stores totals per day and provider, never prompts or replies. The allowance counts
only the limits your saved keys come with.

### Free Gemini models

One free key from [Google AI Studio](https://aistudio.google.com/apikey) makes the
Gemini names run on Google's own free models. Gemini Carbon and Gemini Neon have no
free version there, so they use Default.

This uses AI Studio's quota, not Antigravity's. Limits are per Google project, and
Google may use free prompts to improve its products.

### Switch back to Antigravity's own models

Under **Antigravity is using** on the Dashboard, choose **Its own models**.
OrbitDeck disconnects, puts your earlier settings back and, on a Mac, can
restart Antigravity for you. Your keys and lineup stay saved for when you switch
back. On Windows and Linux, reopen Antigravity yourself.

### Fallback chains that keep long jobs running

- **One shared list.** Every name uses the **Shared backups** on the **Backups**
  page, in order. A name with its own model tries Default first.
- **Failed models step aside.** A model that just hit a rate limit, overload,
  timeout or outage is tried last for `MODEL_FALLBACK_COOLDOWN_SECONDS`
  (default 60). Later requests in the same job go straight to a working
  fallback, without waiting through the broken model's retries each time.
- **Stalled models hand over.** Free endpoints often hang before answering. If a
  model sends nothing for `MODEL_STALL_TIMEOUT_SECONDS` (default 20, plus 15 per
  100K prompt tokens so huge prompts get time to load), the next model takes
  over and the stalled one cools down. The last model in a chain is never cut
  off.
- **No endless "Thinking".** A model still only thinking
  `MODEL_THINKING_TIMEOUT_SECONDS` after it started (default 90, no answer or
  tool call yet) hands the reply to the next model, which continues from the
  thinking already shown instead of starting over. A model that has started its
  answer is never interrupted.
  This limit applies to Messages API clients only, not to Antigravity.
- **Live timer while you wait.** If a model is quiet for 2 seconds, Antigravity
  shows "Thinking for 12s", counting up, instead of a still "Working". If every
  model then fails, the reason appears as the reply. The timer shows that
  OrbitDeck is still waiting, not how far the model has got.
- **Whole-chain retries.** If every model fails with a temporary error before
  any output reaches Antigravity, OrbitDeck waits 5s, then 15s, then 30s, and
  runs the chain again, up to `MODEL_FALLBACK_RETRY_ROUNDS` times (default 2).
  Errors a retry cannot fix, such as a bad request or a long provider cooldown,
  reach Antigravity at once.

### One-click setup: Pick models for me

Add your provider keys, open **Lineup** and click **Pick models for me**.
OrbitDeck looks only at the providers you added and the models they offer you,
sends the best ones of each provider one tiny test request, and proposes a model for
Default and for every visible name, plus shared backups and an image model. Names are
shared out over the providers that answer quickly, fastest first. Providers that allow
few requests a day, such as OpenRouter, are kept as backups. Every backup comes from another
provider until all are used, so one outage or used-up limit cannot stop a job. Models
known to cost money are left out when the provider has others. Models that fail the test are
skipped and listed. You see the full plan before anything is saved, and **Use this
setup** saves it in one click. Run it again whenever free tiers change.

### Test my providers

**Keys → Test my providers** sends one tiny request to up to three models of every
provider you added, and shows which answer, how fast, and why the others did not.
Free tiers get busy at different times, so run it when something feels slow.

### Free models only, by default

OpenRouter lists hundreds of models, and most are paid. In each provider's
**Configure** dialog, **Models to show** picks **Free models only**, **Paid
models only** or **All models** for the Lineup page and for
Antigravity's menu. OpenRouter and CLOD start on *Free models only*; Kilo, ZenMux,
TokenRouter, NaraRoute, OrcaRouter and xKiro start on *All models*. Models you
have already mapped always stay available. A model counts as free when the
provider reports a zero price or names it `:free` / `-free`. CLOD
reports neither, so *Free models only* shows just the models known to work there
without credit.

### Vision model for screenshots and rendered frames

Under **Backups**, set **Image model** (`MODEL_VISION`) to a model that accepts images. When the
newest message carries an image, such as a screenshot,
that request goes to the vision model, then to its own fallbacks
(`MODEL_FALLBACKS_VISION`), then to the model you asked for. Everything else
stays on your normal models. Without it, text-only models get a note that an
image was left out.

### Context window

OrbitDeck tells Antigravity each model's real context window, up to **Largest
Context Window** (1M by default). A model that does not report one is listed with
200K.

## Quick Start

<a id="install"></a>

### 1. Install

macOS/Linux:

```bash
curl -fsSL "https://raw.githubusercontent.com/junaidrajpoot/orbitdeck/main/scripts/install.sh" | sh
```

Windows: press the **Windows key**, type **PowerShell**, press **Enter**, and paste this.
It does not work in Command Prompt (CMD).

```powershell
& ([scriptblock]::Create((irm "https://raw.githubusercontent.com/junaidrajpoot/orbitdeck/main/scripts/install.ps1")))
```

### 2. Start OrbitDeck

#### Windows

1. Press the **Windows key**, type **OrbitDeck**, and press **Enter**. You can
   also double-click the **OrbitDeck** shortcut on your desktop.
2. The Admin page opens in your browser. OrbitDeck itself has no window.
3. Its icon sits next to the clock on the taskbar. If you don't see it, click the
   small **^** arrow there. Click the icon to open Admin, restart, or quit.

#### macOS

1. Press **Cmd+Space**, type **OrbitDeck**, and press **Return**. It is also in
   your **Applications** folder, with a shortcut on your desktop.
2. The Admin page opens in your browser. OrbitDeck has no window and no Dock icon.
3. Its icon sits in the **menu bar** at the top right of the screen. Click it to
   open Admin, restart, or quit.

If you can't write to the main Applications folder, for example on a managed work
Mac, the app goes to the **Applications** folder inside your home folder instead.

#### Linux

Run:

```bash
od-server
```

OrbitDeck listens on `http://127.0.0.1:8917`. To change it, set **Port** under **Settings**.

If the Admin page doesn't open by itself, go to
[http://127.0.0.1:8917/admin](http://127.0.0.1:8917/admin). When using
`od-server`, keep its terminal open.

<a id="nvidia-nim-provider"></a>

### 3. Configure NVIDIA NIM

1. Create an API key at [build.nvidia.com/settings/api-keys](https://build.nvidia.com/settings/api-keys).
2. Open the Admin page.
3. Open NVIDIA NIM in **Keys**, click **Add key**, paste the key, and click **Save**.
4. Open **Lineup** and click **Pick models for me**. It tests the models your keys can use and suggests ones that answer right now.
5. Check the suggestion and click **Use this setup**.

To protect the local proxy with a bearer token, turn on **Require the
access token** under **Settings**.

**The key box is locked, or says "set on this computer"?** Your computer already
has that key saved as an environment variable, often from another tool. OrbitDeck
uses it, so you can go straight to step 4. To use a different key, remove the
old one first. For OpenRouter it is called `OPENROUTER_API_KEY`:

- **Windows:** open Start, search for **environment variables**, choose **Edit
  environment variables for your account**, and delete it. If it isn't there,
  look under **System variables**.
- **macOS and Linux:** remove its line from your shell file, usually `.zshrc` or
  `.bashrc` in your home folder.

Then quit OrbitDeck, restart your computer, and open OrbitDeck again.

### 4. Connect Antigravity

1. Open **Antigravity** in Admin and click **Connect**.
2. Quit Antigravity completely, then open it again.
3. Pick a model from the model picker.

Keep OrbitDeck running while you use Antigravity. In a terminal, `od-agy` starts
OrbitDeck if needed and then runs the `agy` CLI through it.

## Choose A Provider

1. Open a provider link below for its key, models, or setup instructions.
2. In the OrbitDeck page, configure the listed setting. For OpenAI / ChatGPT
   subscription access, use the sign-in cards on the **Keys** page instead.
3. Search the `MODEL` dropdown and select a model. If the provider cannot list
   models, enter `<provider-id>/<exact-provider-model-id>` manually.
4. Click **Apply**.

Optional: add an ordered **Shared backups** list under **Backups**. It
applies to Antigravity and every API client. A failed request may reach and consume usage
from more than one provider before succeeding.

Provider modals support numbered API keys. Use **Add key**, remove rows, or drag their handles to reorder them. OrbitDeck uses key 1.

For another API endpoint, open **Providers → Your own endpoints → Add provider**. Enter its API base URL, optional keys, and API format. Leave **Model IDs** empty to discover models automatically, or enter one upstream model ID per line. Save, then select a model in **Model Config**.

<details>
<summary><strong>Provider catalog</strong></summary>

| Provider | OrbitDeck page setting | Example `MODEL` |
| --- | --- | --- |
| [NVIDIA NIM](https://build.nvidia.com/settings/api-keys) | `NVIDIA_NIM_API_KEY` | `nvidia_nim/nvidia/nemotron-3-ultra-550b-a55b` |
| [OpenRouter](https://openrouter.ai/keys) | `OPENROUTER_API_KEY` | `open_router/openrouter/free` |
| [Groq](https://console.groq.com/keys) | `GROQ_API_KEY` | `groq/llama-3.3-70b-versatile` |
| [ClinePass](https://docs.cline.bot/getting-started/clinepass) | `CLINE_API_KEY` | `cline_pass/cline-pass/kimi-k3` |
| [OpenAI / ChatGPT](https://learn.chatgpt.com/docs/auth) | Connect ChatGPT in the OrbitDeck page | `openai/<model-id>` |
| [OpenAI API](https://platform.openai.com/api-keys) | `OPENAI_API_KEY` | `openai_api/gpt-5.6-sol` |
| [GitHub Copilot](https://docs.github.com/en/copilot/how-tos/copilot-sdk/auth/authenticate) | Connect GitHub Copilot in the OrbitDeck page | `github_copilot/<model-id>` |
| [xAI (Grok)](https://console.x.ai/team/default/api-keys) | `XAI_API_KEY` | `xai/grok-4.5` |
| [Alibaba Cloud](https://www.alibabacloud.com/help/en/model-studio/get-api-key) | `ALIBABA_CLOUD_API_KEY` | `alibaba_cloud/<model-id>` |
| [QwenCloud Token Plan](https://home.qwencloud.com/api-keys) | `QWENCLOUD_API_KEY` | `qwencloud/qwen3.7-plus` |
| [QwenCloud Coding Plan](https://home.qwencloud.com/api-keys) | `QWENCLOUD_CODING_API_KEY` | `qwencloud_coding/qwen3.7-plus` |
| [Together AI](https://api.together.ai/settings/api-keys) | `TOGETHER_API_KEY` | `together/zai-org/GLM-5.2` |
| [DeepInfra](https://deepinfra.com/dash/api_keys) | `DEEPINFRA_API_KEY` | `deepinfra/deepseek-ai/DeepSeek-V4-Flash` |
| [SiliconFlow](https://cloud.siliconflow.com/account/ak) | `SILICONFLOW_API_KEY` | `siliconflow/Qwen/Qwen3-32B` |
| [Nebius Token Factory](https://tokenfactory.nebius.com/project/api-keys) | `NEBIUS_API_KEY` | `nebius/Qwen/Qwen3-30B-A3B` |
| [Chutes](https://chutes.ai/docs/getting-started/authentication) | `CHUTES_API_KEY` | `chutes/Qwen/Qwen3-32B-TEE` |
| [Featherless AI](https://featherless.ai/account/api-keys) | `FEATHERLESS_API_KEY` | `featherless/Qwen/Qwen3-32B` |
| [Agnes AI](https://agnes-ai.com/) | `AGNES_API_KEY` | `agnes/agnes-2.0-flash` |
| [ZenMux](https://zenmux.ai/platform/pay-as-you-go) | `ZENMUX_API_KEY` | `zenmux/deepseek/deepseek-v4-flash-free` |
| [W&B Inference](https://wandb.ai/settings) | `WANDB_API_KEY` | `wandb/openai/gpt-oss-20b` |
| [Anthropic](https://platform.claude.com/settings/keys) | `ANTHROPIC_API_KEY` | `anthropic/<model-id>` |
| [Azure OpenAI](https://learn.microsoft.com/azure/foundry/openai/how-to/chatgpt) | `AZURE_OPENAI_API_KEY` and `AZURE_OPENAI_BASE_URL` | `azure_openai/<deployment-name>` |
| [Google AI Studio (Gemini)](https://aistudio.google.com/apikey) | `GEMINI_API_KEY` | `gemini/models/gemini-3.1-flash-lite` |
| [Google Vertex AI](https://cloud.google.com/vertex-ai/generative-ai/docs/start/openai) | `VERTEX_PROJECT_ID` + ADC | `vertex/google/gemini-3.5-flash` |
| [DeepSeek](https://platform.deepseek.com/api_keys) | `DEEPSEEK_API_KEY` | `deepseek/deepseek-chat` |
| [Mistral La Plateforme](https://console.mistral.ai/) | `MISTRAL_API_KEY` | `mistral/devstral-small-latest` |
| [Mistral Codestral](https://console.mistral.ai/) | `CODESTRAL_API_KEY` | `mistral_codestral/codestral-latest` |
| [OpenCode Zen](https://opencode.ai/auth) | `OPENCODE_API_KEY` | `opencode_zen/gpt-5.3-codex` |
| [OpenCode Go](https://opencode.ai/auth) | `OPENCODE_API_KEY` | `opencode_go/minimax-m2.7` |
| [Vercel AI Gateway](https://vercel.com/docs/ai-gateway/models-and-providers) | `AI_GATEWAY_API_KEY` | `vercel/openai/gpt-5.5` |
| [Amazon Bedrock](https://console.aws.amazon.com/bedrock/) | `AWS_BEARER_TOKEN_BEDROCK` | `bedrock/openai.gpt-oss-120b` |
| [Hugging Face Inference Providers](https://huggingface.co/settings/tokens) | `HUGGINGFACE_API_KEY` | `huggingface/Qwen/Qwen3-Coder-480B-A35B-Instruct:fastest` |
| [Cohere](https://dashboard.cohere.com/api-keys) | `COHERE_API_KEY` | `cohere/command-a-plus-05-2026` |
| [Wafer](https://wafer.ai/) | `WAFER_API_KEY` | `wafer/DeepSeek-V4-Pro` |
| [Kimi API](https://platform.moonshot.ai/console/api-keys) | `KIMI_API_KEY` | `kimi/kimi-k2.5` |
| [Kimi Code](https://www.kimi.com/code/console) | `KIMI_CODE_API_KEY` | `kimi_code/k3` |
| [MiniMax](https://platform.minimax.io/user-center/basic-information/interface-key) | `MINIMAX_API_KEY` | `minimax/MiniMax-M3` |
| [Cerebras Inference](https://cloud.cerebras.ai/) | `CEREBRAS_API_KEY` | `cerebras/gpt-oss-120b` |
| [SambaNova](https://cloud.sambanova.ai/apis) | `SAMBANOVA_API_KEY` | `sambanova/Meta-Llama-3.3-70B-Instruct` |
| [Kilo.ai](https://kilo.ai) | `KILO_API_KEY` | `kilo/kilo-auto/free` |
| [Fireworks AI](https://fireworks.ai/account/api-keys) | `FIREWORKS_API_KEY` | `fireworks/accounts/fireworks/models/llama-v3p3-70b-instruct` |
| [Novita AI](https://novita.ai/settings/key-management) | `NOVITA_API_KEY` | `novita/deepseek/deepseek-v4-flash-0731` |
| [Cloudflare Workers AI](https://developers.cloudflare.com/workers-ai/) | `CLOUDFLARE_API_TOKEN` and `CLOUDFLARE_ACCOUNT_ID` | `cloudflare/@cf/moonshotai/kimi-k2.6` |
| [Z.ai Coding Plan](https://z.ai/manage-apikey/apikey-list) | `ZAI_API_KEY` | `zai/glm-5.2` |
| [Z.ai API (pay as you go)](https://z.ai/manage-apikey/apikey-list) | `ZAI_API_KEY` | `zai_api/glm-4.7-flash` |
| [TokenRouter](https://www.tokenrouter.com/) | `TOKENROUTER_API_KEY` | `tokenrouter/moonshotai/kimi-k3-free` |
| [CLOD](https://clod.io/) | `CLOD_API_KEY` | `clod/clod/qwen3p5-9b` |
| [NaraRoute](https://router.bynara.id/) | `NARAROUTE_API_KEY` | `nararoute/kimi-k3-free` |
| [Poolside AI](https://platform.poolside.ai/) | `POOLSIDE_API_KEY` | `poolside/poolside/laguna-s-2.1` |
| [LLM7.io](https://dash.llm7.io/) | `LLM7_API_KEY` | `llm7/default` |
| [Scaleway](https://console.scaleway.com/iam/api-keys) | `SCW_SECRET_KEY` | `scaleway/deepseek/deepseek-v4-flash` |
| [Lightning AI](https://lightning.ai/) | `LIGHTNING_API_KEY` | `lightning/lightning-ai/Qwen3.8-27B` |
| [Experiential Labs](https://platform.experientiallabs.ai/) | `EXPLABS_API_KEY` | `experiential/union-alpha` |
| [Cheaper Inference](https://cheaperinference.com/signup) | `CHEAPER_INFERENCE_API_KEY` | `cheaperinference/gpt-5.4-mini` |
| [OrcaRouter](https://www.orcarouter.ai/) | `ORCAROUTER_API_KEY` | `orcarouter/deepseek/deepseek-v4-flash-free` |
| [Atlas Cloud](https://console.atlascloud.ai/api-keys) | `ATLASCLOUD_API_KEY` | `atlascloud/deepseek-ai/deepseek-v4-flash` |
| [xKiro](https://xkiro.com/) | `XKIRO_API_KEY` | `xkiro/qwen/qwen3.7-flash:free` |
| [Opper](https://platform.opper.ai/) | `OPPER_API_KEY` | `opper/claude-sonnet-4-6` |
| [Ollama Cloud](https://ollama.com/settings/keys) | `OLLAMA_API_KEY` | `ollama_cloud/qwen3-coder:480b` |
| [OVHcloud AI Endpoints](https://www.ovhcloud.com/en/public-cloud/ai-endpoints/) | `OVHCLOUD_API_KEY` | `ovhcloud/gpt-oss-120b` |
| [LM Studio](https://lmstudio.ai/) | `LM_STUDIO_BASE_URL` | `lmstudio/<model-id>` |
| [llama.cpp](https://github.com/ggml-org/llama.cpp) | `LLAMACPP_BASE_URL` | `llamacpp/<model-id>` |
| [Ollama](https://ollama.com/) | `OLLAMA_BASE_URL` | `ollama/<model-tag>` |

</details>

<details>
<summary><strong>Provider-specific setup</strong></summary>

- OpenAI / ChatGPT uses your ChatGPT subscription rather than an API key. Connect from
  **Providers → Sign in with an account → OpenAI / ChatGPT → Connect** in the OrbitDeck page
  and finish signing in through your browser. Restart Antigravity after connecting.
- Anthropic uses a separately billed API key. Add it under
  **Providers → Cloud providers → Anthropic → Configure**, then choose a discovered
  model. Multi-workspace keys also require `ANTHROPIC_WORKSPACE_ID`.
- OpenAI API uses a separate Platform API key. Enter it under
  **Providers → Cloud providers → OpenAI API → Configure**. The model list may
  include IDs that cannot handle coding requests. Choose a text-generation model.
- GitHub Copilot uses your signed-in GitHub account and subscription. Install
  [Copilot CLI 1.0.83](https://github.com/github/copilot-cli/releases/tag/v1.0.83)
  on PATH, then choose **Providers → Sign in with an account → GitHub Copilot → Connect**.
  Finish signing in, then select a `github_copilot/<model-id>` from the model picker.
  Available models and quotas depend on your subscription and organization policies.
  Restart Antigravity after connecting.
- Azure OpenAI uses the deployment names from your resource. Set
  `AZURE_OPENAI_BASE_URL` to its complete v1 endpoint, such as
  `https://YOUR-RESOURCE-NAME.openai.azure.com/openai/v1/`, and select a
  deployment that supports Chat Completions. Enter the deployment name as a
  custom model slug if it does not appear in the model dropdown.
- Mistral Codestral uses a separate key from Mistral La Plateforme.
- Kimi Code subscription keys use `kimi_code/`. Kimi API credit keys use
  `kimi/`. Kimi Code plans are for personal interactive coding-agent use under
  [Kimi's community guidelines](https://www.kimi.com/code/docs/en/kimi-code/community-guidelines.html).
- Alibaba Cloud uses a Model Studio pay-as-you-go key and defaults to Singapore.
  For another region or workspace, set `ALIBABA_CLOUD_BASE_URL` to its
  [OpenAI-compatible endpoint](https://www.alibabacloud.com/help/en/model-studio/base-url)
  ending in `/compatible-mode/v1`. The key and endpoint must use the same region.
- QwenCloud Coding Plan keys use `qwencloud_coding/`. QwenCloud Token Plan keys
  use `qwencloud/`. The keys and endpoints are not interchangeable. Coding Plan
  is for local, personal, interactive coding-agent use under the
  [Coding Plan terms](https://www.alibabacloud.com/help/en/model-studio/coding-plan).
- OpenCode Zen and OpenCode Go share `OPENCODE_API_KEY` but use the explicit
  `opencode_zen/` and `opencode_go/` model prefixes.
- For Amazon Bedrock, set `BEDROCK_BASE_URL` to the URL for the same region as
  the API key and select one of the listed models.
- Vertex AI uses Google Application Default Credentials instead of an API key.
  Locally, run `gcloud auth application-default login` once. Service-account
  files and attached service accounts also work. Set `VERTEX_PROJECT_ID`, and
  optionally change `VERTEX_LOCATION` from its `global` default.
- Cloudflare requires both its API token and account ID.
- For Ollama Cloud, use the exact model IDs shown in the model picker. Local
  Ollama uses the separate `ollama/` prefix.
- Prefer tool-capable models for coding agents. Local models also need enough context for the agent's system prompt and tool definitions.

</details>

### More free tiers

Pick a model from the list after you save the key.

| Provider | OrbitDeck page setting | Free limit |
| --- | --- | --- |
| [Zhipu BigModel](https://open.bigmodel.cn/usercenter/apikeys) | `ZHIPU_API_KEY` | GLM Flash models, one request at a time |
| [ModelScope](https://modelscope.cn/my/myaccesstoken) | `MODELSCOPE_API_KEY` | About 125 requests a day |
| [ModelScope International](https://modelscope.ai/my/myaccesstoken) | `MODELSCOPE_INTL_API_KEY` | About 125 requests a day |
| [Volcengine Ark](https://console.volcengine.com/ark) | `VOLCENGINE_API_KEY` | 2M tokens a day for each model, counted for one model |
| [LongCat](https://longcat.chat/platform) | `LONGCAT_API_KEY` | A daily quota; the total is shown in its console |
| [AMD Radeon Cloud](https://developer.amd.com.cn/radeon/tokenfactory) | `RADEON_CLOUD_API_KEY` | Daily credits; the token total is not published |
| [SEA-LION](https://sea-lion.ai) | `SEALION_API_KEY` | 10 requests a minute |
| [Typhoon](https://playground.opentyphoon.ai) | `TYPHOON_API_KEY` | Rate limited; the total is not published |
| [Pollinations](https://enter.pollinations.ai) | `POLLINATIONS_API_KEY` | Refills every hour; the total is not published |
| [Requesty](https://www.requesty.ai) | `REQUESTY_API_KEY` | 200 requests a day |
| [AnyAPI](https://anyapi.ai) | `ANYAPI_API_KEY` | 100K tokens a day |
| [BazaarLink](https://bazaarlink.ai) | `BAZAARLINK_API_KEY` | The auto:free route; no total published |
| [UnoRouter](https://unorouter.com) | `UNOROUTER_API_KEY` | About one request a minute for each model |
| [PowerTokens](https://www.powertokens.ai) | `POWERTOKENS_API_KEY` | GLM-4.7-Flash; no total published |

<details>
<summary><strong>Local provider setup</strong></summary>

OrbitDeck automatically discovers models from running local servers at startup. If you start a server later, click **Refresh models** in Admin to add its models to the picker.

### LM Studio

Start LM Studio's local server, load a tool-capable model, and use the model identifier shown by LM Studio with the `lmstudio/` prefix. The default URL is `http://localhost:1234/v1`.

### llama.cpp

Start `llama-server` with its OpenAI-compatible Chat Completions API and enough context for the model. Use the local model ID with the `llamacpp/` prefix. `LLAMACPP_BASE_URL` defaults to `http://localhost:8080/v1`.

### Ollama

```bash
ollama pull llama3.1
ollama serve
```

Use the tag shown by `ollama list` with the `ollama/` prefix. `OLLAMA_BASE_URL` defaults to `http://localhost:11434`.

Provider cards show the checked endpoint and response time, with a useful message when a local server is unavailable. After starting the server or correcting its settings, click **Test** to refresh its models.

</details>

<details>
<summary><strong>Backups in detail</strong></summary>

In **Backups**, add **Shared backups** in the order OrbitDeck should try them if the selected model fails. Each fallback has its own reasoning effort: **Inherit**, **Off**, **From client**, **Low**, **Medium**, **High**, **X-High**, or **Max**.

Choose a model, effort, and API key number in the bottom row, then click **+**. **Key 1**, **Key 2**, and so on refer to the current numbered keys in that provider's settings. Edit the selections in place, drag the handle to change the order, or click the red trash button to remove a fallback.

**Inherit** keeps the original request's resolved reasoning setting. **From client** uses the effort or token budget sent by your coding agent, bypassing the default effort. You can select the same model with another key number.

</details>

<details>
<summary><strong>Reasoning control</strong></summary>

Open **Backups** and choose the **Default effort**. It applies to every name and starts at **From client**.

| Selection | Behavior |
| --- | --- |
| **From client** | Use the effort sent by your coding agent. If none is sent, keep the provider default. |
| **Off** | Request reasoning to be disabled. |
| **Low**, **Medium**, **High**, **X-High**, or **Max** | Override the client with the selected reasoning level. |
| **Inherit** | For the image model, use the default effort. For backups, keep the effort of the original request. |

</details>

<a id="integrations"></a>
<a id="connect-your-client"></a>

## How Connecting Works

**Connect** changes one file, `~/.gemini/config/config.json`, which the Antigravity
app, IDE and CLI share. It sets the `gateway` and `models` sections and leaves the
rest alone. Your earlier values are kept in
`~/.orbitdeck/antigravity-connection.json`, and **Disconnect** restores them.

- **Changed a model?** Antigravity's list updates by itself. Reopen Antigravity to see it.
- **Models missing?** Check that OrbitDeck is running and the page says *Connected*. Variables starting with `AGY_LLM_GATEWAY_` override the file, so remove old ones.
- **Work computer?** Your organization's Antigravity policy can override these settings.

<a id="use-the-api-directly"></a>

## Use The API Directly

Antigravity is the supported client, but any client or SDK for these APIs can
call OrbitDeck. Set the base URL to
`http://127.0.0.1:8917/v1` for OpenAI clients and `http://127.0.0.1:8917` for
Anthropic and Gemini clients.
Every OrbitDeck model works on every endpoint. If the access token
is required, use its token as the client's API key, or add
`-H "Authorization: Bearer <token>"` to each `curl` request.
List the available models with `curl "http://127.0.0.1:8917/v1/models?view=messages"`.

[`POST /v1/messages`](https://platform.claude.com/docs/en/api/messages):

```bash
curl http://127.0.0.1:8917/v1/messages \
  -H "Content-Type: application/json" \
  -d '{
    "model": "nvidia_nim/nvidia/nemotron-3-ultra-550b-a55b",
    "max_tokens": 1024,
    "messages": [{"role": "user", "content": "Hello!"}]
  }'
```

[`POST /v1/chat/completions`](https://platform.openai.com/docs/api-reference/chat/create):

```bash
curl http://127.0.0.1:8917/v1/chat/completions \
  -H "Content-Type: application/json" \
  -d '{
    "model": "nvidia_nim/nvidia/nemotron-3-ultra-550b-a55b",
    "messages": [{"role": "user", "content": "Hello!"}]
  }'
```

[`POST /v1/responses`](https://platform.openai.com/docs/api-reference/responses/create):

```bash
curl http://127.0.0.1:8917/v1/responses \
  -H "Content-Type: application/json" \
  -d '{
    "model": "nvidia_nim/nvidia/nemotron-3-ultra-550b-a55b",
    "input": "Hello!"
  }'
```

[`POST /v1/models/{model}:generateContent`](https://ai.google.dev/api/generate-content):

```bash
curl http://127.0.0.1:8917/v1/models/nvidia_nim/nvidia/nemotron-3-ultra-550b-a55b:generateContent \
  -H "Content-Type: application/json" \
  -d '{"contents": [{"role": "user", "parts": [{"text": "Hello!"}]}]}'
```

Responses replies always stream. To stream Messages or Chat Completions replies, add
`"stream": true`. For Gemini, call `:streamGenerateContent?alt=sse` instead of
`:generateContent`.

## Manage Your Installation

Run `od-server --version` to check the installed version without starting OrbitDeck.

### Update

Stop all running OrbitDeck commands, then run:

```sh
od-update
```

`od-update` installs the latest OrbitDeck release unless you already have it.

If `od-update` is unavailable or fails, try running the [install command](#install) again.

To reinstall OrbitDeck while already up to date, run the [installer](#install) directly.

### Uninstall

Stop every running OrbitDeck command and quit Antigravity before uninstalling. Your earlier Antigravity settings are restored.

**Removes**

- OrbitDeck, including its desktop launcher and commands
- `~/.orbitdeck/`

**Keeps**

- uv and Python
- Antigravity

macOS/Linux:

```bash
curl -fsSL "https://raw.githubusercontent.com/junaidrajpoot/orbitdeck/main/scripts/uninstall.sh" | sh
```

Windows PowerShell:

```powershell
& ([scriptblock]::Create((irm "https://raw.githubusercontent.com/junaidrajpoot/orbitdeck/main/scripts/uninstall.ps1")))
```

## Project Links

For a problem after installation, run the command below and paste its output into your bug report.

```bash
od-doctor
```

- [Report bugs or request features](https://github.com/junaidrajpoot/orbitdeck/issues)
- [Contributing guide](CONTRIBUTING.md)

## Maintainers

See [MAINTAINERS.md](MAINTAINERS.md) for the project's maintainers and their areas of responsibility.

## License

GNU Affero General Public License version 3 only (`AGPL-3.0-only`). OrbitDeck is a modified
version of earlier AGPL software, changed since December 2026. See
[LICENSE](LICENSE) for the copyright notice and terms.
