import { ChangeDetectionStrategy, Component, computed, inject } from '@angular/core';
import { toSignal } from '@angular/core/rxjs-interop';
import { ActivatedRoute, Router, RouterLink } from '@angular/router';
import { map } from 'rxjs';

import {
  formatFunctionalityIndex,
  formatSlotNumber,
  type FunctionalityCategory,
  SILO_FUNCTIONALITIES,
  SILO_SLOT_COUNT,
} from '../../core/silo-functionalities';
import { BreadcrumbComponent, type BreadcrumbItem } from '../../shared/breadcrumb.component';
import { StatusBadgeComponent } from '../../shared/status-badge.component';

type CategoryFilter = 'All' | FunctionalityCategory;

const CATEGORIES: readonly CategoryFilter[] = [
  'All',
  'AI & Agents',
  'Backend & Config',
  'Internal Tools',
];

const BREADCRUMBS: readonly BreadcrumbItem[] = [
  { label: 'Overview', link: '/' },
  { label: 'Functionalities', link: '/functionalities' },
];

function parseCategory(param: string | null): CategoryFilter {
  if (param && CATEGORIES.includes(param as CategoryFilter)) {
    return param as CategoryFilter;
  }
  return 'All';
}

@Component({
  selector: 'app-functionalities-page',
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [RouterLink, BreadcrumbComponent, StatusBadgeComponent],
  template: `
    <app-breadcrumb [items]="breadcrumbs" />

    <section class="intro" aria-labelledby="functionalities-heading">
      <div class="intro__grid">
        <h1 id="functionalities-heading" class="intro__title">Functionalities</h1>
        <p class="intro__subtitle">
          Everything wired into this sandbox—from local LLMs and agent UI to
          tracing and backend validation. Filter by layer to inspect setup
          steps, env config, and gotchas.
        </p>
      </div>

      <div class="controls-bar">
        <div class="filters" role="group" aria-label="Filter functionalities by category">
          @for (option of categoryOptions(); track option.name) {
            <button
              type="button"
              class="filter-btn silo-mono"
              [class.filter-btn--active]="selectedCategory() === option.name"
              [attr.aria-pressed]="selectedCategory() === option.name"
              (click)="selectCategory(option.name)"
            >
              <span>{{ option.name }}</span>
              <span class="filter-btn__count" aria-hidden="true">{{ formatIndex(option.count) }}</span>
              <span class="visually-hidden">({{ option.count }})</span>
            </button>
          }
        </div>

        <p class="results-summary silo-mono" role="status">
          Showing {{ filteredFunctionalities().length }} of {{ totalCount }} guides
          @if (selectedCategory() !== 'All') {
            — {{ selectedCategory() }}
          }
        </p>
      </div>
    </section>

    <div class="index-list silo-sheet">
      @for (item of filteredFunctionalities(); track item.id) {
        <article class="detail-row" [id]="item.id">
          <div class="detail-row__rail">
            <div class="detail-row__plate" aria-hidden="true">
              <span class="detail-row__index">{{ formatItemIndex(item) }}</span>
              <span class="silo-mono detail-row__total">/{{ formatSlot(slotCount) }}</span>
            </div>
            <span class="detail-row__category silo-mono">{{ item.category }}</span>
            <app-status-badge [status]="item.status" />
          </div>

          <div class="detail-row__content">
            <h2 class="detail-row__title">
              <a [routerLink]="['/functionalities', item.id]" class="detail-row__title-link">
                {{ item.title }}
              </a>
            </h2>

            <p class="detail-row__body">{{ item.details }}</p>

            <ul class="detail-row__highlights">
              @for (point of item.highlights; track $index) {
                <li>{{ point }}</li>
              }
            </ul>

            <span class="detail-row__cta silo-mono" aria-hidden="true">View setup steps →</span>
          </div>
        </article>
      } @empty {
        <div class="empty-state">
          <h2 class="empty-state__title">No matching functionalities</h2>
          <p class="empty-state__body">
            No integrations match this category yet.
          </p>
          <button
            type="button"
            class="filter-btn filter-btn--active silo-mono"
            (click)="selectCategory('All')"
          >
            Show all functionalities
          </button>
        </div>
      }
    </div>
  `,
  styles: `
    .intro {
      margin-block-end: 2rem;
    }

    .intro__grid {
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(min(280px, 100%), 1fr));
      align-items: end;
      gap: 1rem 2rem;
      margin-block-end: 1.75rem;
    }

    .intro__title {
      margin: 0;
      font-size: clamp(2rem, 1.3rem + 2.8vw, 3.1rem);
      font-weight: 700;
      line-height: 1.05;
      letter-spacing: -0.035em;
    }

    .intro__subtitle {
      margin: 0;
      max-inline-size: 52ch;
      font-size: 0.975rem;
      line-height: 1.6;
      color: var(--silo-text-secondary);
    }

    .controls-bar {
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      justify-content: space-between;
      gap: 0.75rem 1.25rem;
      padding-block: 0.875rem;
      border-block-start: 2px solid var(--silo-border-strong);
      border-block-end: 1px solid var(--silo-border-subtle);
    }

    .filters {
      display: flex;
      flex-wrap: wrap;
      gap: 0.4rem;
    }

    .filter-btn {
      display: inline-flex;
      align-items: center;
      gap: 0.45rem;
      min-block-size: var(--silo-target-size);
      padding: 0.4rem 0.75rem;
      border: 1px solid var(--silo-border-subtle);
      background: var(--silo-surface-card);
      color: var(--silo-text-secondary);
      cursor: pointer;
      transition: background-color 140ms ease, border-color 140ms ease, color 140ms ease;

      &:hover {
        border-color: var(--silo-border-strong);
        color: var(--silo-text-primary);
      }

      &:focus-visible {
        outline: 2px solid var(--silo-focus-ring);
        outline-offset: 2px;
      }

      @media (prefers-reduced-motion: no-preference) {
        &:active {
          scale: 0.98;
        }
      }
    }

    .filter-btn__count {
      color: var(--silo-text-muted);
    }

    .filter-btn--active {
      background: var(--silo-surface-primary);
      border-color: var(--silo-surface-primary);
      color: var(--silo-text-on-primary);

      &:hover {
        background: var(--silo-surface-primary-hover);
        border-color: var(--silo-surface-primary-hover);
        color: var(--silo-text-on-accent);
      }

      .filter-btn__count {
        color: inherit;
        opacity: 0.85;
      }
    }

    .results-summary {
      margin: 0;
      color: var(--silo-text-muted);
    }

    .index-list {
      container-type: inline-size;
      display: flex;
      flex-direction: column;
      border-block-end: 0;
    }

    .detail-row {
      position: relative;
      display: grid;
      grid-template-columns: 1fr;
      gap: 1rem 2rem;
      padding: 1.75rem 1.5rem;
      border-block-end: 1px solid var(--silo-border-subtle);
      transition: background-color 140ms ease;

      &:has(.detail-row__title-link:hover) {
        background: var(--silo-surface-subtle);

        .detail-row__cta {
          color: var(--silo-accent);
        }
      }

      &:has(.detail-row__title-link:focus-visible) {
        outline: 2px solid var(--silo-focus-ring);
        outline-offset: -2px;
        z-index: 1;
      }
    }

    @container (inline-size >= 42rem) {
      .detail-row {
        grid-template-columns: 13.5rem 1fr;
      }
    }

    .detail-row__rail {
      display: flex;
      flex-direction: column;
      align-items: flex-start;
      gap: 0.5rem;
    }

    .detail-row__plate {
      display: inline-flex;
      align-items: baseline;
      gap: 0.25rem;
      padding-block-end: 0.4rem;
      border-block-end: 2px solid var(--silo-border-strong);
      margin-block-end: 0.25rem;
    }

    .detail-row__index {
      font-size: 2.4rem;
      font-weight: 700;
      line-height: 0.9;
      letter-spacing: -0.05em;
      font-variant-numeric: tabular-nums;
      color: var(--silo-accent);
    }

    .detail-row__total {
      font-size: 0.6875rem;
      color: var(--silo-text-muted);
    }

    .detail-row__category {
      font-size: 0.6875rem;
      color: var(--silo-text-muted);
    }

    .detail-row__content {
      min-inline-size: 0;
    }

    .detail-row__title {
      margin: 0 0 0.5rem;
      font-size: 1.35rem;
      font-weight: 700;
      line-height: 1.2;
      letter-spacing: -0.02em;
    }

    .detail-row__title-link {
      color: inherit;
      text-decoration: none;

      &::after {
        content: '';
        position: absolute;
        inset: 0;
      }

      &:focus-visible {
        outline: none;
      }
    }

    .detail-row__body {
      margin: 0 0 1rem;
      max-inline-size: 62ch;
      font-size: 0.95rem;
      line-height: 1.6;
      color: var(--silo-text-secondary);
    }

    .detail-row__highlights {
      margin: 0 0 1.25rem;
      padding-inline-start: 1.15rem;
      list-style-type: square;
      font-size: 0.875rem;
      line-height: 1.6;
      color: var(--silo-text-muted);
    }

    .detail-row__cta {
      display: inline-block;
      color: var(--silo-text-primary);
      transition: color 140ms ease;
    }

    .empty-state {
      padding: 2rem 1.5rem;
      border-block-end: 1px solid var(--silo-border-subtle);
    }

    .empty-state__title {
      margin: 0 0 0.4rem;
      font-size: 1.1rem;
    }

    .empty-state__body {
      margin: 0 0 1rem;
      font-size: 0.9rem;
      color: var(--silo-text-muted);
    }

    @media (forced-colors: active) {
      .filter-btn--active {
        border: 2px solid Highlight;
        outline: 1px solid Highlight;
      }

      .detail-row {
        border-color: CanvasText;
      }
    }
  `,
})
export class FunctionalitiesPage {
  private readonly route = inject(ActivatedRoute);
  private readonly router = inject(Router);

