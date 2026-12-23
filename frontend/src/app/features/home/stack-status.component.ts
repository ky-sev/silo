import {
  afterNextRender,
  ChangeDetectionStrategy,
  Component,
  inject,
} from '@angular/core';
import { RouterLink } from '@angular/router';

import { StackStatusService } from '../../core/stack-status.service';

@Component({
  selector: 'app-stack-status',
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [RouterLink],
  template: `
    <section class="status-section" aria-labelledby="status-heading">
      <div class="section-header">
        <div class="section-header__label">
          <span class="section-index silo-mono" aria-hidden="true">§ 01</span>
          <h2 id="status-heading" class="section-title">Live Stack Status</h2>
        </div>

        <div class="status-controls">
          <span class="status-summary silo-mono" role="status">
            @if (stackStatus.loading()) {
              Checking local services…
            } @else if (stackStatus.probeError()) {
              Status probe unavailable
            } @else {
              {{ stackStatus.onlineCount() }} / {{ stackStatus.services().length }} active
            }
          </span>

          <button
            type="button"
            class="recheck-btn silo-mono"
            [disabled]="stackStatus.loading()"
            (click)="recheck()"
          >
            Re-check
          </button>
        </div>
      </div>

      <div class="ledger-wrap">
        <ul class="status-ledger silo-sheet">
          @for (service of stackStatus.services(); track service.id) {
            <li class="status-row">
              <span class="status-row__code silo-mono">{{ service.slotCode }}</span>

              <h3 class="status-row__name">{{ service.name }}</h3>

              <div class="status-row__meta">
                <code class="endpoint-tag">{{ service.endpoint }}</code>
                <span class="status-row__detail">{{ service.detail }}</span>
              </div>

              <span
                class="probe-pill silo-mono"
                [class.probe-pill--online]="service.state === 'online'"
                [class.probe-pill--degraded]="service.state === 'degraded'"
                [class.probe-pill--offline]="
                  service.state === 'offline' || service.state === 'unconfigured'
                "
                [class.probe-pill--checking]="service.state === 'checking'"
              >
                <span class="probe-pill__mark" aria-hidden="true"></span>
                <span>{{ service.statusLabel }}</span>
              </span>

              <div class="status-row__links">
                @if (service.externalUrl) {
                  <a
                    [href]="service.externalUrl"
                    target="_blank"
                    rel="noopener noreferrer"
                    class="row-link row-link--external silo-mono"
                  >
                    {{ service.externalLabel ?? 'Open' }}
                    <span aria-hidden="true">↗</span>
                    <span class="visually-hidden"> (opens in a new tab)</span>
                  </a>
                }

                <a
                  [routerLink]="['/functionalities', service.guideId]"
                  class="row-link silo-mono"
                >
                  Guide {{ service.slotCode }}
                  <span aria-hidden="true">→</span>
                </a>
              </div>
            </li>
          }
        </ul>
      </div>
    </section>
  `,
  styles: `
    .status-section {
      margin-block-end: 2.75rem;
    }

    .section-header {
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      justify-content: space-between;
      gap: 0.5rem 1rem;
      margin-block-end: 1rem;
    }

    .section-header__label {
      display: inline-flex;
      align-items: baseline;
      gap: 0.5rem;
    }

    .section-index {
      color: var(--silo-accent);
    }

    .section-title {
      margin: 0;
      font-size: 0.875rem;
      font-weight: 700;
      letter-spacing: 0.08em;
      text-transform: uppercase;
    }

    .status-controls {
      display: inline-flex;
      flex-wrap: wrap;
      align-items: center;
      gap: 0.75rem;
    }

    .status-summary {
      color: var(--silo-text-muted);
    }

    .recheck-btn {
      display: inline-flex;
      align-items: center;
      min-block-size: var(--silo-target-size);
      padding: 0.25rem 0.75rem;
      border: 1px solid var(--silo-border-strong);
      background: var(--silo-surface-card);
      color: var(--silo-text-primary);
      cursor: pointer;
      transition: background-color 140ms ease, color 140ms ease;

      &:hover:not(:disabled) {
        background: var(--silo-surface-primary);
        color: var(--silo-text-on-primary);
      }

      &:disabled {
        opacity: 0.55;
        cursor: wait;
      }

      &:focus-visible {
        outline: 2px solid var(--silo-focus-ring);
        outline-offset: 2px;
      }
    }

    .ledger-wrap {
      container-type: inline-size;
    }

    .status-ledger {
      list-style: none;
      margin: 0;
      padding: 0;
      border-block-start: 2px solid var(--silo-border-strong);
    }

    .status-row {
      display: grid;
      grid-template-columns: 1fr;
      align-items: center;
      gap: 0.45rem 1rem;
      padding: 0.85rem 1.15rem;
      background: var(--silo-surface-card);
      transition: background-color 140ms ease;

      &:not(:last-child) {
        border-block-end: 1px solid var(--silo-border-subtle);
      }

      &:hover {
        background: var(--silo-surface-subtle);
      }
    }

    @container (inline-size >= 50rem) {
      .status-row {
        grid-template-columns: 3.25rem 12.5rem minmax(0, 1fr) auto auto;
        gap: 0.5rem 1.15rem;
      }
    }

    .status-row__code {
      color: var(--silo-accent);
      text-transform: none;
    }

    .status-row__name {
      margin: 0;
      font-size: 0.95rem;
      font-weight: 700;
      letter-spacing: -0.015em;
    }

    .status-row__meta {
      display: flex;
      flex-wrap: wrap;
      align-items: baseline;
      gap: 0.35rem 0.55rem;
      min-inline-size: 0;
      font-size: 0.85rem;
      line-height: 1.4;
      color: var(--silo-text-secondary);
    }

    .status-row__detail {
      overflow-wrap: anywhere;
    }

    .endpoint-tag {
      font-family: var(--silo-font-mono);
      font-size: 0.725rem;
      background: var(--silo-surface-subtle);
      color: var(--silo-text-primary);
      padding: 0.05rem 0.35rem;
      flex-shrink: 0;
    }

    .probe-pill {
      justify-self: start;
      display: inline-flex;
      align-items: center;
      gap: 0.4rem;
      padding: 0.15rem 0.5rem;
      border: 1px solid var(--silo-border-subtle);
      background: var(--silo-surface-card);
      color: var(--silo-text-muted);
      font-size: 0.6875rem;
      line-height: 1.3;
      white-space: nowrap;
    }

    .probe-pill__mark {
      inline-size: 0.45rem;
      block-size: 0.45rem;
      border: 1.5px solid currentColor;
      box-sizing: border-box;
      flex-shrink: 0;
    }

    .probe-pill--online {
      color: var(--silo-text-primary);
      border-color: var(--silo-border-strong);

      .probe-pill__mark {
        background: currentColor;
      }
    }

    .probe-pill--degraded {
      color: var(--silo-accent);
      border-color: var(--silo-accent);

      .probe-pill__mark {
        background: linear-gradient(135deg, currentColor 50%, transparent 50%);
      }
    }

    .probe-pill--checking {
      color: var(--silo-accent);
      border-style: dashed;
      border-color: var(--silo-accent);
    }

    .status-row__links {
      display: inline-flex;
      flex-wrap: wrap;
      align-items: center;
      justify-content: flex-end;
      gap: 0.25rem 0.9rem;
    }

    .row-link {
      display: inline-flex;
      align-items: center;
      gap: 0.25rem;
      min-block-size: var(--silo-target-size);
      color: var(--silo-text-primary);
      text-decoration: none;
      text-transform: none;
      white-space: nowrap;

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

    .row-link--external {
      color: var(--silo-accent);
    }

    @media (forced-colors: active) {
      .recheck-btn,
      .status-ledger,
      .status-row,
      .probe-pill {
        border-color: CanvasText;
      }

      .probe-pill--online .probe-pill__mark {
        background: CanvasText;
      }
    }
  `,
})
export class StackStatusComponent {
  protected readonly stackStatus = inject(StackStatusService);

  constructor() {
    afterNextRender(() => {
      void this.stackStatus.refresh();
    });
  }

  protected recheck(): void {
    void this.stackStatus.refresh();
  }
}
