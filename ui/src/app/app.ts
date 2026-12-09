import { Component, computed, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { MOCK_SESSIONS, QUICK_PROMPTS } from './data/mock-data';
import { ChatSession } from './models/chat.models';

// Mentor notes for this step:
// 1. Standalone component: no NgModule needed (modern Angular default).
// 2. Signals hold LOCAL UI state only (selected chat, sidebar, typed text).
//    Nothing here calls the backend - that integration comes in a later step.
// 3. Mock data is imported from data/mock-data.ts so the template stays clean.

@Component({
  imports: [FormsModule],
  selector: 'app-root',
  styleUrl: './app.css',
  templateUrl: './app.html',
})
export class App {
  protected readonly appTitle = 'Sales Insights AI';
  protected readonly sessions = signal<ChatSession[]>(MOCK_SESSIONS);
  protected readonly quickPrompts = QUICK_PROMPTS;

  protected readonly activeSessionId = signal(MOCK_SESSIONS[0].id);
  protected readonly sidebarOpen = signal(true);
  protected readonly draft = signal('');

  protected readonly activeSession = computed(
    () =>
      this.sessions().find((s) => s.id === this.activeSessionId()) ??
      this.sessions()[0],
  );

  protected selectSession(id: string): void {
    this.activeSessionId.set(id);
  }

  protected toggleSidebar(): void {
    this.sidebarOpen.update((open) => !open);
  }

  protected useQuickPrompt(question: string): void {
    // Local only for now: fills the composer so the user can see the flow.
    // It does NOT send anything to the agent yet.
    this.draft.set(question);
  }
}
