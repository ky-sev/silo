import { ChangeDetectionStrategy, Component, computed, inject } from '@angular/core';
import { toSignal } from '@angular/core/rxjs-interop';
import { ActivatedRoute, RouterLink } from '@angular/router';
import { map } from 'rxjs';

import {
  findFunctionalityById,
  formatFunctionalityIndex,
  formatSlotNumber,
  SILO_FUNCTIONALITIES,
  SILO_SLOT_COUNT,
} from '../../core/silo-functionalities';
import { BreadcrumbComponent, type BreadcrumbItem } from '../../shared/breadcrumb.component';
import { CodeCardComponent } from '../../shared/code-card.component';
import { StatusBadgeComponent } from '../../shared/status-badge.component';

@Component({
  selector: 'app-functionality-detail-page',
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [RouterLink, BreadcrumbComponent, CodeCardComponent, StatusBadgeComponent],
  template: `
    <app-breadcrumb [items]="breadcrumbs()" />

    @if (functionality(); as item) {
      <article class="guide">
        <header class="guide__header">
          <div class="guide__meta">
            <div class="guide__plate">
              <span class="plate-stamp silo-mono">
                № {{ formatItemIndex(item) }} / {{ formatSlot(slotCount) }}
              </span>
              <span class="silo-mono muted">{{ item.category }}</span>
            </div>
            <app-status-badge [status]="item.status" />
          </div>

          <h1 class="guide__title">{{ item.title }}</h1>
          <p class="guide__summary">{{ item.summary }}</p>

          @if (item.links.length) {
            <nav class="provider-links" aria-label="Official provider resources">
              <ul>
                @for (link of item.links; track link.url) {
                  <li>
                    <a
                      [href]="link.url"
                      target="_blank"
                      rel="noopener noreferrer"
                      class="provider-link silo-mono"
                    >
                      {{ link.label }}
                      <span aria-hidden="true">↗</span>
                      <span class="visually-hidden"> (opens in a new tab)</span>
                    </a>
                  </li>
                }
              </ul>
            </nav>
          }
        </header>

        <section class="section silo-sheet pad" aria-labelledby="skill-pack-heading">
          <div class="section-bar">
            <div>
              <h2 id="skill-pack-heading" class="section-heading">
                <span class="section-idx silo-mono" aria-hidden="true">01 /</span>
                AI Coding Agent Skill
              </h2>
              <p class="section-desc">{{ item.skillPack.description }}</p>
            </div>
            <span
              class="skill-status silo-mono"
              [class.skill-status--included]="item.skillPack.included"
            >
              {{ item.skillPack.included ? 'Included in Silo' : 'Optional install' }}
            </span>
          </div>

          <app-code-card
            [code]="item.skillPack.command"
            [label]="item.skillPack.repoUrl"
            [labelHref]="item.skillPack.repoUrl"
            copySubject="agent skill install command"
            regionLabel="Agent skill install command"
          />
        </section>

        <section class="section" aria-labelledby="setup-steps-heading">
          <h2 id="setup-steps-heading" class="section-heading section-heading--rule">
            <span class="section-idx silo-mono" aria-hidden="true">02 /</span>
            Step-by-Step Setup
          </h2>

          <ol class="steps-list">
            @for (step of item.setupSteps; track step.title; let i = $index) {
              <li class="step-item silo-sheet">
                <div class="step-item__header">
                  <span class="step-num silo-mono" aria-hidden="true">{{ formatIndex(i + 1) }}</span>
                  <h3 class="step-title">{{ step.title }}</h3>
                </div>

                @if (step.snippet) {
                  <app-code-card
                    [code]="step.snippet"
                    [label]="step.snippetLabel ?? 'Snippet'"
                    [copySubject]="'snippet for step ' + (i + 1)"
                    [regionLabel]="'Code snippet for step ' + (i + 1) + ': ' + step.title"
                  />
                }

                @if (step.note) {
                  <p class="step-note">{{ step.note }}</p>
                }
              </li>
            }
          </ol>
        </section>

        @if (item.envVars.length) {
          <section class="section silo-sheet pad" aria-labelledby="env-vars-heading">
            <h2 id="env-vars-heading" class="section-heading">
              <span class="section-idx silo-mono" aria-hidden="true">03 /</span>
              Environment Variables
            </h2>
            <dl class="env-list">
              @for (env of item.envVars; track env.name) {
                <div class="env-row">
                  <dt><code>{{ env.name }}</code></dt>
                  <dd>
                    <span>{{ env.valueHint }}</span>
                    <span class="muted">in <code>{{ env.file }}</code></span>
                  </dd>
                </div>
              }
            </dl>
          </section>
        }

        <div class="bottom-grid">
          <section class="silo-sheet pad" aria-labelledby="key-files-heading">
            <h2 id="key-files-heading" class="section-heading">
              <span class="section-idx silo-mono" aria-hidden="true">04 /</span>
              Key Files
            </h2>
            <ul class="bullet-list">
              @for (path of item.keyFiles; track path) {
                <li><code>{{ path }}</code></li>
              }
            </ul>
          </section>

          @if (item.gotchas.length) {
            <section class="silo-sheet pad" aria-labelledby="gotchas-heading">
              <h2 id="gotchas-heading" class="section-heading">
                <span class="section-idx silo-mono" aria-hidden="true">05 /</span>
                Watch Out For
              </h2>
              <ul class="bullet-list">
                @for (tip of item.gotchas; track $index) {
                  <li>{{ tip }}</li>
                }
              </ul>
            </section>
          }
        </div>

        @if (adjacentGuides().prev || adjacentGuides().next) {
          <nav class="guide-pager" aria-label="Adjacent setup guides">
            @if (adjacentGuides().prev; as prev) {
              <a [routerLink]="['/functionalities', prev.id]" class="pager-link">
                <span class="silo-mono muted"><span aria-hidden="true">←</span> Previous</span>
                <span class="pager-link__title">{{ prev.title }}</span>
              </a>
            } @else {
              <span class="pager-empty" aria-hidden="true"></span>
            }

            @if (adjacentGuides().next; as next) {
              <a [routerLink]="['/functionalities', next.id]" class="pager-link pager-link--next">
                <span class="silo-mono muted">Next <span aria-hidden="true">→</span></span>
                <span class="pager-link__title">{{ next.title }}</span>
              </a>
            }
          </nav>
        }
      </article>
    } @else {
      <section class="silo-sheet pad" aria-labelledby="not-found-heading">
        <h1 id="not-found-heading" class="guide__title">Functionality not found</h1>
        <p class="guide__summary">
          This setup guide doesn’t exist. Head back to the functionalities index to pick one.
        </p>
        <p class="not-found-action">
          <a routerLink="/functionalities" class="provider-link silo-mono">
            Browse functionalities <span aria-hidden="true">→</span>
          </a>
        </p>
      </section>
    }
  `,
  styles: `
    .muted {
      color: var(--silo-text-muted);
    }

    .pad {
      padding: 1.5rem;
    }

    .guide__header {
      padding-block-end: 1.75rem;
      margin-block-end: 2rem;
      border-block-end: 2px solid var(--silo-border-strong);
    }

    .guide__meta {
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      justify-content: space-between;
      gap: 0.625rem;
      margin-block-end: 1rem;
    }

    .guide__plate {
      display: inline-flex;
      flex-wrap: wrap;
      align-items: center;
      gap: 0.75rem;
    }

    .plate-stamp {
      padding: 0.2rem 0.55rem;
      background: var(--silo-accent);
      color: var(--silo-text-on-accent);
      text-transform: none;
    }

    .guide__title {
      margin: 0 0 0.75rem;
      font-size: clamp(1.85rem, 1.2rem + 2.5vw, 2.85rem);
      font-weight: 700;
      line-height: 1.06;
      letter-spacing: -0.03em;
    }

    .guide__summary {
      margin: 0;
      max-inline-size: 62ch;
      font-size: 1rem;
      line-height: 1.6;
      color: var(--silo-text-secondary);
    }

    .provider-links ul {
      list-style: none;
      margin: 1.25rem 0 0;
      padding: 0;
      display: flex;
      flex-wrap: wrap;
      gap: 0.5rem;
    }

    .provider-link {
      display: inline-flex;
      align-items: center;
      gap: 0.35rem;
      min-block-size: var(--silo-target-size);
      padding: 0.4rem 0.8rem;
      border: 1px solid var(--silo-border-strong);
      background: var(--silo-surface-card);
      color: var(--silo-text-primary);
      text-decoration: none;
      transition: background-color 140ms ease, color 140ms ease;

      &:hover {
        background: var(--silo-surface-primary);
        color: var(--silo-text-on-primary);
      }

      &:focus-visible {
        outline: 2px solid var(--silo-focus-ring);
        outline-offset: 2px;
      }
    }

    .section {
      margin-block-end: 2rem;
    }

    .section-bar {
      display: flex;
      flex-wrap: wrap;
      align-items: flex-start;
      justify-content: space-between;
      gap: 0.75rem 1.25rem;
      margin-block-end: 1rem;
    }

    .section-heading {
      margin: 0 0 1rem;
      font-size: 0.875rem;
      font-weight: 700;
      letter-spacing: 0.08em;
      text-transform: uppercase;
    }

    .section-bar .section-heading {
      margin-block-end: 0.35rem;
    }

    .section-heading--rule {
      padding-block-end: 0.75rem;
      border-block-end: 1px solid var(--silo-border-strong);
    }

    .section-idx {
      color: var(--silo-accent);
      margin-inline-end: 0.4rem;
    }

    .section-desc {
      margin: 0;
      max-inline-size: 62ch;
      font-size: 0.9rem;
      color: var(--silo-text-muted);
    }

    .skill-status {
      font-size: 0.6875rem;
      padding: 0.2rem 0.55rem;
      border: 1px solid var(--silo-border-subtle);
      color: var(--silo-text-secondary);
    }

    .skill-status--included {
      color: var(--silo-status-live-text);
      background: var(--silo-status-live-bg);
      border-color: var(--silo-status-live-border);
    }

    .steps-list {
      list-style: none;
      margin: 0;
      padding: 0;
      display: flex;
      flex-direction: column;
      gap: 1rem;
    }

    .step-item {
      padding: 1.25rem 1.5rem;
    }

    .step-item__header {
      display: flex;
      align-items: baseline;
      gap: 0.85rem;
      margin-block-end: 0.875rem;
    }

    .step-num {
      font-size: 1.5rem;
      font-weight: 700;
      line-height: 1;
      letter-spacing: -0.04em;
      color: var(--silo-accent);
      flex-shrink: 0;
    }

    .step-title {
      margin: 0;
      font-size: 1.05rem;
      font-weight: 700;
      letter-spacing: -0.015em;
    }

    .step-note {
      margin: 0.75rem 0 0;
      font-size: 0.875rem;
      line-height: 1.55;
      color: var(--silo-text-muted);
    }

    .env-list {
      margin: 0;
    }

    .env-row {
      display: flex;
      flex-wrap: wrap;
      align-items: baseline;
      justify-content: space-between;
      gap: 0.5rem 1rem;
      padding-block: 0.65rem;

      &:not(:last-child) {
        border-block-end: 1px solid var(--silo-border-subtle);
      }

      dt {
        font-weight: 700;
      }

      dd {
        margin: 0;
        display: flex;
        flex-wrap: wrap;
        gap: 0.5rem;
        font-size: 0.875rem;
        color: var(--silo-text-secondary);
      }
    }

    .bottom-grid {
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(min(280px, 100%), 1fr));
      gap: 1rem;
    }

    .bullet-list {
      margin: 0;
      padding-inline-start: 1.15rem;
      list-style-type: square;
      display: flex;
      flex-direction: column;
      gap: 0.5rem;
      font-size: 0.875rem;
      line-height: 1.55;
      color: var(--silo-text-secondary);
    }

    .guide-pager {
      margin-block-start: 2rem;
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(min(240px, 100%), 1fr));
      gap: 1px;
      background: var(--silo-border-subtle);
      border: 1px solid var(--silo-border-subtle);
    }

    .pager-link,
    .pager-empty {
      background: var(--silo-surface-card);
    }

    .pager-link {
      display: flex;
      flex-direction: column;
      gap: 0.35rem;
      padding: 1.125rem 1.25rem;
      color: var(--silo-text-primary);
      text-decoration: none;
      transition: background-color 140ms ease;

      &:hover {
        background: var(--silo-surface-subtle);

        .pager-link__title {
          color: var(--silo-accent);
        }
      }

      &:focus-visible {
        outline: 2px solid var(--silo-focus-ring);
        outline-offset: -2px;
      }
    }

    .pager-link--next {
      text-align: end;
      align-items: flex-end;
    }

    .pager-link__title {
      font-size: 1rem;
      font-weight: 700;
      letter-spacing: -0.015em;
    }

    .not-found-action {
      margin: 1.25rem 0 0;
    }

    @media (forced-colors: active) {
      .skill-status,
      .guide-pager {
        border-color: CanvasText;
      }
    }
  `,
})
export class FunctionalityDetailPage {
  private readonly route = inject(ActivatedRoute);

