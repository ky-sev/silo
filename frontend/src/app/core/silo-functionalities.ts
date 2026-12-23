export type FunctionalityCategory =
  | 'AI & Agents'
  | 'Backend & Config'
  | 'Internal Tools';

export interface SetupStep {
  readonly title: string;
  readonly snippet?: string;
  readonly snippetLabel?: string;
  readonly note?: string;
}

export interface EnvVarNote {
  readonly name: string;
  readonly valueHint: string;
  readonly file: string;
}

export interface ProviderLink {
  readonly label: string;
  readonly url: string;
}

export interface SkillPack {
  readonly command: string;
  readonly repoUrl: string;
  readonly description: string;
  readonly included: boolean;
}

export interface SiloFunctionality {
  readonly id: string;
  readonly slot: number;
  readonly variant?: string;
  readonly title: string;
  readonly category: FunctionalityCategory;
  readonly status: 'Live' | 'In progress' | 'Coming soon';
  readonly summary: string;
  readonly details: string;
  readonly highlights: readonly string[];
  readonly links: readonly ProviderLink[];
  readonly skillPack: SkillPack;
  readonly envVars: readonly EnvVarNote[];
  readonly keyFiles: readonly string[];
  readonly setupSteps: readonly SetupStep[];
  readonly gotchas: readonly string[];
}

