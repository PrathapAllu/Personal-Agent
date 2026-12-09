// Shared shapes for the chat UI.
// Enterprise habit: define the contract (types) FIRST, before components.
// Later, the FastAPI responses must match these interfaces.

export type MessageRole = 'user' | 'assistant';

export interface SourceCitation {
  source: string;
  page: number;
}

export interface ChatMessage {
  id: string;
  role: MessageRole;
  text: string;
  citations?: SourceCitation[];
}

export interface ChatSession {
  id: string;
  title: string;
  messages: ChatMessage[];
}

export interface QuickPrompt {
  label: string;
  question: string;
}
