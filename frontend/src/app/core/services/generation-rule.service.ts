import { HttpClient } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import { Observable } from 'rxjs';

import {
  GenerationRule,
  GenerationRuleCreatePayload,
  GenerationRuleUpdatePayload,
} from '../models/generation-rule.model';
import { API_URL } from './api';

@Injectable({ providedIn: 'root' })
export class GenerationRuleService {
  private readonly http = inject(HttpClient);
  private readonly url = `${API_URL}/generation-rules`;

  list(): Observable<GenerationRule[]> {
    return this.http.get<GenerationRule[]>(this.url);
  }

  create(payload: GenerationRuleCreatePayload): Observable<GenerationRule> {
    return this.http.post<GenerationRule>(this.url, payload);
  }

  update(id: number, payload: GenerationRuleUpdatePayload): Observable<GenerationRule> {
    return this.http.patch<GenerationRule>(`${this.url}/${id}`, payload);
  }

  delete(id: number): Observable<void> {
    return this.http.delete<void>(`${this.url}/${id}`);
  }
}
