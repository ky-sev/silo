import type { RunnableConfig } from '@langchain/core/runnables';
import { CallbackHandler } from '@langfuse/langchain';
import { LangfuseSpanProcessor } from '@langfuse/otel';
import { NodeSDK } from '@opentelemetry/sdk-node';

let sdkStarted = false;
let otelSdk: NodeSDK | null = null;

function isLangfuseConfigured(): boolean {
  return Boolean(
    process.env['LANGFUSE_PUBLIC_KEY'] && process.env['LANGFUSE_SECRET_KEY'],
  );
}

/**
 * Initialize OpenTelemetry with LangfuseSpanProcessor once per process.
 * Runs as a safe no-op when LANGFUSE_PUBLIC_KEY / LANGFUSE_SECRET_KEY are unset.
 */
export function ensureLangfuseInitialized(): boolean {
  if (!isLangfuseConfigured()) {
    return false;
  }

  if (sdkStarted) {
    return true;
  }

  const baseUrl =
    process.env['LANGFUSE_BASE_URL'] || process.env['LANGFUSE_HOST'];

  const spanProcessor = new LangfuseSpanProcessor(
    baseUrl ? { baseUrl } : undefined,
  );

  otelSdk = new NodeSDK({
    spanProcessors: [spanProcessor],
  });

  otelSdk.start();
  sdkStarted = true;

  const shutdown = async () => {
    if (otelSdk) {
      await otelSdk.shutdown().catch(() => undefined);
    }
  };

  process.once('SIGTERM', () => {
    void shutdown();
  });
  process.once('SIGINT', () => {
    void shutdown();
  });

  return true;
}

/**
 * Attach Langfuse v4 LangChain CallbackHandler and structured metadata
 * (session_id, user_id, feature, tags) to a LangGraph RunnableConfig.
 */
export function withLangfuseTracing(config?: RunnableConfig): RunnableConfig {
  if (!ensureLangfuseInitialized()) {
    return config ?? {};
  }

  const handler = new CallbackHandler();
  const existingCallbacks = Array.isArray(config?.callbacks)
    ? config.callbacks
    : [];

  const configurable = (config?.configurable ?? {}) as Record<string, unknown>;
  const threadId =
    typeof configurable['thread_id'] === 'string'
      ? configurable['thread_id']
      : undefined;
  const userId =
    typeof configurable['user_id'] === 'string'
      ? configurable['user_id']
      : undefined;

  return {
    ...config,
    callbacks: [...existingCallbacks, handler],
    metadata: {
      ...(config?.metadata ?? {}),
      feature: 'copilot-chat',
      langfuse_tags: ['silo', 'copilotkit', 'langgraph-js'],
      ...(threadId ? { langfuse_session_id: threadId } : {}),
      ...(userId ? { langfuse_user_id: userId } : {}),
    },
  };
}
