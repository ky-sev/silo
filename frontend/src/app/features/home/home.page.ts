import {
  ChangeDetectionStrategy,
  Component,
  DestroyRef,
  inject,
  signal,
} from '@angular/core';
import { RouterLink } from '@angular/router';

import { AssistantUiService } from '../../core/assistant-ui.service';
import {
  formatSlotNumber,
  SILO_FUNCTIONALITIES,
  SILO_SLOT_COUNT,
} from '../../core/silo-functionalities';
import { CodeCardComponent } from '../../shared/code-card.component';
import { StackStatusComponent } from './stack-status.component';

interface StackLayerNode {
  readonly code: string;
  readonly role: string;
  readonly title: string;
  readonly summary: string;
  readonly flowNote: string;
  readonly links: readonly { readonly label: string; readonly guideId: string }[];
}

interface StarterPrompt {
  readonly id: string;
  readonly label: string;
  readonly prompt: string;
}

const STACK_LAYERS: readonly StackLayerNode[] = [
  {
    code: '01',
    role: 'Interface & Agent',
    title: 'Angular + CopilotKit',
    summary: 'Browser UI, live app context, and inline generative cards over AG-UI.',
    flowNote: 'Calls local LLM & backend',
    links: [{ label: 'Guide 01', guideId: 'copilotkit' }],
  },
  {
    code: '02a/b',
    role: 'Local Inference',
    title: 'Swappable Local LLM',
    summary: 'OpenAI-compatible local model endpoint—pick Docker Model Runner or Ollama.',
    flowNote: 'Serves chat & tool calls',
    links: [
      { label: '02a Docker', guideId: 'local-llm-docker' },
      { label: '02b Ollama', guideId: 'local-ollama' },
    ],
  },
  {
    code: '03',
    role: 'Backend & Storage',
    title: 'FastAPI + Postgres',
    summary: 'Pydantic domain models, typed settings, and isolated Postgres schemas.',
    flowNote: 'Telemetry, evals & APIs',
    links: [{ label: 'Guide 03', guideId: 'pydantic' }],
  },
  {
    code: '04',
    role: 'Observability',
    title: 'Langfuse Tracing',
    summary: 'OpenTelemetry spans and LangChain callbacks across agent and API runs.',
    flowNote: 'Captures tokens & latency',
    links: [{ label: 'Guide 04', guideId: 'langfuse' }],
  },
  {
    code: '05',
    role: 'Internal Workbench',
    title: 'Streamlit Console',
    summary: 'Prompt Lab, eval runs, and direct Postgres/event inspection on :8501.',
    flowNote: 'Inspects API & DB state',
    links: [{ label: 'Guide 05', guideId: 'streamlit' }],
  },
];

const QUICKSTART_SNIPPET = `# Full stack (Postgres, FastAPI, Angular, Streamlit)
docker compose up --build

# Or run the Angular UI + LangGraph JS agent locally
cd frontend/agent && npm run dev
cd frontend && npm start`;

const STARTER_PROMPTS: readonly StarterPrompt[] = [
  {
    id: 'stack-summary',
    label: 'Generative UI card',
    prompt: 'Summarize the active Silo stack in a summary card.',
  },
  {
    id: 'compare-llm',
    label: 'Compare 02a vs 02b',
    prompt: 'Compare 02a Docker Model Runner vs 02b Ollama setup.',
  },
  {
    id: 'langfuse-env',
    label: 'Tracing config',
    prompt: 'Which environment variables do I need to enable Langfuse tracing?',
  },
];

