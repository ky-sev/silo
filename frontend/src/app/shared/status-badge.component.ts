import { ChangeDetectionStrategy, Component, input } from '@angular/core';

import { type SiloFunctionality } from '../core/silo-functionalities';

export type FunctionalityStatus = SiloFunctionality['status'];

@Component({
  selector: 'app-status-badge',
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <span
      class="status-badge"
      [class.status-badge--live]="status() === 'Live'"
      [class.status-badge--progress]="status() === 'In progress'"
      [class.status-badge--soon]="status() === 'Coming soon'"
    >
      <span class="status-badge__mark" aria-hidden="true"></span>
      <span>{{ status() }}</span>
    </span>
  `,
  styles: `
    :host {
      display: inline-flex;
      flex-shrink: 0;
    }

    .status-badge {
      display: inline-flex;
      align-items: center;
      gap: 0.4rem;
      padding: 0.15rem 0.5rem;
      border: 1px solid var(--silo-border-subtle);
      background: var(--silo-surface-card);
      color: var(--silo-text-secondary);
      font-family: var(--silo-font-mono);
      font-size: 0.6875rem;
      font-weight: 600;
      letter-spacing: 0.06em;
      text-transform: uppercase;
      line-height: 1.3;
    }

    .status-badge__mark {
      inline-size: 0.45rem;
      block-size: 0.45rem;
      border: 1.5px solid currentColor;
      box-sizing: border-box;
      flex-shrink: 0;
    }

    .status-badge--live {
      color: var(--silo-status-live-text);
      background: var(--silo-status-live-bg);
      border-color: var(--silo-status-live-border);

      .status-badge__mark {
        background: currentColor;
      }
    }

    .status-badge--progress {
      color: var(--silo-status-progress-text);
      background: var(--silo-status-progress-bg);
      border-color: var(--silo-status-progress-border);

      .status-badge__mark {
        background: linear-gradient(135deg, currentColor 50%, transparent 50%);
      }
    }

    .status-badge--soon {
      color: var(--silo-status-soon-text);
      background: var(--silo-status-soon-bg);
      border-color: var(--silo-status-soon-border);

      .status-badge__mark {
        background: transparent;
      }
    }

    @media (forced-colors: active) {
      .status-badge {
        border-color: CanvasText;
      }

      .status-badge__mark {
        border-color: CanvasText;
      }

      .status-badge--live .status-badge__mark {
        background: CanvasText;
      }
    }
  `,
})
export class StatusBadgeComponent {
  readonly status = input.required<FunctionalityStatus>();
}
