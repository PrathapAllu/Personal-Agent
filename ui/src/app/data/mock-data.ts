import { ChatSession, QuickPrompt } from '../models/chat.models';

// TEMPORARY mock data.
//
// Why this file exists (mentor note):
// Right now there is NO backend connection. The page must still look and
// behave like the real product so we can review the design early.
// When we integrate later, FastAPI responses will replace this file -
// the components and templates should not need to change.
//
// Values below mirror the real sample fixtures (data/sales.csv, docs/).

export const MOCK_SESSIONS: ChatSession[] = [
  {
    id: 'session-october-sales',
    title: 'October sales and invoice',
    messages: [
      {
        id: 'm1',
        role: 'user',
        text: 'How many orders are pending, and what were total sales in October 2024?',
      },
      {
        id: 'm2',
        role: 'assistant',
        text: 'There are 3 orders currently pending. Total October 2024 sales were $2,284.99.',
      },
      {
        id: 'm3',
        role: 'user',
        text: 'What are the line items in the invoice?',
      },
      {
        id: 'm4',
        role: 'assistant',
        text: 'The invoice lists the items shown in the retrieved document excerpt.',
        citations: [{ source: 'invoice_sample.txt', page: 1 }],
      },
    ],
  },
  {
    id: 'session-payment-terms',
    title: 'Payment terms question',
    messages: [
      {
        id: 'm5',
        role: 'user',
        text: 'What are the payment terms in invoice A?',
      },
      {
        id: 'm6',
        role: 'assistant',
        text: 'Mock answer for layout review. Real answers will come from the agent.',
        citations: [{ source: 'invoice_sample.txt', page: 1 }],
      },
    ],
  },
  {
    id: 'session-new-sales',
    title: 'New chat',
    messages: [],
  },
];

export const QUICK_PROMPTS: QuickPrompt[] = [
  { label: 'Pending orders', question: 'How many orders are pending?' },
  { label: 'October sales', question: 'What were total sales in October 2024?' },
  {
    label: 'Invoice line items',
    question: 'What are the line items in the invoice?',
  },
  {
    label: 'Sales + invoice',
    question: 'Show total sales for October and the payment terms in invoice A.',
  },
];