@Component({
  selector: 'app-home-page',
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [RouterLink, CodeCardComponent, StackStatusComponent],
  template: `
    <section class="hero" aria-labelledby="overview-heading">
      <div class="hero__eyebrow silo-mono">
        <span>№ 00 — Local Sandbox</span>
        <span class="hero__count">
          {{ formatSlot(slotCount) }} Layers · {{ formatSlot(guideCount) }} Guides
        </span>
      </div>

      <h1 id="overview-heading" class="hero__title">
        A local-first sandbox for full-stack AI.
      </h1>

      <div class="hero__grid">
        <p class="hero__subtitle">
          Silo is a hands-on workbench for running local models, agent UIs,
          observability, and typed backends together—each piece wired up,
          documented, and runnable on your own machine.
        </p>

        <div class="hero__actions">
          <button
            type="button"
            class="primary-btn silo-mono"
            (click)="openAssistant()"
          >
            Open assistant
            <span aria-hidden="true">↗</span>
          </button>

          <a routerLink="/functionalities" class="secondary-link silo-mono">
            Browse setup guides
            <span aria-hidden="true">→</span>
          </a>
        </div>
      </div>
    </section>

    <app-stack-status />

    <section class="block" aria-labelledby="architecture-heading">
      <div class="section-header">
        <div class="section-header__label">
          <span class="section-index silo-mono" aria-hidden="true">§ 02</span>
          <h2 id="architecture-heading" class="section-title">
            How the 5 Layers Wire Together
          </h2>
        </div>

        <a routerLink="/functionalities" class="section-link silo-mono">
          Full setup index <span aria-hidden="true">→</span>
        </a>
      </div>

      <div class="schematic-wrap">
        <ol class="schematic-list silo-sheet">
          @for (layer of stackLayers; track layer.code; let last = $last) {
            <li class="schematic-node">
              <div class="schematic-node__head">
                <span class="schematic-node__code">{{ layer.code }}</span>
                <span class="schematic-node__role silo-mono">{{ layer.role }}</span>
              </div>

              <h3 class="schematic-node__title">{{ layer.title }}</h3>
              <p class="schematic-node__summary">{{ layer.summary }}</p>

              <div class="schematic-node__foot">
                <span class="schematic-node__flow silo-mono">
                  {{ layer.flowNote }}
                  @if (!last) {
                    <span aria-hidden="true">→</span>
                  }
                </span>

                <div class="schematic-node__links">
                  @for (link of layer.links; track link.guideId) {
                    <a
                      [routerLink]="['/functionalities', link.guideId]"
                      class="tile-link silo-mono"
                    >
                      {{ link.label }} <span aria-hidden="true">→</span>
                    </a>
                  }
                </div>
              </div>
            </li>
          }
        </ol>
      </div>
    </section>

    <section class="block block--last" aria-labelledby="quickstart-heading">
      <div class="section-header">
        <div class="section-header__label">
          <span class="section-index silo-mono" aria-hidden="true">§ 03</span>
          <h2 id="quickstart-heading" class="section-title">Quickstart &amp; Try It</h2>
        </div>
      </div>

      <div class="quickstart-grid">
        <div class="silo-sheet quickstart-panel">
          <h3 class="panel-title">Start locally</h3>
          <p class="panel-desc">
            Boot the containerized stack with Docker Compose, or run the Angular UI
            and LangGraph agent directly during local iteration.
          </p>

          <app-code-card
            [code]="quickstartSnippet"
            label="PowerShell / Terminal"
            copySubject="quickstart commands"
            regionLabel="Quickstart commands for running Silo locally"
          />
        </div>

        <div class="silo-sheet quickstart-panel">
          <div class="panel-top">
            <div>
              <h3 class="panel-title">Try the assistant</h3>
              <p class="panel-desc">
                Click a starter prompt to copy it and open the live CopilotKit popup.
              </p>
            </div>
            <span class="prompt-feedback silo-mono" role="status">
              {{ promptFeedback() }}
            </span>
          </div>

          <ul class="prompt-list">
            @for (item of starterPrompts; track item.id) {
              <li>
                <button
                  type="button"
                  class="prompt-btn"
                  (click)="tryPrompt(item)"
                >
                  <span class="prompt-btn__label silo-mono">{{ item.label }}</span>
                  <span class="prompt-btn__text">“{{ item.prompt }}”</span>
                  <span class="prompt-btn__action silo-mono" aria-hidden="true">
                    Copy &amp; open ↗
                  </span>
                </button>
              </li>
            }
          </ul>
        </div>
      </div>
    </section>
  `,
  styles: `
    .hero {
      padding-block-end: 2.5rem;
      margin-block-end: 2.5rem;
      border-block-end: 2px solid var(--silo-border-strong);
    }

    .hero__eyebrow {
      display: flex;
      flex-wrap: wrap;
      justify-content: space-between;
      gap: 0.5rem 1rem;
      padding-block-end: 0.75rem;
      margin-block-end: 1.5rem;
      border-block-end: 1px solid var(--silo-border-subtle);
      color: var(--silo-text-muted);
    }

    .hero__count,
    .section-index,
    .prompt-feedback {
      color: var(--silo-accent);
    }

    .hero__title {
      margin: 0 0 1.75rem;
      max-inline-size: 16ch;
      font-size: clamp(2.25rem, 1.3rem + 3.6vw, 3.75rem);
      font-weight: 700;
      line-height: 1.03;
      letter-spacing: -0.035em;
    }

    .hero__grid {
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(min(280px, 100%), 1fr));
      align-items: end;
      gap: 1.5rem 2rem;
    }

    .hero__subtitle {
      margin: 0;
      max-inline-size: 52ch;
      font-size: 1rem;
      line-height: 1.6;
      color: var(--silo-text-secondary);
    }

    .hero__actions {
      display: flex;
      flex-wrap: wrap;
      gap: 0.75rem;
    }

    .primary-btn,
    .secondary-link {
      display: inline-flex;
      align-items: center;
      gap: 0.6rem;
      min-block-size: var(--silo-target-size);
      padding: 0.75rem 1.25rem;
      text-decoration: none;
      cursor: pointer;
      transition: background-color 140ms ease, border-color 140ms ease, color 140ms ease;

      &:focus-visible {
        outline: 2px solid var(--silo-focus-ring);
        outline-offset: 3px;
      }

      @media (prefers-reduced-motion: no-preference) {
        &:active {
          scale: 0.98;
        }
      }
    }

    .primary-btn {
      border: 1px solid var(--silo-surface-primary);
      background: var(--silo-surface-primary);
      color: var(--silo-text-on-primary);

      &:hover {
        background: var(--silo-surface-primary-hover);
        border-color: var(--silo-surface-primary-hover);
        color: var(--silo-text-on-accent);
      }
    }

    .secondary-link {
      border: 1px solid var(--silo-border-strong);
      background: var(--silo-surface-card);
      color: var(--silo-text-primary);

      &:hover {
        background: var(--silo-surface-subtle);
        color: var(--silo-accent);
        border-color: var(--silo-accent);
      }
    }

    .block {
      margin-block-end: 2.75rem;
    }

    .block--last {
      margin-block-end: 0;
    }

    .section-header {
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      justify-content: space-between;
      gap: 0.5rem 1rem;
      margin-block-end: 1.25rem;
    }

    .section-header__label {
      display: inline-flex;
      align-items: baseline;
      gap: 0.5rem;
    }

    .section-title {
      margin: 0;
      font-size: 0.875rem;
      font-weight: 700;
      letter-spacing: 0.08em;
      text-transform: uppercase;
    }

    .section-link,
    .tile-link {
      display: inline-flex;
      align-items: center;
      gap: 0.3rem;
      min-block-size: var(--silo-target-size);
      color: var(--silo-text-primary);
      text-decoration: none;

      &:hover {
        color: var(--silo-accent);
        text-decoration: underline;
        text-underline-offset: 3px;
      }

      &:focus-visible {
        outline: 2px solid var(--silo-focus-ring);
        outline-offset: 2px;
      }
    }

    .tile-link {
      text-transform: none;
    }

    .schematic-wrap {
      container-type: inline-size;
    }

    .schematic-list {
      list-style: none;
      margin: 0;
      padding: 0;
      display: grid;
      grid-template-columns: 1fr;
    }

    .schematic-node {
      display: flex;
      flex-direction: column;
      padding: 1.1rem;
      background: var(--silo-surface-card);

      &:not(:last-child) {
        border-block-end: 1px solid var(--silo-border-subtle);
      }
    }

    @container (inline-size >= 54rem) {
      .schematic-list {
        grid-template-columns: repeat(5, minmax(0, 1fr));
      }

      .schematic-node {
        &:not(:last-child) {
          border-block-end: 0;
          border-inline-end: 1px solid var(--silo-border-subtle);
        }
      }
    }

    .schematic-node__head {
      display: flex;
      flex-direction: column;
      gap: 0.3rem;
      padding-block-end: 0.65rem;
      margin-block-end: 0.8rem;
      border-block-end: 2px solid var(--silo-border-strong);
    }

    .schematic-node__code {
      font-size: 1.45rem;
      font-weight: 700;
      line-height: 0.95;
      letter-spacing: -0.04em;
      font-variant-numeric: tabular-nums;
      color: var(--silo-accent);
    }

    .schematic-node__role,
    .schematic-node__flow,
    .prompt-btn__label {
      font-size: 0.65rem;
      color: var(--silo-text-muted);
    }

    .schematic-node__title {
      margin: 0 0 0.4rem;
      font-size: 0.975rem;
      font-weight: 700;
      line-height: 1.2;
      letter-spacing: -0.02em;
    }

    .schematic-node__summary {
      margin: 0 0 0.9rem;
      flex: 1;
      font-size: 0.84rem;
      line-height: 1.5;
      color: var(--silo-text-secondary);
    }

    .schematic-node__foot {
      display: flex;
      flex-direction: column;
      gap: 0.45rem;
      padding-block-start: 0.7rem;
      border-block-start: 1px solid var(--silo-border-subtle);
    }

    .schematic-node__links {
      display: flex;
      flex-wrap: wrap;
      gap: 0.2rem 0.75rem;
    }

    .quickstart-grid {
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(min(320px, 100%), 1fr));
      gap: 1rem;
    }

    .quickstart-panel {
      padding: 1.5rem;
      display: flex;
      flex-direction: column;
      gap: 1rem;
    }

    .panel-top {
      display: flex;
      flex-wrap: wrap;
      align-items: flex-start;
      justify-content: space-between;
      gap: 0.5rem 1rem;
    }

    .panel-title {
      margin: 0 0 0.35rem;
      font-size: 1.1rem;
      font-weight: 700;
      letter-spacing: -0.02em;
    }

    .panel-desc {
      margin: 0;
      font-size: 0.9rem;
      line-height: 1.55;
      color: var(--silo-text-secondary);
    }

    .prompt-list {
      list-style: none;
      margin: 0;
      padding: 0;
      display: flex;
      flex-direction: column;
      gap: 0.6rem;
    }

    .prompt-btn {
      inline-size: 100%;
      display: flex;
      flex-direction: column;
      align-items: flex-start;
      gap: 0.35rem;
      padding: 0.85rem 1rem;
      border: 1px solid var(--silo-border-subtle);
      border-inline-start: 3px solid var(--silo-border-strong);
      background: var(--silo-surface-card);
      color: var(--silo-text-primary);
      text-align: start;
      cursor: pointer;
      transition: background-color 140ms ease, border-color 140ms ease;

      &:hover {
        background: var(--silo-surface-subtle);
        border-inline-start-color: var(--silo-accent);

        .prompt-btn__action {
          color: var(--silo-accent);
        }
      }

      &:focus-visible {
        outline: 2px solid var(--silo-focus-ring);
        outline-offset: 2px;
      }
    }

    .prompt-btn__text {
      font-size: 0.925rem;
      line-height: 1.45;
    }

    .prompt-btn__action {
      font-size: 0.6875rem;
      color: var(--silo-text-secondary);
    }

    @media (forced-colors: active) {
      .primary-btn,
      .secondary-link,
      .schematic-list,
      .schematic-node,
      .prompt-btn {
        border-color: CanvasText;
      }
    }
  `,
})
export class HomePage {
  private readonly destroyRef = inject(DestroyRef);
  private readonly assistantUi = inject(AssistantUiService);

