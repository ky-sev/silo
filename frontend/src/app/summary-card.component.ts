import { ChangeDetectionStrategy, Component, computed, input } from '@angular/core';
import { type AngularToolCall, type ToolRenderer } from '@copilotkit/angular';

export interface SummaryCardArgs extends Record<string, unknown> {
  title: string;
  summary: string;
  highlights?: string[];
  status?: 'info' | 'success' | 'warning';
}

const STATUS_META = {
  info: { label: 'Info', symbol: 'i' },
  success: { label: 'Success', symbol: '✓' },
  warning: { label: 'Warning', symbol: '!' },
} as const;

@Component({
  selector: 'app-summary-card',
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    @let call = toolCall();
    @let meta = statusMeta();
    <article
      class="summary-card"
      [class.summary-card--success]="call.args.status === 'success'"
      [class.summary-card--warning]="call.args.status === 'warning'"
      [attr.aria-busy]="call.status !== 'complete' ? 'true' : null"
    >
      <header class="summary-card__header">
        <div class="summary-card__heading">
          <span class="summary-card__status-icon" aria-hidden="true">{{ meta.symbol }}</span>
          <h3 class="summary-card__title">
            <span class="visually-hidden">{{ meta.label }}: </span>
            {{ call.args.title ?? 'Preparing summary…' }}
          </h3>
        </div>
        @if (call.status !== 'complete') {
          <span class="summary-card__badge">Generating…</span>
        } @else if (call.args.status) {
          <span class="summary-card__badge">{{ meta.label }}</span>
        }
      </header>

      @if (call.args.summary) {
        <p class="summary-card__body">{{ call.args.summary }}</p>
      }

      @if (call.args.highlights?.length) {
        <ul class="summary-card__list">
          @for (item of call.args.highlights; track $index) {
            <li>{{ item }}</li>
          }
        </ul>
      }
    </article>
  `,
  styles: `
    .summary-card {
      --card-accent: var(--silo-status-info-accent);
      border: 1px solid var(--silo-border-subtle);
      border-inline-start: 3px solid var(--card-accent);
      background: var(--silo-surface-card);
      color: var(--silo-text-primary);
      padding: 0.875rem 1rem;
      margin-block: 0.375rem;
      font-size: 0.9rem;
      line-height: 1.5;
    }

    .summary-card--success {
      --card-accent: var(--silo-status-success-accent);
    }

    .summary-card--warning {
      --card-accent: var(--silo-status-warning-accent);
    }

    .summary-card__header {
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      justify-content: space-between;
      gap: 0.5rem;
      margin-block-end: 0.5rem;
      padding-block-end: 0.45rem;
      border-block-end: 1px solid var(--silo-border-subtle);
    }

    .summary-card__heading {
      display: inline-flex;
      align-items: center;
      gap: 0.45rem;
      min-inline-size: 0;
    }

    .summary-card__status-icon {
      display: inline-flex;
      align-items: center;
      justify-content: center;
      inline-size: 1.15rem;
      block-size: 1.15rem;
      border: 1.5px solid var(--card-accent);
      color: var(--card-accent);
      font-family: var(--silo-font-mono);
      font-size: 0.7rem;
      font-weight: 700;
      flex-shrink: 0;
    }

    .summary-card__title {
      margin: 0;
      font-size: 0.95rem;
      font-weight: 700;
      letter-spacing: -0.01em;
      color: var(--silo-text-primary);
    }

    .summary-card__badge {
      font-family: var(--silo-font-mono);
      font-size: 0.6875rem;
      font-weight: 600;
      letter-spacing: 0.06em;
      text-transform: uppercase;
      color: var(--silo-text-secondary);
      border: 1px solid var(--silo-border-subtle);
      padding: 0.1rem 0.45rem;
    }

    .summary-card__body {
      margin: 0;
      color: var(--silo-text-secondary);
    }

    .summary-card__list {
      margin: 0.5rem 0 0;
      padding-inline-start: 1.125rem;
      color: var(--silo-text-secondary);
    }

    @media (forced-colors: active) {
      .summary-card,
      .summary-card__status-icon,
      .summary-card__badge {
        border-color: CanvasText;
        color: CanvasText;
      }
    }
  `,
})
export class SummaryCardComponent implements ToolRenderer<SummaryCardArgs> {
  readonly toolCall = input.required<AngularToolCall<SummaryCardArgs>>();

  protected readonly statusMeta = computed(() => {
    const status = this.toolCall().args.status ?? 'info';
    return STATUS_META[status];
  });
}
