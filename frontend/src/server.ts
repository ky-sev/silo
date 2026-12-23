import {
  AngularNodeAppEngine,
  createNodeRequestHandler,
  isMainModule,
  writeResponseToNodeResponse,
} from '@angular/ssr/node';
import {
  CopilotKitIntelligence,
  CopilotRuntime,
} from '@copilotkit/runtime/v2';
import { createCopilotExpressHandler } from '@copilotkit/runtime/v2/express';
import { LangGraphAgent } from '@copilotkit/runtime/langgraph';
import express from 'express';
import { existsSync } from 'node:fs';
import { join } from 'node:path';

// Load local .env file when present (Node 22+/24 built-in, no extra package needed).
for (const candidate of [
  join(process.cwd(), '.env'),
  join(import.meta.dirname, '../../.env'),
]) {
  if (existsSync(candidate)) {
    try {
      process.loadEnvFile(candidate);
    } catch {
      // Ignore if already loaded or unreadable in managed environments.
    }
    break;
  }
}

const browserDistFolder = join(import.meta.dirname, '../browser');

const app = express();
const angularApp = new AngularNodeAppEngine();

const langGraphAgent = new LangGraphAgent({
  deploymentUrl:
    process.env['LANGGRAPH_DEPLOYMENT_URL'] || 'http://localhost:8123',
  graphId: 'sample_agent',
});

const intelligenceApiKey = process.env['CPK_INTELLIGENCE_API_KEY'];

const runtime = intelligenceApiKey
  ? new CopilotRuntime({
      agents: { default: langGraphAgent },
      intelligence: new CopilotKitIntelligence({
        apiKey: intelligenceApiKey,
      }),
      // Single-user local development identity; replace with verified session auth before production.
      identifyUser: (request) => ({
        id: request.headers.get('x-user-id') ?? 'local-user',
        name: request.headers.get('x-user-name') ?? 'Local User',
      }),
    })
  : new CopilotRuntime({
      agents: { default: langGraphAgent },
    });

/**
 * Proxy telemetry events to the FastAPI backend (non-blocking fallback when backend is offline).
 */
const apiBaseUrl = process.env['API_BASE_URL'] || 'http://localhost:8000';
app.use('/api/telemetry', express.json(), async (req, res) => {
  try {
    const targetUrl = `${apiBaseUrl}/api/telemetry${req.url}`;
    const upstream = await fetch(targetUrl, {
      method: req.method,
      headers: { 'Content-Type': 'application/json' },
      body:
        req.method !== 'GET' && req.method !== 'HEAD'
          ? JSON.stringify(req.body ?? {})
          : undefined,
      signal: AbortSignal.timeout(3000),
    });
    const text = await upstream.text();
    res
      .status(upstream.status)
      .type(upstream.headers.get('content-type') || 'application/json')
      .send(text);
  } catch {
    res.status(202).json({ status: 'queued_offline' });
  }
});

/**
 * Live local stack status probe for the Overview page.
 */
interface ServiceProbe {
  id: string;
  slotCode: string;
  name: string;
  state: 'online' | 'degraded' | 'offline' | 'unconfigured';
  statusLabel: string;
  detail: string;
  endpoint: string;
  guideId: string;
  externalUrl?: string;
  externalLabel?: string;
}

const PROBE_TIMEOUT_MS = 1500;

function extractPortLabel(url: string, fallback: string): string {
  try {
    const parsed = new URL(url);
    return parsed.port ? `:${parsed.port}` : parsed.host;
  } catch {
    return fallback;
  }
}