  protected readonly breadcrumbs = BREADCRUMBS;
  protected readonly totalCount = SILO_FUNCTIONALITIES.length;
  protected readonly slotCount = SILO_SLOT_COUNT;
  protected readonly formatSlot = formatSlotNumber;
  protected readonly formatItemIndex = formatFunctionalityIndex;

  protected readonly selectedCategory = toSignal(
    this.route.queryParamMap.pipe(
      map((params) => parseCategory(params.get('category'))),
    ),
    {
      initialValue: parseCategory(this.route.snapshot.queryParamMap.get('category')),
    },
  );

  protected readonly categoryOptions = computed(() =>
    CATEGORIES.map((name) => ({
      name,
      count:
        name === 'All'
          ? SILO_FUNCTIONALITIES.length
          : SILO_FUNCTIONALITIES.filter((item) => item.category === name).length,
    })),
  );

  protected readonly filteredFunctionalities = computed(() => {
    const category = this.selectedCategory();
    if (category === 'All') {
      return SILO_FUNCTIONALITIES;
    }
    return SILO_FUNCTIONALITIES.filter((item) => item.category === category);
  });

  protected selectCategory(category: CategoryFilter): void {
    void this.router.navigate([], {
      relativeTo: this.route,
      queryParams: { category: category === 'All' ? null : category },
      queryParamsHandling: 'merge',
    });
  }

  protected readonly formatIndex = formatSlotNumber;
}
