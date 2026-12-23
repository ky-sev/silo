import { ChangeDetectionStrategy, Component, input } from '@angular/core';
import { RouterLink } from '@angular/router';

export interface BreadcrumbItem {
  readonly label: string;
  readonly link: string | readonly string[];
}

@Component({
  selector: 'app-breadcrumb',
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [RouterLink],
  template: `
    <nav class="breadcrumb" aria-label="Breadcrumbs">
      <ol>
        @for (item of items(); track item.label; let isLast = $last) {
          <li>
            <a [routerLink]="item.link" [attr.aria-current]="isLast ? 'page' : null">
              {{ item.label }}
            </a>
          </li>
        }
      </ol>
    </nav>
  `,
  styles: `
    :host {
      display: block;
      margin-block-end: 1.5rem;
    }

    ol {
      list-style: none;
      margin: 0;
      padding: 0;
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      gap: 0.25rem 0.5rem;
      font-family: var(--silo-font-mono);
      font-size: 0.75rem;
      letter-spacing: 0.06em;
      text-transform: uppercase;
    }

    li {
      display: inline-flex;
      align-items: center;
      gap: 0.5rem;
    }

    li + li::before {
      content: '/';
      content: '/' / '';
      color: var(--silo-accent);
      font-weight: 700;
    }

    a {
      display: inline-flex;
      align-items: center;
      min-block-size: var(--silo-target-size);
      color: var(--silo-text-muted);
      font-weight: 500;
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

      &[aria-current='page'] {
        color: var(--silo-text-primary);
        font-weight: 700;
      }
    }

    @media (forced-colors: active) {
      a[aria-current='page'] {
        text-decoration: underline;
        text-underline-offset: 3px;
      }
    }
  `,
})
export class BreadcrumbComponent {
  readonly items = input.required<readonly BreadcrumbItem[]>();
}
