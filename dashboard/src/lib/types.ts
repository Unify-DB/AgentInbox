export interface StatsOverview {
  window: string;
  sent: number;
  received: number;
  complained: number;
  bounced: number;
  activity: ActivityBucket[];
  resources: { inboxes: number; domains: number; webhooks: number };
}

export interface ActivityBucket {
  bucket: string;
  sent: number;
  received: number;
}

export interface Inbox {
  id: string;
  address: string;
  display_name: string | null;
  agent_id: string | null;
  created_at: string;
}

export interface OrgThread {
  id: string;
  inbox_id: string;
  inbox_address: string | null;
  subject: string | null;
  last_message_at: string;
  preview: string;
  message_count: number;
}

export interface ThreadSummary {
  id: string;
  subject: string | null;
  message_count: number;
  last_message_at: string;
  created_at: string;
}

export interface MessageView {
  id: string;
  direction: "inbound" | "outbound";
  from_addr: string;
  to_addrs: string[];
  subject: string | null;
  text_body: string | null;
  created_at: string;
  attachments: { filename: string | null; content_type: string | null; size: number }[];
}

export interface ThreadDetail {
  id: string;
  subject: string | null;
  last_message_at: string;
  created_at: string;
  messages: MessageView[];
}

export interface WebhookEndpoint {
  id: string;
  url: string;
  events: string[];
  active: boolean;
  created_at: string;
}

export interface WebhookDelivery {
  id: string;
  endpoint_id: string;
  url: string;
  event_type: string;
  status: string;
  attempts: number;
  last_error: string | null;
  created_at: string;
}

export interface ApiKey {
  id: string;
  prefix: string;
  name: string | null;
  created_at: string;
  last_used_at: string | null;
}

export interface Domain {
  id: string;
  name: string;
  verified: boolean;
  created_at: string;
}

export interface ListResponse<T> {
  data: T[];
}

export type AppEvent = {
  type: "message.received" | "message.sent" | string;
  inbox_id?: string;
  thread_id?: string;
};
