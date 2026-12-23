import { ChangeDetectionStrategy, Component, computed, effect, inject, signal } from '@angular/core';
import { toSignal } from '@angular/core/rxjs-interop';
import {
  NavigationEnd,
  Router,
  RouterLink,
  RouterLinkActive,
  RouterOutlet,
} from '@angular/router';
import {
  CopilotKitAgentContext,
  CopilotPopup,
  provideCopilotChatConfiguration,
  registerComponent,
} from '@copilotkit/angular';
import { filter, map } from 'rxjs';
import { z } from 'zod';

import { AssistantUiService } from './core/assistant-ui.service';
import {
  findFunctionalityById,
  formatFunctionalityIndex,
  SILO_FUNCTIONALITIES,
} from './core/silo-functionalities';
import { TelemetryService } from './core/telemetry.service';
import { SummaryCardComponent } from './summary-card.component';

const summaryCardSchema = z.object({
  title: z.string().describe('Short heading for the summary card'),
  summary: z.string().describe('Concise summary body text'),
  highlights: z
    .array(z.string())
    .optional()
    .describe('Optional bullet points highlighting key takeaways'),
  status: z
    .enum(['info', 'success', 'warning'])
    .optional()
    .describe('Visual emphasis level'),
});

@Component({
  selector: 'app-root',
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [
    RouterOutlet,
    RouterLink,
    RouterLinkActive,
    CopilotPopup,
    CopilotKitAgentContext,
  ],
  providers: [provideCopilotChatConfiguration({ agentId: 'default' })],
  templateUrl: './app.html',
  styleUrl: './app.scss',
})
export class App {
  private readonly router = inject(Router);
  private readonly telemetry = inject(TelemetryService);
  protected readonly assistantUi = inject(AssistantUiService);

  protected readonly title = signal('Silo');
  private lastTrackedRoute: string | null = null;
  private hasInitializedPopupEffect = false;

  private readonly currentUrl = toSignal(
    this.router.events.pipe(
      filter((event): event is NavigationEnd => event instanceof NavigationEnd),
      map((event) => event.urlAfterRedirects),
    ),
    { initialValue: this.router.url },
  );

  private readonly activeFunctionality = computed(() => {
    const cleanPath = this.currentUrl().split(/[?#]/)[0];
    const match = /^\/functionalities\/([^/]+)$/.exec(cleanPath);
    return match ? findFunctionalityById(match[1]) : undefined;
  });

  protected readonly workspaceContext = computed(() => {
    const active = this.activeFunctionality();
    return {
      description: 'Active Silo sandbox context, current route, and wired integrations',
      value: JSON.stringify({
        workspace: 'silo',
        currentRoute: this.currentUrl(),
        activeFunctionality: active
          ? {
              id: active.id,
              index: formatFunctionalityIndex(active),
              title: active.title,
              category: active.category,
              status: active.status,
              summary: active.summary,
            }
          : null,
        purpose:
          'A personal local-first sandbox for running local LLMs, CopilotKit agent UI, Langfuse observability, FastAPI/Pydantic, and Streamlit together.',
        functionalities: SILO_FUNCTIONALITIES.map((f) => ({
          id: f.id,
          index: formatFunctionalityIndex(f),
          title: f.title,
          category: f.category,
          status: f.status,
          summary: f.summary,
        })),
      }),
    };
  });

  constructor() {
    registerComponent({
      name: 'show_summary_card',
      description:
        'Render a structured summary card with a title, concise summary, and optional highlights inside the chat.',
      parameters: summaryCardSchema,
      component: SummaryCardComponent,
    });

    effect(() => {
      const route = this.currentUrl().split(/[?#]/)[0] || '/';
      if (route === this.lastTrackedRoute) {
        return;
      }
      this.lastTrackedRoute = route;
      const active = this.activeFunctionality();
      this.telemetry.track({
        event_type: active ? 'functionality_click' : 'page_view',
        route,
        element_id: active?.id ?? null,
        element_label: active?.title ?? (route === '/functionalities' ? 'Functionalities Index' : 'Overview'),
        category: active?.category ?? null,
      });
    });

    effect(() => {
      const open = this.assistantUi.popupOpen();
      if (!this.hasInitializedPopupEffect) {
        this.hasInitializedPopupEffect = true;
        return;
      }
      const route = this.currentUrl().split(/[?#]/)[0] || '/';
      const active = this.activeFunctionality();
      this.telemetry.track({
        event_type: open ? 'copilot_open' : 'copilot_close',
        route,
        element_id: 'copilot-launcher',
        element_label: 'Silo assistant',
        category: active?.category ?? null,
      });
    });
  }
}