export const SILO_FUNCTIONALITIES: readonly SiloFunctionality[] = [
  {
    id: 'copilotkit',
    slot: 1,
    title: 'CopilotKit & Generative UI',
    category: 'AI & Agents',
    status: 'Live',
    summary:
      'Floating popup assistant with live Angular app context and inline generative UI components.',
    details:
      'CopilotKit bridges the Angular frontend and the LangGraph JavaScript agent over AG-UI. Open the floating launcher anywhere to chat with live app context and render structured Angular cards directly in chat.',
    highlights: [
      'Floating CopilotPopup launcher available across every route',
      'Live Angular context shared via CopilotKitAgentContext',
      'Inline generative UI cards registered with registerComponent',
    ],
    links: [
      {
        label: 'Angular + LangGraph Docs',
        url: 'https://docs.copilotkit.ai/angular/langgraph-typescript',
      },
      {
        label: 'CopilotKit Angular Docs',
        url: 'https://docs.copilotkit.ai/angular',
      },
      {
        label: 'CopilotKit GitHub',
        url: 'https://github.com/CopilotKit/CopilotKit',
      },
    ],
    skillPack: {
      command: 'npx skills add CopilotKit/CopilotKit/skills -y',
      repoUrl: 'https://github.com/CopilotKit/CopilotKit',
      description:
        'Teaches your coding agent CopilotKit v2 runtime setup, AG-UI patterns, and generative UI APIs.',
      included: false,
    },
    envVars: [
      {
        name: 'CPK_INTELLIGENCE_API_KEY',
        valueHint: 'cpk-... (optional; enables Intelligence threads)',
        file: 'frontend/.env',
      },
      {
        name: 'LANGGRAPH_DEPLOYMENT_URL',
        valueHint: 'http://localhost:8123 (default)',
        file: 'frontend/.env',
      },
    ],
    keyFiles: [
      'frontend/src/server.ts',
      'frontend/src/app/app.config.ts',
      'frontend/src/styles.scss',
      'frontend/src/app/app.ts',
      'frontend/src/app/summary-card.component.ts',
      'copilotkit/src/agent.ts',
      'copilotkit/langgraph.json',
    ],
    setupSteps: [
      {
        title: 'Install Angular + Runtime packages (and agent packages)',
        snippetLabel: 'PowerShell',
        snippet: `nvm use 24.15.0
cd frontend
npm install @copilotkit/angular@0.7.0 @copilotkit/runtime@1.93.1 @angular/cdk@^22.0.0 zod@3.25.76 --legacy-peer-deps

cd ../copilotkit
npm install @langchain/langgraph@^1.0.0 @langchain/core@^1.0.0 @langchain/openai@^1.0.0 @copilotkit/sdk-js@^1.93.1 @langchain/langgraph-cli@^1.0.0`,
      },
      {
        title: 'Mount Copilot Runtime on the Angular SSR Express server',
        snippetLabel: 'frontend/src/server.ts',
        snippet: `import { CopilotKitIntelligence, CopilotRuntime } from '@copilotkit/runtime/v2';
import { createCopilotExpressHandler } from '@copilotkit/runtime/v2/express';
import { LangGraphAgent } from '@copilotkit/runtime/langgraph';

const langGraphAgent = new LangGraphAgent({
  deploymentUrl: process.env['LANGGRAPH_DEPLOYMENT_URL'] || 'http://localhost:8123',
  graphId: 'sample_agent',
});

const runtime = new CopilotRuntime({
  agents: { default: langGraphAgent },
  // Optional: pass intelligence + identifyUser when CPK_INTELLIGENCE_API_KEY is set
});

app.use(createCopilotExpressHandler({ runtime, basePath: '/api/copilotkit' }));`,
        note: 'Mount this BEFORE Angular’s static and SSR fallback middleware. Load frontend/.env via process.loadEnvFile() on startup.',
      },
      {
        title: 'Register provideCopilotKit and import package styles',
        snippetLabel: 'frontend/src/app/app.config.ts + src/styles.scss',
        snippet: `// app.config.ts
provideCopilotKit({
  runtimeUrl: '/api/copilotkit',
  enableInspector: false, // flip to true when debugging AG-UI events
});

/* styles.scss */
@import '@copilotkit/angular/styles.css';`,
      },
      {
        title: 'Wire CopilotPopup, app context, and a Generative UI component',
        snippetLabel: 'frontend/src/app/app.ts + app.html',
        snippet: `// app.ts (inside @Component)
providers: [provideCopilotChatConfiguration({ agentId: 'default' })]

// In constructor (injection context):
registerComponent({
  name: 'show_summary_card',
  description: 'Render a structured summary card inside the chat.',
  parameters: z.object({ title: z.string(), summary: z.string() }),
  component: SummaryCardComponent, // implements ToolRenderer<Args>
});

<!-- app.html -->
<div [copilotkitAgentContext]="workspaceContext()">
  <router-outlet />
  <copilot-popup [(open)]="popupOpen" title="Silo assistant" [clickOutsideToClose]="true" />
</div>`,
      },
      {
        title: 'Bind frontend tools & inject app context in the LangGraph agent',
        snippetLabel: 'copilotkit/src/agent.ts + langgraph.json',
        snippet: `// agent.ts
const frontendTools = convertActionsToDynamicStructuredTools(
  state.copilotkit?.actions ?? [],
);
const contextLines = (state.copilotkit?.context ?? [])
  .map((c) => \`- \${c.description}: \${c.value}\`)
  .join('\\n');

const runnable = frontendTools.length > 0 ? model.bindTools(frontendTools) : model;
const response = await runnable.invoke(
  [new SystemMessage(\`\${SYSTEM_PROMPT}\\n\${contextLines}\`), ...state.messages],
  config,
);

// langgraph.json
{
  "node_version": "20",
  "dependencies": ["."],
  "graphs": { "sample_agent": "./src/agent.ts:graph" },
  "env": "../frontend/.env"
}`,
        note: 'Compile the StateGraph WITHOUT a custom checkpointer — @langchain/langgraph-cli supplies persistence at runtime.',
      },
      {
        title: 'Run both dev servers',
        snippetLabel: 'PowerShell (2 terminals)',
        snippet: `# Terminal 1 — LangGraph JS agent (:8123)
cd copilotkit
npm run dev

# Terminal 2 — Angular + CopilotKit SSR (:4200)
cd frontend
npm start`,
      },
    ],
    gotchas: [
      'Angular CLI 22 requires Node ^22.22.3 || ^24.15.0 || >=26.',
      '@copilotkit/angular publishes on 0.x while @copilotkit/runtime publishes on 1.x — keep them on their own version lines.',
      'Use object binding [copilotkitAgentContext]="ctx()" so Angular strict templates don’t reject a bare attribute as string.',
      'Raise angular.json initial bundle budgets (1.5MB warn / 3MB error) for CopilotKit’s markdown & syntax-highlighting bundles.',
    ],
  },
  {
    id: 'local-llm-docker',
    slot: 2,
    variant: 'a',
    title: 'Local LLM in Docker',
    category: 'AI & Agents',
    status: 'Live',
    summary:
      'Private, zero-API-cost inference powered by Docker Desktop Model Runner (ai/qwen3:8b-q8_0).',
    details:
      'All agent reasoning and tool calling runs locally on your machine through Docker Desktop Model Runner’s OpenAI-compatible API, keeping prompts private and iteration fast with no external model billing.',
    highlights: [
      'Serves ai/qwen3:8b-q8_0 over an OpenAI-compatible local endpoint',
      'Supports structured tool calling for CopilotKit generative UI',
      'Easily swappable via OPENAI_BASE_URL and COPILOTKIT_AGENT_MODEL',
    ],
    links: [
      {
        label: 'Docker Model Runner Docs',
        url: 'https://docs.docker.com/ai/model-runner/',
      },
      {
        label: 'ai/qwen3 on Docker Hub',
        url: 'https://hub.docker.com/r/ai/qwen3',
      },
      {
        label: 'Docker Skills Repo',
        url: 'https://github.com/docker/skills',
      },
    ],
    skillPack: {
      command: 'npx skills add docker/skills',
      repoUrl: 'https://github.com/docker/skills',
      description:
        'Adds up-to-date Docker docs lookup, Compose patterns, build strategies, and Model Runner guidance.',
      included: true,
    },
    envVars: [
      {
        name: 'OPENAI_API_KEY',
        valueHint: 'not-needed (OpenAI SDKs reject empty strings)',
        file: 'frontend/.env',
      },
      {
        name: 'OPENAI_BASE_URL',
        valueHint: 'http://localhost:12434/engines/v1',
        file: 'frontend/.env',
      },
      {
        name: 'COPILOTKIT_AGENT_MODEL',
        valueHint: 'ai/qwen3:8b-q8_0',
        file: 'frontend/.env',
      },
    ],
    keyFiles: ['frontend/.env', 'copilotkit/src/agent.ts', '.env.example'],
    setupSteps: [
      {
        title: 'Enable Docker Desktop Model Runner with host TCP access',
        snippetLabel: 'PowerShell',
        snippet: 'docker desktop enable model-runner --tcp=12434',
        note: 'Also confirm Settings -> AI -> Enable Docker Model Runner is toggled on in Docker Desktop.',
      },
      {
        title: 'Pull a tool-calling capable model',
        snippetLabel: 'PowerShell',
        snippet: `$env:MODEL_RUNNER_HOST='http://localhost:12434'
docker model pull ai/qwen3:8b-q8_0`,
        note: 'Or pull directly from Docker Desktop’s Models tab. Qwen3 8B Q8_0 gives strong tool calling for CopilotKit.',
      },
      {
        title: 'Verify the local OpenAI-compatible endpoint',
        snippetLabel: 'PowerShell',
        snippet: 'curl http://localhost:12434/engines/v1/models',
        note: 'Confirm JSON output lists docker.io/ai/qwen3:8b-q8_0.',
      },
      {
        title: 'Configure environment variables',
        snippetLabel: 'frontend/.env',
        snippet: `OPENAI_API_KEY=not-needed
OPENAI_BASE_URL=http://localhost:12434/engines/v1
COPILOTKIT_AGENT_MODEL=ai/qwen3:8b-q8_0`,
      },
      {
        title: 'Pass configuration.baseURL explicitly in ChatOpenAI',
        snippetLabel: 'copilotkit/src/agent.ts',
        snippet: `const model = new ChatOpenAI({
  model: process.env['COPILOTKIT_AGENT_MODEL'] || 'ai/qwen3:8b-q8_0',
  apiKey: process.env['OPENAI_API_KEY'] || 'not-needed',
  temperature: 0.2,
  configuration: {
    baseURL: process.env['OPENAI_BASE_URL'] || 'http://localhost:12434/engines/v1',
  },
});`,
      },
    ],
    gotchas: [
      'On Windows, set MODEL_RUNNER_HOST=http://localhost:12434 before running docker model CLI commands so it doesn’t try to spawn a conflicting standalone container on port 12434.',
      'When calling from inside another Docker container, use http://host.docker.internal:12434/engines/v1.',
      'If docker model pull fails with an unsupported CNCF v1 config error, update Docker Desktop first.',
      'Prefer running native Ollama or pulling GGUFs directly from Hugging Face? See the Local Ollama & Hugging Face guide (/functionalities/local-ollama).',
    ],
  },
  {
    id: 'local-ollama',
    slot: 2,
    variant: 'b',
    title: 'Local Ollama & Hugging Face',
    category: 'AI & Agents',
    status: 'Live',
    summary:
      'Native GPU inference with Ollama—pull registry tags or Hugging Face GGUFs and connect them to CopilotKit over localhost:11434/v1.',
    details:
      'Run open-weight models natively on your GPU with Ollama, pulling curated library tags or GGUF files directly from Hugging Face (hf.co/...). Ollama exposes an OpenAI-compatible API so Silo’s LangGraph agent can switch between Docker Model Runner and Ollama with just two environment variables.',
    highlights: [
      'Pull curated Ollama models or Hugging Face GGUF repos directly via hf.co/<owner>/<repo>:<quant>',
      'Drop-in OpenAI-compatible endpoint at http://localhost:11434/v1 for CopilotKit & LangGraph',
      'Live GPU/CPU offload, VRAM usage, and active context inspection with ollama ps',
    ],
    links: [
      {
        label: 'Ollama Download',
        url: 'https://ollama.com/download',
      },
      {
        label: 'Ollama + Hugging Face GGUF Docs',
        url: 'https://huggingface.co/docs/hub/en/ollama',
      },
      {
        label: 'Ollama OpenAI Compatibility',
        url: 'https://docs.ollama.com/api/openai-compatibility',
      },
      {
        label: 'Hugging Face Skills Repo',
        url: 'https://github.com/huggingface/skills',
      },
    ],
    skillPack: {
      command: 'npx skills add huggingface/skills',
      repoUrl: 'https://github.com/huggingface/skills',
      description:
        'Equips your coding agent with Hugging Face Hub workflows for searching models, inspecting repositories, and working with GGUF weights.',
      included: false,
    },
    envVars: [
      {
        name: 'OPENAI_API_KEY',
        valueHint: 'ollama (or not-needed; OpenAI SDKs reject empty strings)',
        file: 'frontend/.env',
      },
      {
        name: 'OPENAI_BASE_URL',
        valueHint: 'http://localhost:11434/v1',
        file: 'frontend/.env',
      },
      {
        name: 'COPILOTKIT_AGENT_MODEL',
        valueHint: 'llama3.2:3b (or any model from ollama list)',
        file: 'frontend/.env',
      },
    ],
    keyFiles: [
      'frontend/.env',
      'copilotkit/src/agent.ts',
      'frontend/src/app/core/silo-functionalities.ts',
    ],
    setupSteps: [
      {
        title: 'Install Ollama and verify the CLI',
        snippetLabel: 'PowerShell',
        snippet: `# Install from https://ollama.com/download or via winget:
winget install Ollama.Ollama

# Open a fresh terminal so PATH picks up ollama, then verify:
ollama --version`,
        note: 'Downloading GGUF weights and running them locally through Ollama is 100% free and offline—any Hugging Face banner mentioning per-token billing only applies to HF’s hosted cloud Inference API.',
      },
      {
        title: 'Pull a model from the Ollama library or Hugging Face (GGUF)',
        snippetLabel: 'PowerShell',
        snippet: `# Option A — Pull a lightweight model from the Ollama library
ollama pull llama3.2:3b

# Option B — Pull a GGUF directly from Hugging Face (hf.co/<owner>/<repo>:<quant>)
ollama pull hf.co/bartowski/Llama-3.2-3B-Instruct-GGUF:Q4_K_M

# Confirm installed models
ollama list`,
        note: 'When pulling from hf.co/..., always include an explicit quantization tag (such as :Q4_K_M, :Q6_K, or :Q8_0) instead of :latest—some repositories resolve :latest to a lower-precision quant.',
      },
      {
        title: 'Verify GPU offload, speed, and active context',
        snippetLabel: 'PowerShell (2 terminals)',
        snippet: `# Terminal 1 — Start a chat (use /set verbose for tok/s)
ollama run llama3.2:3b

# Terminal 2 — Confirm GPU offload and active context while loaded
ollama ps`,
        note: 'Check that PROCESSOR shows 100% GPU. If larger models spill layers onto CPU, try a smaller quant (like Q4_K_M or IQ4_XS) or enable Flash Attention and Q8_0 KV cache quantization.',
      },
      {
        title: 'Verify Ollama’s local OpenAI-compatible API',
        snippetLabel: 'PowerShell',
        snippet: 'curl http://localhost:11434/v1/models',
        note: 'Confirm the JSON response includes the exact model ID you will use in COPILOTKIT_AGENT_MODEL.',
      },
      {
        title: 'Point Silo’s LangGraph agent at Ollama',
        snippetLabel: 'frontend/.env',
        snippet: `OPENAI_API_KEY=ollama
OPENAI_BASE_URL=http://localhost:11434/v1
COPILOTKIT_AGENT_MODEL=llama3.2:3b`,
        note: 'No code changes are required—copilotkit/src/agent.ts passes OPENAI_BASE_URL and COPILOTKIT_AGENT_MODEL directly into ChatOpenAI. Restart the agent (npm run dev in copilotkit/) after updating frontend/.env.',
      },
      {
        title: 'Optional: Import any manually downloaded Hugging Face GGUF via Modelfile',
        snippetLabel: 'Modelfile + PowerShell',
        snippet: `# Save as Modelfile next to your downloaded .gguf
FROM ./Llama-3.2-3B-Instruct-Q4_K_M.gguf
PARAMETER num_ctx 8192

# Register and run in Ollama:
ollama create my-local-model -f Modelfile
ollama run my-local-model`,
        note: 'Use this fallback if a Hugging Face repo uses non-standard GGUF filenames (e.g. -Q4_K.gguf instead of -Q4_K_M.gguf) that hf.co’s tag parser rejects, or if you want to bake in custom defaults like num_ctx.',
      },
    ],
    gotchas: [
      'After installing Ollama on Windows, open a fresh terminal (or restart your IDE) so %LOCALAPPDATA%\\Programs\\Ollama is picked up in PATH.',
      'For CopilotKit generative UI tools (like show_summary_card), pick a model that supports tool/function calling (e.g. Llama 3.2, Qwen 2.5, Mistral).',
      'Hugging Face’s hf.co Ollama bridge only accepts standard quant suffixes (Q4_K_M, Q6_K, Q8_0, etc.); for non-standard filenames, use the Ollama registry tag or import the file with a Modelfile.',
      'When calling host Ollama from inside a Docker container, set OPENAI_BASE_URL=http://host.docker.internal:11434/v1 and expose Ollama on the host with OLLAMA_HOST=0.0.0.0.',
      'Ollama unloads idle models after 5 minutes by default; set OLLAMA_KEEP_ALIVE (e.g. 30m or -1) to keep models warm in VRAM.',
    ],
  },
  {
    id: 'pydantic',
    slot: 3,
    title: 'Pydantic & Pydantic Settings',
    category: 'Backend & Config',
    status: 'In progress',
    summary:
      'Strongly typed domain models, API validation, and centralized typed configuration in FastAPI.',
    details:
      'The Python backend uses pure Pydantic models for domain types and HTTP DTOs, paired with Pydantic Settings for validated environment configuration and per-feature Postgres schemas.',
    highlights: [
      'Frozen Pydantic models for deterministic, framework-free domain rules',
      'Validated environment and service config with pydantic-settings',
      'Strict context separation with dedicated PostgreSQL schemas per silo',
    ],
    links: [
      {
        label: 'Pydantic Docs',
        url: 'https://docs.pydantic.dev/latest/',
      },
      {
        label: 'Pydantic Settings Docs',
        url: 'https://docs.pydantic.dev/latest/concepts/pydantic_settings/',
      },
      {
        label: 'Pydantic Skills Repo',
        url: 'https://github.com/pydantic/skills',
      },
    ],
    skillPack: {
      command: 'npx skills add pydantic/skills',
      repoUrl: 'https://github.com/pydantic/skills',
      description:
        'Gives your coding agent current Pydantic v2 modeling, validation, and settings best practices.',
      included: false,
    },
    envVars: [
      {
        name: 'DATABASE_URL',
        valueHint: 'postgresql+psycopg://silo:silo@localhost:5432/silo',
        file: '.env',
      },
      {
        name: 'POSTGRES_USER / POSTGRES_PASSWORD / POSTGRES_DB',
        valueHint: 'silo (defaults in .env.example)',
        file: '.env',
      },
    ],
    keyFiles: [
      'backend/requirements.txt',
      'backend/app/main.py',
      'backend/app/contexts/notes/domain/',
      'docker-compose.yml',
    ],
    setupSteps: [
      {
        title: 'Start PostgreSQL & install Python dependencies',
        snippetLabel: 'PowerShell',
        snippet: `docker compose up -d postgres
cd backend
pip install -r requirements.txt`,
      },
      {
        title: 'Create typed app settings with pydantic-settings',
        snippetLabel: 'backend/app/core/config.py',
        snippet: `from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str = "postgresql+psycopg://silo:silo@localhost:5432/silo"
    langfuse_public_key: str | None = None
    langfuse_secret_key: str | None = None
    langfuse_base_url: str = "https://cloud.langfuse.com"

settings = Settings()`,
      },
      {
        title: 'Define pure Pydantic domain models per bounded context',
        snippetLabel: 'backend/app/contexts/notes/domain/models.py',
        snippet: `from datetime import datetime
from uuid import UUID, uuid4
from pydantic import BaseModel, ConfigDict, Field

class NoteTitle(BaseModel):
    model_config = ConfigDict(frozen=True)
    value: str = Field(min_length=1, max_length=120)

class Note(BaseModel):
    id: UUID = Field(default_factory=uuid4)
    title: NoteTitle
    body: str
    created_at: datetime`,
        note: 'Keep domain/ strictly free of FastAPI, SQLAlchemy, and LLM imports so business rules stay trivially unit-testable.',
      },
      {
        title: 'Expose thin FastAPI routers and run the API',
        snippetLabel: 'PowerShell',
        snippet: `cd backend
uvicorn app.main:app --reload`,
        note: 'Verify http://localhost:8000/health and Swagger UI at http://localhost:8000/docs.',
      },
    ],
    gotchas: [
      'Never import directly across bounded contexts’ infra/ modules or database tables; communicate via domain events or app-layer contracts.',
      'Namespace Postgres tables by context schema (e.g., notes.items) rather than sharing public.',
    ],
  },
  {
    id: 'langfuse',
    slot: 4,
    title: 'Langfuse Observability',
    category: 'Internal Tools',
    status: 'Live',
    summary:
      'End-to-end Langfuse v4 tracing across both the LangGraph JS agent and FastAPI backend.',
    details:
      'OpenTelemetry spans and LangChain callbacks capture model calls, token usage, latency, and session metadata automatically, with PII redaction and graceful shutdown hooks built in.',
    highlights: [
      'Langfuse v4 OpenTelemetry + LangChain CallbackHandler in the agent',
      'FastAPI lifespan startup/shutdown and request attribute propagation',
      'Automatic masking of sensitive fields and email addresses',
    ],
    links: [
      {
        label: 'Langfuse Observability Docs',
        url: 'https://langfuse.com/docs/observability/overview',
      },
      {
        label: 'Tracing Best Practices',
        url: 'https://langfuse.com/docs/observability/best-practices',
      },
      {
        label: 'Langfuse Skills Repo',
        url: 'https://github.com/langfuse/skills',
      },
    ],
    skillPack: {
      command: 'npx skills add langfuse/skills --skill "langfuse"',
      repoUrl: 'https://github.com/langfuse/skills',
      description:
        'Guides Langfuse v4 tracing, OpenTelemetry setup, prompt management, and live trace audits.',
      included: true,
    },
    envVars: [
      {
        name: 'LANGFUSE_PUBLIC_KEY',
        valueHint: 'pk-lf-silo-local (pre-wired for local self-hosted profile)',
        file: '.env & frontend/.env',
      },
      {
        name: 'LANGFUSE_SECRET_KEY',
        valueHint: 'sk-lf-silo-local (pre-wired for local self-hosted profile)',
        file: '.env & frontend/.env',
      },
      {
        name: 'LANGFUSE_BASE_URL',
        valueHint: 'http://localhost:3000 (local self-hosted Langfuse UI)',
        file: '.env & frontend/.env',
      },
    ],
    keyFiles: [
      'copilotkit/package.json',
      'copilotkit/src/tracing.ts',
      'backend/app/core/observability.py',
      'backend/app/main.py',
      '.agents/skills/langfuse/SKILL.md',
    ],
    setupSteps: [
      {
        title: 'Start optional self-hosted Langfuse with headless local keys',
        snippetLabel: 'PowerShell + frontend/.env',
        snippet: `# Start local open-source Langfuse stack on http://localhost:3000
docker compose --profile langfuse up -d

# In frontend/.env (matches headless-init defaults):
LANGFUSE_PUBLIC_KEY=pk-lf-silo-local
LANGFUSE_SECRET_KEY=sk-lf-silo-local
LANGFUSE_BASE_URL=http://localhost:3000`,
        note: 'Headless initialization automatically creates the local org, project, admin user (admin@silo.local / silo-local-pass), and API key pair—zero cloud account required.',
      },
      {
        title: 'Pin compatible Langfuse v4 + OpenTelemetry packages (JS agent)',
        snippetLabel: 'copilotkit/package.json',
        snippet: `"@langfuse/langchain": "^4.0.0",
"@langfuse/otel": "^4.0.0",
"@opentelemetry/api": "^1.9.0",
"@opentelemetry/exporter-trace-otlp-http": ">=0.202.0 <0.300.0",
"@opentelemetry/sdk-node": ">=0.202.0 <0.300.0"`,
      },
      {
        title: 'Initialize LangfuseSpanProcessor and attach CallbackHandler',
        snippetLabel: 'copilotkit/src/tracing.ts',
        snippet: `const sdk = new NodeSDK({ spanProcessors: [new LangfuseSpanProcessor()] });
sdk.start();

// Pass into model/graph invocation config:
const tracedConfig = {
  ...config,
  callbacks: [new CallbackHandler()],
  metadata: {
    feature: 'copilot-chat',
    langfuse_tags: ['silo', 'copilotkit', 'langgraph-js'],
    langfuse_session_id: threadId,
  },
};`,
      },
      {
        title: 'Manage Langfuse client lifecycle & attributes in FastAPI',
        snippetLabel: 'backend/app/main.py + core/observability.py',
        snippet: `@asynccontextmanager
async def lifespan(_app: FastAPI):
    init_langfuse()   # calls get_client().auth_check() when configured
    yield
    shutdown_langfuse()  # flushes queued spans before process exit

# Inside API handlers:
with trace_request_context(feature="notes", user_id=user_id, session_id=session_id):
    ...`,
      },
      {
        title: 'Restart the agent & inspect your first live trace',
        snippetLabel: 'PowerShell',
        snippet: `cd copilotkit
npm run dev`,
        note: 'Send a message at http://localhost:4200, then check Langfuse -> Traces for model name, tokens, spans, and session grouping.',
      },
    ],
    gotchas: [
      'Keep @opentelemetry/sdk-node and @opentelemetry/exporter-trace-otlp-http under <0.300.0 so they stay compatible with @opentelemetry/api ^1.9.0.',
      'Always call shutdown() / flush() on exit (FastAPI lifespan + SIGTERM/SIGINT) or buffered spans are dropped.',
      'Load environment variables BEFORE importing/initializing Langfuse clients.',
    ],
  },
  {
    id: 'streamlit',
    slot: 5,
    title: 'Streamlit Internal Console',
    category: 'Internal Tools',
    status: 'Live',
    summary:
      'Dedicated internal workbench for portfolio analytics, Copilot & Langfuse review, prompt testing, eval suites, and PostgreSQL inspection.',
    details:
      'Multipage Streamlit console backed by PostgreSQL 19 and FastAPI so you can monitor quantitative traffic/latency metrics alongside qualitative CopilotChat reviews, run live prompt experiments against Ollama or Docker Model Runner, and inspect domain events without cluttering the Angular UI.',
    highlights: [
      'Portfolio overview & Copilot/Langfuse analytics combining quantitative KPIs with qualitative review drawers',
      'Live prompt lab & eval workbench with configurable Ollama / Docker Model Runner endpoints',
      'Read-only PostgreSQL 19 schema browser, domain event stream, and SQL runner',
    ],
    links: [
      {
        label: 'Streamlit Docs',
        url: 'https://docs.streamlit.io/',
      },
      {
        label: 'Streamlit Agent Skills Repo',
        url: 'https://github.com/streamlit/agent-skills',
      },
    ],
    skillPack: {
      command:
        'npx skills add streamlit/agent-skills -s developing-with-streamlit',
      repoUrl: 'https://github.com/streamlit/agent-skills',
      description:
        'Loads version-matched Streamlit docs, multipage dashboard templates, and caching best practices.',
      included: true,
    },
    envVars: [
      {
        name: 'API_BASE_URL',
        valueHint: 'http://localhost:8000 (or http://backend:8000 in Docker)',
        file: '.env / docker-compose.yml',
      },
      {
        name: 'DATABASE_URL',
        valueHint: 'postgresql+psycopg://silo:silo@localhost:5432/silo',
        file: '.env / docker-compose.yml',
      },
      {
        name: 'OPENAI_BASE_URL / COPILOTKIT_AGENT_MODEL',
        valueHint: 'http://localhost:11434/v1 (Ollama) or :12434/engines/v1 (Docker Model Runner)',
        file: '.env / docker-compose.yml',
      },
    ],
    keyFiles: [
      'streamlit/app.py',
      'streamlit/.streamlit/config.toml',
      'streamlit/app_pages/',
      'streamlit/utils/db.py',
      'streamlit/utils/llm.py',
      'backend/app/seed.py',
      'docker-compose.yml',
    ],
    setupSteps: [
      {
        title: 'Copy environment defaults & start PostgreSQL 19 + FastAPI',
        snippetLabel: 'PowerShell',
        snippet: `cp .env.example .env
docker compose up -d postgres backend`,
      },
      {
        title: 'Seed realistic portfolio telemetry & eval datasets',
        snippetLabel: 'PowerShell',
        snippet: `cd backend
python -m app.seed`,
        note: 'Safe to re-run (idempotent). Pass --force to wipe and regenerate fresh 14-day portfolio data.',
      },
      {
        title: 'Run the multipage Streamlit Internal Console',
        snippetLabel: 'PowerShell',
        snippet: `# Local (:8501)
cd streamlit
pip install -r requirements.txt
streamlit run app.py

# Or full stack via Docker Compose
docker compose up --build`,
      },
    ],
    gotchas: [
      'Pages live in streamlit/app_pages/ using st.navigation + st.Page rather than the legacy pages/ directory.',
      'PostgreSQL 18+ Docker images mount the data volume at /var/lib/postgresql instead of /var/lib/postgresql/data.',
      'Use st.connection("sql", ...) for cached Postgres reads and parameterized queries for writes.',
    ],
  },
];

export const SILO_SLOT_COUNT = new Set(
  SILO_FUNCTIONALITIES.map((item) => item.slot),
).size;

export function formatSlotNumber(n: number): string {
  return String(n).padStart(2, '0');
}

export function formatFunctionalityIndex(item: SiloFunctionality): string {
  return `${formatSlotNumber(item.slot)}${item.variant ?? ''}`;
}

export function findFunctionalityById(id: string | null): SiloFunctionality | undefined {
  if (!id) {
    return undefined;
  }
  return SILO_FUNCTIONALITIES.find((item) => item.id === id);
}
