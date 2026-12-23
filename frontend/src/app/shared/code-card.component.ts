import {
  ChangeDetectionStrategy,
  Component,
  DestroyRef,
  inject,
  input,
  signal,
} from '@angular/core';

interface CopyFeedbackState {
  readonly message: string;
  readonly ok: boolean;
}

@Component({
  selector: 'app-code-card',
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <div class="code-card">
      <div class="code-card__bar">
        @if (labelHref(); as href) {
          <a
            [href]="href"
            target="_blank"
            rel="noopener noreferrer"
            class="code-card__link"
          >
            {{ label() }}
            <span aria-hidden="true">↗</span>
            <span class="visually-hidden"> (opens in a new tab)</span>
          </a>
        } @else {
          <span class="code-card__label">{{ label() }}</span>
        }

        <div class="copy-control">
          <span
            class="copy-feedback"
            role="status"
            [class.copy-feedback--visible]="feedback() !== null"
            [class.copy-feedback--error]="feedback()?.ok === false"
          >
            {{ feedback()?.message ?? '' }}
          </span>
          <button type="button" class="copy-btn" (click)="copy()">
            Copy<span class="visually-hidden"> {{ copySubject() }}</span>
          </button>
        </div>
      </div>

      <pre
        class="code-card__pre"
        tabindex="0"
        role="region"
        [attr.aria-label]="regionLabel()"
      ><code>{{ code() }}</code></pre>
    </div>
  `,
  styles: `
    :host {
      display: block;
    }

    .code-card {
      border: 1px solid var(--silo-border-subtle);
      border-inline-start: 3px solid var(--silo-border-strong);
      background: #f7f7f5;
      color: var(--silo-text-primary);
    }

    .code-card__bar {
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      justify-content: space-between;
      gap: 0.5rem 0.75rem;
      padding: 0.375rem 0.75rem;
      background: #efefec;
      border-block-end: 1px solid var(--silo-border-subtle);
    }

    .code-card__label {
      font-family: var(--silo-font-mono);
      font-size: 0.725rem;
      font-weight: 600;
      letter-spacing: 0.04em;
      color: var(--silo-text-secondary);
      min-inline-size: 0;
    }

    .code-card__link {
      display: inline-flex;
      align-items: center;
      gap: 0.25rem;
      min-block-size: var(--silo-target-size);
      font-family: var(--silo-font-mono);
      font-size: 0.725rem;
      font-weight: 600;
      color: var(--silo-text-primary);
      text-decoration: underline;
      text-underline-offset: 3px;
      text-decoration-color: var(--silo-border-subtle);
      min-inline-size: 0;

      &:hover {
        color: var(--silo-accent);
        text-decoration-color: currentColor;
      }

      &:focus-visible {
        outline: 2px solid var(--silo-focus-ring);
        outline-offset: 2px;
      }
    }

    .copy-control {
      display: inline-flex;
      align-items: center;
      gap: 0.5rem;
      margin-inline-start: auto;
    }

    .copy-feedback {
      font-family: var(--silo-font-mono);
      font-size: 0.6875rem;
      font-weight: 700;
      letter-spacing: 0.06em;
      text-transform: uppercase;
      color: var(--silo-accent);
      opacity: 0;
      transition: opacity 140ms ease;
    }

    .copy-feedback--visible {
      opacity: 1;
    }

    .copy-feedback--error {
      color: #b91c1c;
    }

    .copy-btn {
      flex-shrink: 0;
      display: inline-flex;
      align-items: center;
      justify-content: center;
      min-block-size: var(--silo-target-size);
      min-inline-size: var(--silo-target-size);
      padding: 0.25rem 0.65rem;
      border: 1px solid var(--silo-border-strong);
      background: var(--silo-surface-card);
      color: var(--silo-text-primary);
      font-family: var(--silo-font-mono);
      font-size: 0.6875rem;
      font-weight: 600;
      letter-spacing: 0.06em;
      text-transform: uppercase;
      cursor: pointer;
      transition:
        background-color 140ms ease,
        border-color 140ms ease,
        color 140ms ease;

      &:hover {
        background: var(--silo-accent);
        border-color: var(--silo-accent);
        color: var(--silo-text-on-accent);
      }

      &:focus-visible {
        outline: 2px solid var(--silo-focus-ring);
        outline-offset: 2px;
      }

      @media (prefers-reduced-motion: no-preference) {
        &:active {
          scale: 0.97;
        }
      }
    }

    .code-card__pre {
      margin: 0;
      padding: 0.875rem 1rem;
      overflow-x: auto;
      font-family: var(--silo-font-mono);
      font-size: 0.8rem;
      line-height: 1.6;
      white-space: pre;
      color: var(--silo-text-primary);

      &:focus-visible {
        outline: 2px solid var(--silo-focus-ring);
        outline-offset: -2px;
      }
    }

    @media (forced-colors: active) {
      .code-card,
      .code-card__bar {
        border-color: CanvasText;
      }
    }
  `,
})
export class CodeCardComponent {
  private readonly destroyRef = inject(DestroyRef);

  readonly code = input.required<string>();
  readonly label = input<string>('Snippet');
  readonly labelHref = input<string | null>(null);
  readonly copySubject = input.required<string>();
  readonly regionLabel = input.required<string>();

  protected readonly feedback = signal<CopyFeedbackState | null>(null);

  private copyTimer: ReturnType<typeof setTimeout> | null = null;
  private lastAnnouncement = '';

  constructor() {
    this.destroyRef.onDestroy(() => {
      if (this.copyTimer !== null) {
        clearTimeout(this.copyTimer);
      }
    });
  }

  protected async copy(): Promise<void> {
    if (typeof navigator === 'undefined' || !navigator.clipboard) {
      this.report(false);
      return;
    }
    try {
      await navigator.clipboard.writeText(this.code());
      this.report(true);
    } catch {
      this.report(false);
    }
  }

  private report(ok: boolean): void {
    if (this.copyTimer !== null) {
      clearTimeout(this.copyTimer);
    }
    let message = ok ? 'Copied' : 'Copy failed';
    if (message === this.lastAnnouncement) {
      message += '\u00A0';
    }
    this.lastAnnouncement = message;

    this.feedback.set({ message, ok });
    this.copyTimer = setTimeout(() => {
      this.feedback.set(null);
      this.copyTimer = null;
    }, 2000);
  }
}