async function probeFastApi(baseUrl: string): Promise<{
  probe: ServiceProbe;
  langfuseConfigured: boolean;
}> {
  const endpoint = extractPortLabel(baseUrl, ':8000');
  const docsUrl = process.env['PUBLIC_API_DOCS_URL'] || 'http://localhost:8000/docs';
  try {
    const res = await fetch(`${baseUrl.replace(/\/+$/, '')}/health`, {
      signal: AbortSignal.timeout(PROBE_TIMEOUT_MS),
    });
    if (res.ok) {
      const data = (await res.json()) as {
        status?: string;
        database?: { connected?: boolean; detail?: string };
        langfuse_configured?: boolean;
      };
      const dbConnected = data.database?.connected === true;
      return {
        probe: {
          id: 'fastapi',
          slotCode: '03',
          name: 'FastAPI + Postgres',
          state: dbConnected ? 'online' : 'degraded',
          statusLabel: dbConnected ? 'Online' : 'Degraded',
          detail: dbConnected ? 'API healthy · DB connected' : 'API up · DB unreachable',
          endpoint,
          guideId: 'pydantic',
          externalUrl: docsUrl,
          externalLabel: 'Swagger docs',
        },
        langfuseConfigured: data.langfuse_configured === true,
      };
    }
  } catch {
    // Offline or timed out
  }
  return {
    probe: {
      id: 'fastapi',
      slotCode: '03',
      name: 'FastAPI + Postgres',
      state: 'offline',
      statusLabel: 'Offline',
      detail: 'Start backend on :8000',
      endpoint,
      guideId: 'pydantic',
    },
    langfuseConfigured: false,
  };
}

async function probeLangGraph(deploymentUrl: string): Promise<ServiceProbe> {
  const endpoint = extractPortLabel(deploymentUrl, ':8123');
  try {
    const res = await fetch(`${deploymentUrl.replace(/\/+$/, '')}/ok`, {
      signal: AbortSignal.timeout(PROBE_TIMEOUT_MS),
    });
    if (res.ok || res.status < 500) {
      return {
        id: 'langgraph',
        slotCode: '01',
        name: 'LangGraph Agent',
        state: 'online',
        statusLabel: 'Online',
        detail: 'CopilotKit runtime reachable',
        endpoint,
        guideId: 'copilotkit',
      };
    }
  } catch {
    // Offline or timed out
  }
  return {
    id: 'langgraph',
    slotCode: '01',
    name: 'LangGraph Agent',
    state: 'offline',
    statusLabel: 'Offline',
    detail: 'Run npm run dev in frontend/agent',
    endpoint,
    guideId: 'copilotkit',
  };
}

async function probeLocalLlm(): Promise<ServiceProbe> {
  const baseUrl =
    process.env['OPENAI_BASE_URL'] || 'http://localhost:12434/engines/v1';
  const configuredModel =
    process.env['COPILOTKIT_AGENT_MODEL'] || 'ai/qwen3:8b-q8_0';
  const isOllama = baseUrl.includes('11434');
  const provider = isOllama ? 'Ollama' : 'Docker Model Runner';
  const slotCode = isOllama ? '02b' : '02a';
  const guideId = isOllama ? 'local-ollama' : 'local-llm-docker';
  const endpoint = extractPortLabel(baseUrl, isOllama ? ':11434' : ':12434');

  try {
    const res = await fetch(`${baseUrl.replace(/\/+$/, '')}/models`, {
      signal: AbortSignal.timeout(PROBE_TIMEOUT_MS),
    });
    if (res.ok) {
      const data = (await res.json()) as { data?: Array<{ id?: string }> };
      const count = Array.isArray(data.data) ? data.data.length : 0;
      return {
        id: 'local-llm',
        slotCode,
        name: `Local LLM (${provider})`,
        state: 'online',
        statusLabel: 'Online',
        detail:
          count > 0
            ? `${configuredModel} (${count} available)`
            : configuredModel,
        endpoint,
        guideId,
      };
    }
  } catch {
    // Offline or timed out
  }

  return {
    id: 'local-llm',
    slotCode,
    name: `Local LLM (${provider})`,
    state: 'offline',
    statusLabel: 'Offline',
    detail: `Configured: ${configuredModel}`,
    endpoint,
    guideId,
  };
}