  protected readonly slotCount = SILO_SLOT_COUNT;
  protected readonly guideCount = SILO_FUNCTIONALITIES.length;
  protected readonly formatSlot = formatSlotNumber;
  protected readonly stackLayers = STACK_LAYERS;
  protected readonly quickstartSnippet = QUICKSTART_SNIPPET;
  protected readonly starterPrompts = STARTER_PROMPTS;
  protected readonly promptFeedback = signal('');

  private feedbackTimer: ReturnType<typeof setTimeout> | null = null;

  constructor() {
    this.destroyRef.onDestroy(() => {
      if (this.feedbackTimer !== null) {
        clearTimeout(this.feedbackTimer);
      }
    });
  }

  protected openAssistant(): void {
    this.assistantUi.open();
  }

  protected async tryPrompt(item: StarterPrompt): Promise<void> {
    if (this.feedbackTimer !== null) {
      clearTimeout(this.feedbackTimer);
    }

    let copied = false;
    if (typeof navigator !== 'undefined' && navigator.clipboard) {
      try {
        await navigator.clipboard.writeText(item.prompt);
        copied = true;
      } catch {
        copied = false;
      }
    }

    this.assistantUi.open();
    this.promptFeedback.set(
      copied ? 'Copied — paste in assistant' : 'Assistant opened',
    );
    this.feedbackTimer = setTimeout(() => {
      this.promptFeedback.set('');
      this.feedbackTimer = null;
    }, 3000);
  }
}
