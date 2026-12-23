import { isPlatformBrowser } from '@angular/common';
import { inject, Injectable, PLATFORM_ID } from '@angular/core';

export type TelemetryEventType =
  | 'page_view'
  | 'functionality_click'
  | 'cta_click'
  | 'copilot_open'
  | 'copilot_close'
  | 'external_link_click';

export interface TelemetryEventPayload {
  readonly event_type: TelemetryEventType;
  readonly route: string;
  readonly element_id?: string | null;
  readonly element_label?: string | null;
  readonly category?: string | null;
  readonly referrer?: string | null;
  readonly duration_ms?: number | null;
  readonly metadata?: Record<string, unknown>;
}

const VISITOR_STORAGE_KEY = 'silo_visitor_id';
const SESSION_STORAGE_KEY = 'silo_session_id';

@Injectable({ providedIn: 'root' })
export class TelemetryService {
  private readonly isBrowser = isPlatformBrowser(inject(PLATFORM_ID));

  private getOrCreateId(storage: Storage, key: string, prefix: string): string {
    try {
      const existing = storage.getItem(key);
      if (existing) {
        return existing;
      }
      const generated =
        typeof crypto !== 'undefined' && typeof crypto.randomUUID === 'function'
          ? `${prefix}_${crypto.randomUUID().slice(0, 12)}`
          : `${prefix}_${Math.random().toString(36).slice(2, 14)}`;
      storage.setItem(key, generated);
      return generated;
    } catch {
      return `${prefix}_anon`;
    }
  }

  track(payload: TelemetryEventPayload): void {
    if (!this.isBrowser) {
      return;
    }

    const visitorId = this.getOrCreateId(localStorage, VISITOR_STORAGE_KEY, 'vis');
    const sessionId = this.getOrCreateId(sessionStorage, SESSION_STORAGE_KEY, 'sess');

    const body = JSON.stringify({
      session_id: sessionId,
      visitor_id: visitorId,
      event_type: payload.event_type,
      route: payload.route || '/',
      element_id: payload.element_id ?? null,
      element_label: payload.element_label ?? null,
      category: payload.category ?? null,
      referrer: payload.referrer ?? (document.referrer || 'direct'),
      duration_ms: payload.duration_ms ?? null,
      metadata: payload.metadata ?? {},
    });

    void fetch('/api/telemetry/page-events', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body,
      keepalive: true,
    }).catch(() => undefined);
  }
}
