import { isPlatformBrowser } from '@angular/common';
import { Injectable, PLATFORM_ID, computed, inject, signal } from '@angular/core';

export type ServiceState =
  | 'checking'
  | 'online'
  | 'degraded'
  | 'offline'
  | 'unconfigured';

export interface StackServiceStatus {
  readonly id: string;
  readonly slotCode: string;
  readonly name: string;
  readonly state: ServiceState;
  readonly statusLabel: string;
  readonly detail: string;
  readonly endpoint: string;
  readonly guideId: string;
  readonly externalUrl?: string;
  readonly externalLabel?: string;
}

interface StackStatusResponse {
  readonly checkedAt: string;
  readonly services: readonly StackServiceStatus[];
}

const INITIAL_SERVICES: readonly StackServiceStatus[] = [
  {
    id: 'langgraph',
    slotCode: '01',
    name: 'LangGraph Agent',
    state: 'checking',
    statusLabel: 'Checking',
    detail: 'Probing local agent server…',
    endpoint: ':8123',
    guideId: 'copilotkit',
  },
  {
    id: 'local-llm',
    slotCode: '02a/b',
    name: 'Local LLM',
    state: 'checking',
    statusLabel: 'Checking',
    detail: 'Checking configured model endpoint…',
    endpoint: 'local',
    guideId: 'local-llm-docker',
  },
  {
    id: 'fastapi',
    slotCode: '03',
    name: 'FastAPI + Postgres',
    state: 'checking',
    statusLabel: 'Checking',
    detail: 'Probing backend health…',
    endpoint: ':8000',
    guideId: 'pydantic',
  },
  {
    id: 'langfuse',
    slotCode: '04',
    name: 'Langfuse Tracing',
    state: 'checking',
    statusLabel: 'Checking',
    detail: 'Checking tracing configuration…',
    endpoint: 'cloud.langfuse.com',
    guideId: 'langfuse',
  },
  {
    id: 'streamlit',
    slotCode: '05',
    name: 'Streamlit Console',
    state: 'checking',
    statusLabel: 'Checking',
    detail: 'Probing internal console…',
    endpoint: ':8501',
    guideId: 'streamlit',
  },
];

@Injectable({ providedIn: 'root' })
export class StackStatusService {
  private readonly platformId = inject(PLATFORM_ID);

  readonly services = signal<readonly StackServiceStatus[]>(INITIAL_SERVICES);
  readonly loading = signal(false);
  readonly checkedAt = signal<string | null>(null);
  readonly probeError = signal(false);

  readonly onlineCount = computed(
    () => this.services().filter((service) => service.state === 'online').length,
  );

  async refresh(): Promise<void> {
    if (!isPlatformBrowser(this.platformId)) {
      return;
    }

    this.loading.set(true);
    this.probeError.set(false);

    try {
      const res = await fetch('/api/status', { cache: 'no-store' });
      if (!res.ok) {
        throw new Error(`Status probe returned ${res.status}`);
      }
      const data = (await res.json()) as StackStatusResponse;
      if (Array.isArray(data.services) && data.services.length > 0) {
        this.services.set(data.services);
        this.checkedAt.set(data.checkedAt);
      }
    } catch {
      this.probeError.set(true);
      this.services.update((items) =>
        items.map((item) =>
          item.state === 'checking'
            ? {
                ...item,
                state: 'offline',
                statusLabel: 'Unavailable',
                detail: 'Status probe unreachable',
              }
            : item,
        ),
      );
    } finally {
      this.loading.set(false);
    }
  }
}
