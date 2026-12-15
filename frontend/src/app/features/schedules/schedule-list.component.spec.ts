import { provideRouter } from '@angular/router';
import { TestBed } from '@angular/core/testing';
import { of } from 'rxjs';
import { describe, expect, it, vi } from 'vitest';

import { GenerationRule } from '../../core/models/generation-rule.model';
import { GenerationRuleService } from '../../core/services/generation-rule.service';
import { ScheduleListComponent, ruleStatusText, scheduleText } from './schedule-list.component';

const RULE: GenerationRule = {
  id: 1,
  name: 'Legenda semanal',
  content_type: 'instagram_caption',
  input_data: { product_or_service: 'Esmalte' },
  frequency: 'weekly',
  weekday: 0,
  run_hour: 8,
  active: true,
  next_run_at: '2026-12-21T11:00:00Z',
  last_run_at: null,
  last_status: null,
  created_at: '2026-12-15T00:00:00Z',
  updated_at: '2026-12-15T00:00:00Z',
};

describe('ScheduleListComponent', () => {
  function setup(rules: GenerationRule[]) {
    const service = {
      list: vi.fn(() => of(rules)),
      create: vi.fn((payload: { name: string }) => of({ ...RULE, id: 2, name: payload.name })),
      update: vi.fn((id: number, payload: { active?: boolean }) => of({ ...RULE, id, active: payload.active ?? true })),
      delete: vi.fn(() => of(void 0)),
    };
    TestBed.configureTestingModule({
      providers: [provideRouter([]), { provide: GenerationRuleService, useValue: service }],
    });
    const fixture = TestBed.createComponent(ScheduleListComponent);
    fixture.detectChanges();
    return { fixture, service, el: fixture.nativeElement as HTMLElement };
  }

  it('lista as regras com a frequência legível', () => {
    const { el } = setup([RULE]);
    expect(el.textContent).toContain('Legenda semanal');
    expect(el.textContent).toContain('Toda segunda-feira às 08h');
  });

  it('mostra estado vazio sem regras', () => {
    const { el } = setup([]);
    expect(el.textContent).toContain('Nenhuma regra ainda');
  });

  it('não envia o formulário inválido', () => {
    const { fixture, service, el } = setup([]);
    el.querySelector<HTMLFormElement>('form')!.dispatchEvent(new Event('submit'));
    fixture.detectChanges();
    expect(service.create).not.toHaveBeenCalled();
  });

  it('cria regra semanal com os campos informados', () => {
    const { fixture, service, el } = setup([]);
    const set = (id: string, value: string) => {
      const input = el.querySelector<HTMLInputElement>(`#${id}`)!;
      input.value = value;
      input.dispatchEvent(new Event('input'));
    };
    set('name', 'Post da semana');
    set('product_or_service', 'Esmalte vegano');
    fixture.detectChanges();
    el.querySelector<HTMLFormElement>('form')!.dispatchEvent(new Event('submit'));
    fixture.detectChanges();
    expect(service.create).toHaveBeenCalledTimes(1);
    const payload = service.create.mock.calls[0][0] as Record<string, unknown>;
    expect(payload).toMatchObject({
      name: 'Post da semana',
      product_or_service: 'Esmalte vegano',
      frequency: 'weekly',
      weekday: 0,
      run_hour: 8,
      objective: null,
    });
    expect(el.textContent).toContain('Post da semana');
  });

  it('pausa uma regra ativa', () => {
    const { fixture, service, el } = setup([RULE]);
    const button = Array.from(el.querySelectorAll('button')).find((b) => b.textContent?.includes('Pausar'))!;
    button.click();
    fixture.detectChanges();
    expect(service.update).toHaveBeenCalledWith(1, { active: false });
    expect(el.textContent).toContain('Reativar');
  });

  it('traduz agenda e status', () => {
    expect(scheduleText({ frequency: 'daily', weekday: null, run_hour: 9 })).toBe('Todos os dias às 09h');
    expect(scheduleText({ frequency: 'weekly', weekday: 5, run_hour: 18 })).toBe('Todo sábado às 18h');
    expect(ruleStatusText('limit_reached')).toContain('limite diário');
    expect(ruleStatusText(null)).toBe('Ainda não executou');
  });
});
