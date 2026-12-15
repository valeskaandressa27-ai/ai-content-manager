import { ContentLength } from './ai.model';
import { ContentType } from './content.model';

export type RuleFrequency = 'daily' | 'weekly';

export interface GenerationRule {
  id: number;
  name: string;
  content_type: ContentType;
  input_data: Record<string, unknown>;
  frequency: RuleFrequency;
  weekday: number | null;
  run_hour: number;
  active: boolean;
  next_run_at: string;
  last_run_at: string | null;
  last_status: string | null;
  created_at: string;
  updated_at: string;
}

export interface GenerationRuleCreatePayload {
  name: string;
  content_type: ContentType;
  product_or_service: string;
  target_audience: string | null;
  objective: string | null;
  tone: string | null;
  length: ContentLength;
  additional_info: string | null;
  use_company_context: boolean;
  frequency: RuleFrequency;
  weekday: number | null;
  run_hour: number;
}

export interface GenerationRuleUpdatePayload {
  name?: string;
  active?: boolean;
  frequency?: RuleFrequency;
  weekday?: number | null;
  run_hour?: number;
}
