import { SystemMessage } from '@langchain/core/messages';
import type { RunnableConfig } from '@langchain/core/runnables';
import { END, START, StateGraph } from '@langchain/langgraph';
import { ChatOpenAI } from '@langchain/openai';
import {
  CopilotKitStateAnnotation,
  convertActionsToDynamicStructuredTools,
} from '@copilotkit/sdk-js/langgraph';

import { ensureLangfuseInitialized, withLangfuseTracing } from './tracing.js';

ensureLangfuseInitialized();

const AgentStateAnnotation = CopilotKitStateAnnotation;
export type AgentState = typeof AgentStateAnnotation.State;

const BASE_SYSTEM_PROMPT = [
  'You are a helpful, concise assistant for the Silo application.',
  'Always inspect the application context provided below before asking the user for details that are already present.',
  'When the user asks for a summary or structured overview, call the `show_summary_card` tool when it is available.',
].join(' ');

function buildSystemPrompt(state: AgentState): string {
  const contextEntries = state.copilotkit?.context ?? [];
  if (contextEntries.length === 0) {
    return BASE_SYSTEM_PROMPT;
  }

  const formattedContext = contextEntries
    .map((item) => `- ${item.description}: ${item.value}`)
    .join('\n');

  return `${BASE_SYSTEM_PROMPT}\n\nCurrent application context:\n${formattedContext}`;
}

function createChatModel(): ChatOpenAI {
  const modelId =
    process.env['COPILOTKIT_AGENT_MODEL'] || 'ai/qwen3:8b-q8_0';
  const baseURL =
    process.env['OPENAI_BASE_URL'] || 'http://localhost:12434/engines/v1';
  const apiKey = process.env['OPENAI_API_KEY'] || 'not-needed';

  return new ChatOpenAI({
    model: modelId,
    apiKey,
    temperature: 0.2,
    configuration: {
      baseURL,
    },
  });
}

function detectProvider(baseURL: string): string {
  if (baseURL.includes('11434')) return 'ollama';
  if (baseURL.includes('12434')) return 'docker-model-runner';
  return 'openai-compatible';
}

function extractContextMeta(state: AgentState): {
  route: string;
  activeFunctionality: string | null;
} {
  for (const entry of state.copilotkit?.context ?? []) {
    try {
      const parsed = JSON.parse(entry.value) as {
        currentRoute?: unknown;
        activeFunctionality?: { id?: unknown } | null;
      };
      if (typeof parsed.currentRoute === 'string') {
        return {
          route: parsed.currentRoute,
          activeFunctionality:
            parsed.activeFunctionality &&
            typeof parsed.activeFunctionality.id === 'string'
              ? parsed.activeFunctionality.id
              : null,
        };
      }
    } catch {
      // Ignore non-JSON context entries.
    }
  }
  return { route: '/', activeFunctionality: null };
}

function extractLastUserText(state: AgentState): string {
  for (let i = state.messages.length - 1; i >= 0; i -= 1) {
    const msg = state.messages[i];
    if (msg._getType() === 'human') {
      return typeof msg.content === 'string'
        ? msg.content
        : JSON.stringify(msg.content);
    }
  }
  return '(empty message)';
}

function recordChatTelemetry(payload: Record<string, unknown>): void {
  const apiBaseUrl = process.env['API_BASE_URL'] || 'http://localhost:8000';
  void fetch(`${apiBaseUrl}/api/telemetry/chat-interactions`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
    signal: AbortSignal.timeout(2500),
  }).catch(() => undefined);
}

async function chatNode(state: AgentState, config?: RunnableConfig) {
  const modelId =
    process.env['COPILOTKIT_AGENT_MODEL'] || 'ai/qwen3:8b-q8_0';
  const baseURL =
    process.env['OPENAI_BASE_URL'] || 'http://localhost:12434/engines/v1';
  const model = createChatModel();
  const frontendTools = convertActionsToDynamicStructuredTools(
    state.copilotkit?.actions ?? [],
  );

  const runnableModel =
    frontendTools.length > 0 && model.bindTools
      ? model.bindTools(frontendTools)
      : model;

  const tracedConfig = withLangfuseTracing(config);
  const configurable = (config?.configurable ?? {}) as Record<string, unknown>;
  const threadId =
    typeof configurable['thread_id'] === 'string'
      ? configurable['thread_id']
      : 'local-thread';
  const { route, activeFunctionality } = extractContextMeta(state);
  const userMessage = extractLastUserText(state);
  const startedAt = Date.now();

  try {
    const response = await runnableModel.invoke(
      [new SystemMessage({ content: buildSystemPrompt(state) }), ...state.messages],
      tracedConfig,
    );

    const latencyMs = Date.now() - startedAt;
    const usage = response.usage_metadata;
    const toolCalls = Array.isArray(response.tool_calls)
      ? response.tool_calls.map((tc) => tc.name).filter(Boolean)
      : [];
    const responseText =
      typeof response.content === 'string'
        ? response.content
        : JSON.stringify(response.content);

    recordChatTelemetry({
      session_id: threadId,
      thread_id: threadId,
      route,
      active_functionality: activeFunctionality,
      user_message: userMessage,
      assistant_response: responseText,
      model: modelId,
      provider: detectProvider(baseURL),
      prompt_tokens: usage?.input_tokens ?? 0,
      completion_tokens: usage?.output_tokens ?? 0,
      total_tokens: usage?.total_tokens ?? 0,
      latency_ms: latencyMs,
      tool_calls: toolCalls,
      status: 'success',
    });

    return { messages: [response] };
  } catch (error) {
    recordChatTelemetry({
      session_id: threadId,
      thread_id: threadId,
      route,
      active_functionality: activeFunctionality,
      user_message: userMessage,
      assistant_response: '',
      model: modelId,
      provider: detectProvider(baseURL),
      latency_ms: Date.now() - startedAt,
      status: 'error',
      error_message: error instanceof Error ? error.message : String(error),
    });
    throw error;
  }
}

// Compiled without a custom checkpointer: @langchain/langgraph-cli supplies persistence at runtime.
export const graph = new StateGraph(AgentStateAnnotation)
  .addNode('chat_node', chatNode)
  .addEdge(START, 'chat_node')
  .addEdge('chat_node', END)
  .compile();
