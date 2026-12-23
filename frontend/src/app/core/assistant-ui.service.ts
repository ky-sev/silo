import { Injectable, signal } from '@angular/core';

@Injectable({ providedIn: 'root' })
export class AssistantUiService {
  readonly popupOpen = signal(false);

  open(): void {
    this.popupOpen.set(true);
  }

  close(): void {
    this.popupOpen.set(false);
  }

  toggle(): void {
    this.popupOpen.update((open) => !open);
  }
}