  protected readonly slotCount = SILO_SLOT_COUNT;
  protected readonly formatSlot = formatSlotNumber;
  protected readonly formatItemIndex = formatFunctionalityIndex;

  private readonly routeId = toSignal(
    this.route.paramMap.pipe(map((params) => params.get('id'))),
    { initialValue: this.route.snapshot.paramMap.get('id') },
  );

  protected readonly functionality = computed(() =>
    findFunctionalityById(this.routeId()),
  );

  protected readonly itemIndex = computed(() => {
    const id = this.routeId();
    return SILO_FUNCTIONALITIES.findIndex((item) => item.id === id);
  });

  protected readonly breadcrumbs = computed<readonly BreadcrumbItem[]>(() => {
    const item = this.functionality();
    return [
      { label: 'Overview', link: '/' },
      { label: 'Functionalities', link: '/functionalities' },
      item
        ? { label: item.title, link: ['/functionalities', item.id] }
        : { label: 'Not found', link: '/functionalities' },
    ];
  });

  protected readonly adjacentGuides = computed(() => {
    const index = this.itemIndex();
    if (index === -1) {
      return { prev: undefined, next: undefined };
    }
    return {
      prev: index > 0 ? SILO_FUNCTIONALITIES[index - 1] : undefined,
      next:
        index < SILO_FUNCTIONALITIES.length - 1
          ? SILO_FUNCTIONALITIES[index + 1]
          : undefined,
    };
  });

  protected readonly formatIndex = formatSlotNumber;
}