async function probeStreamlit(streamlitUrl: string): Promise<ServiceProbe> {
  const endpoint = extractPortLabel(streamlitUrl, ':8501');
  const publicUrl =
    process.env['PUBLIC_STREAMLIT_URL'] || 'http://localhost:8501';
  try {
    const res = await fetch(`${streamlitUrl.replace(/\/+$/, '')}/_stcore/health`, {
      signal: AbortSignal.timeout(PROBE_TIMEOUT_MS),
    });
    if (res.ok) {
      return {
        id: 'streamlit',
        slotCode: '05',
        name: 'Streamlit Console',
        state: 'online',
        statusLabel: 'Online',
        detail: 'Prompt Lab · Evals · DB Inspector',
        endpoint,
        guideId: 'streamlit',
        externalUrl: publicUrl,
        externalLabel: 'Open console',
      };
    }
  } catch {
    // Offline or timed out
  }
  return {
    id: 'streamlit',
    slotCode: '05',
    name: 'Streamlit Console',
    state: 'offline',
    statusLabel: 'Offline',
    detail: 'Run streamlit run app.py',
    endpoint,
    guideId: 'streamlit',
  };
}

const langGraphUrl =
  process.env['LANGGRAPH_DEPLOYMENT_URL'] || 'http://localhost:8123';
const streamlitUrl = process.env['STREAMLIT_URL'] || 'http://localhost:8501';

app.get('/api/status', async (_req, res) => {
  const [fastApiResult, langGraph, localLlm, streamlit] = await Promise.all([
    probeFastApi(apiBaseUrl),
    probeLangGraph(langGraphUrl),
    probeLocalLlm(),
    probeStreamlit(streamlitUrl),
  ]);

  const envLangfuseConfigured = Boolean(
    process.env['LANGFUSE_PUBLIC_KEY'] && process.env['LANGFUSE_SECRET_KEY'],
  );
  const langfuseReady = envLangfuseConfigured || fastApiResult.langfuseConfigured;
  const langfuseHost = (() => {
    try {
      return new URL(
        process.env['LANGFUSE_BASE_URL'] || 'https://cloud.langfuse.com',
      ).host;
    } catch {
      return 'cloud.langfuse.com';
    }
  })();

  const langfuse: ServiceProbe = {
    id: 'langfuse',
    slotCode: '04',
    name: 'Langfuse Tracing',
    state: langfuseReady ? 'online' : 'unconfigured',
    statusLabel: langfuseReady ? 'Configured' : 'Unconfigured',
    detail: langfuseReady
      ? 'Trace export enabled'
      : 'Add Langfuse keys in .env to trace',
    endpoint: langfuseHost,
    guideId: 'langfuse',
  };

  res.setHeader('Cache-Control', 'no-store');
  res.json({
    checkedAt: new Date().toISOString(),
    services: [langGraph, localLlm, fastApiResult.probe, langfuse, streamlit],
  });
});

/**
 * Mount CopilotKit Runtime on the full /api/copilotkit subtree.
 */
app.use(
  createCopilotExpressHandler({
    runtime,
    basePath: '/api/copilotkit',
  }),
);

/**
 * Serve static files from /browser
 */
app.use(
  express.static(browserDistFolder, {
    maxAge: '1y',
    index: false,
    redirect: false,
  }),
);

/**
 * Handle all other requests by rendering the Angular application.
 */
app.use((req, res, next) => {
  angularApp
    .handle(req)
    .then((response) =>
      response ? writeResponseToNodeResponse(response, res) : next(),
    )
    .catch(next);
});

/**
 * Start the server if this module is the main entry point, or it is ran via PM2.
 * The server listens on the port defined by the `PORT` environment variable, or defaults to 4000.
 */
if (isMainModule(import.meta.url) || process.env['pm_id']) {
  const port = process.env['PORT'] || 4000;
  app.listen(port, (error) => {
    if (error) {
      throw error;
    }

    console.log(`Node Express server listening on http://localhost:${port}`);
  });
}

/**
 * Request handler used by the Angular CLI (for dev-server and during build) or Firebase Cloud Functions.
 */
export const reqHandler = createNodeRequestHandler(app);
