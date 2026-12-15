import { DatePipe } from '@angular/common';
import { Component, OnInit, computed, inject, signal } from '@angular/core';
import { FormBuilder, ReactiveFormsModule, Validators } from '@angular/forms';
import { RouterLink } from '@angular/router';

import { ContentType } from '../../core/models/content.model';
import { GenerationRule, RuleFrequency } from '../../core/models/generation-rule.model';
import { apiErrorMessage } from '../../core/services/api-error';
import { ConfirmService } from '../../core/services/confirm.service';
import { GenerationRuleService } from '../../core/services/generation-rule.service';
import { ToastService } from '../../core/services/toast.service';
import { EmptyStateComponent } from '../../shared/components/empty-state.component';
import { FieldErrorComponent } from '../../shared/components/field-error.component';
import { IconComponent } from '../../shared/components/icon.component';
import { LoadingComponent } from '../../shared/components/loading.component';
import { CONTENT_TYPES, TONES, contentTypeLabel } from '../../shared/constants/options';
import { emptyToNull } from '../../shared/utils';

export const WEEKDAYS = ['Segunda', 'Terça', 'Quarta', 'Quinta', 'Sexta', 'Sábado', 'Domingo'];
const HOURS = Array.from({ length: 24 }, (_, hour) => hour);

export function scheduleText(rule: Pick<GenerationRule, 'frequency' | 'weekday' | 'run_hour'>): string {
  const hour = `${String(rule.run_hour).padStart(2, '0')}h`;
  return rule.frequency === 'weekly' && rule.weekday !== null
    ? `${rule.weekday >= 5 ? 'Todo' : 'Toda'} ${WEEKDAYS[rule.weekday].toLowerCase()}${rule.weekday >= 5 ? '' : '-feira'} às ${hour}`
    : `Todos os dias às ${hour}`;
}

export function ruleStatusText(status: string | null): string {
  switch (status) {
    case 'success':
      return 'Gerado';
    case 'limit_reached':
      return 'Aguardando o limite diário renovar';
    case 'failed':
      return 'Falha da IA, tentará de novo';
    default:
      return 'Ainda não executou';
  }
}

@Component({
  selector: 'app-schedule-list',
  imports: [DatePipe, ReactiveFormsModule, RouterLink, EmptyStateComponent, FieldErrorComponent, IconComponent, LoadingComponent],
  template: `
    <div class="page-head">
      <div>
        <h1>Agendamentos</h1>
        <p>A IA gera conteúdos automaticamente e os envia para <a routerLink="/contents">Conteúdos</a> como “Aguardando aprovação”. Nada é publicado sozinho.</p>
      </div>
    </div>

    <div class="split">
      <section class="card" aria-labelledby="rules-title">
        <div class="card-title"><h2 id="rules-title">Minhas regras</h2></div>
        @if (loading()) {
          <app-loading text="Carregando regras..." />
        } @else if (error()) {
          <div class="alert alert-error" role="alert">{{ error() }}</div>
        } @else if (rules().length === 0) {
          <app-empty-state icon="sparkles" title="Nenhuma regra ainda" message="Crie uma regra ao lado para gerar conteúdo automaticamente." />
        } @else {
          <ul style="list-style:none;margin:0;padding:0">
            @for (rule of rules(); track rule.id) {
              <li style="padding:.85rem 0;border-bottom:1px solid var(--border)">
                <div style="display:flex;justify-content:space-between;gap:.5rem;align-items:flex-start;flex-wrap:wrap">
                  <div>
                    <strong>{{ rule.name }}</strong>
                    <span class="badge badge-primary" style="margin-left:.4rem">{{ typeLabel(rule.content_type) }}</span>
                    @if (!rule.active) { <span class="badge badge-draft" style="margin-left:.4rem">Pausada</span> }
                    <div class="muted small">{{ scheduleOf(rule) }}</div>
                    @if (rule.active) {
                      <div class="muted small">Próxima execução: {{ rule.next_run_at | date: 'dd/MM/yyyy HH:mm' }}</div>
                    }
                    <div class="muted small">Último resultado: {{ statusOf(rule) }}</div>
                  </div>
                  <div class="actions" style="display:flex;gap:.25rem">
                    <button type="button" class="btn btn-secondary btn-sm" [disabled]="busyId() === rule.id" (click)="toggle(rule)">
                      {{ rule.active ? 'Pausar' : 'Reativar' }}
                    </button>
                    <button type="button" class="btn btn-ghost btn-sm" [disabled]="busyId() === rule.id" (click)="remove(rule)" [attr.aria-label]="'Excluir regra ' + rule.name">
                      <app-icon name="trash" />
                    </button>
                  </div>
                </div>
              </li>
            }
          </ul>
        }
      </section>

      <section class="card" aria-labelledby="new-rule-title">
        <div class="card-title"><h2 id="new-rule-title">Nova regra</h2></div>
        <form [formGroup]="form" (ngSubmit)="create()" novalidate>
          <div class="field">
            <label for="name">Nome da regra</label>
            <input id="name" class="input" type="text" formControlName="name" maxlength="150" placeholder="Ex.: Legenda semanal do esmalte"
              [attr.aria-invalid]="form.controls.name.invalid && form.controls.name.touched" aria-describedby="name-error" />
            <app-field-error [control]="form.controls.name" id="name-error" minLengthText="Informe ao menos 2 caracteres." />
          </div>
          <div class="field">
            <label for="content_type">Tipo de conteúdo</label>
            <select id="content_type" class="select" formControlName="content_type">
              @for (t of contentTypes; track t.value) { <option [value]="t.value">{{ t.label }}</option> }
            </select>
          </div>
          <div class="field">
            <label for="product_or_service">Produto ou serviço</label>
            <input id="product_or_service" class="input" type="text" formControlName="product_or_service" maxlength="200"
              [attr.aria-invalid]="form.controls.product_or_service.invalid && form.controls.product_or_service.touched" aria-describedby="product-error" />
            <app-field-error [control]="form.controls.product_or_service" id="product-error" />
          </div>
          <div class="field">
            <label for="objective">Objetivo (opcional)</label>
            <input id="objective" class="input" type="text" formControlName="objective" maxlength="300" />
          </div>
          <div class="field">
            <label for="target_audience">Público-alvo (opcional)</label>
            <input id="target_audience" class="input" type="text" formControlName="target_audience" maxlength="300" />
          </div>
          <div class="field">
            <label for="tone">Tom (opcional)</label>
            <select id="tone" class="select" formControlName="tone">
              <option value="">Automático</option>
              @for (tone of tones; track tone) { <option [value]="tone">{{ tone }}</option> }
            </select>
          </div>
          <div class="form-grid">
            <div class="field">
              <label for="frequency">Frequência</label>
              <select id="frequency" class="select" formControlName="frequency">
                <option value="daily">Diária</option>
                <option value="weekly">Semanal</option>
              </select>
            </div>
            <div class="field">
              <label for="run_hour">Horário</label>
              <select id="run_hour" class="select" formControlName="run_hour">
                @for (h of hours; track h) { <option [value]="h">{{ h < 10 ? '0' + h : h }}h</option> }
              </select>
            </div>
            @if (weekly()) {
              <div class="field full">
                <label for="weekday">Dia da semana</label>
                <select id="weekday" class="select" formControlName="weekday">
                  @for (d of weekdays; track $index) { <option [value]="$index">{{ d }}</option> }
                </select>
              </div>
            }
          </div>
          <div class="field">
            <label style="display:flex;gap:.5rem;align-items:center">
              <input type="checkbox" formControlName="use_company_context" /> Usar os dados da minha empresa
            </label>
          </div>
          <p class="muted small">Cada execução usa 1 geração do seu limite diário. Horário no fuso de Brasília.</p>
          <button type="submit" class="btn btn-primary btn-block" [disabled]="saving()">
            @if (saving()) { <span class="spinner" aria-hidden="true"></span> } Criar regra
          </button>
        </form>
      </section>
    </div>
  `,
})
export class ScheduleListComponent implements OnInit {
  private readonly fb = inject(FormBuilder);
  private readonly service = inject(GenerationRuleService);
  private readonly toast = inject(ToastService);
  private readonly confirm = inject(ConfirmService);

  protected readonly contentTypes = CONTENT_TYPES;
  protected readonly tones = TONES;
  protected readonly weekdays = WEEKDAYS;
  protected readonly hours = HOURS;

  protected readonly rules = signal<GenerationRule[]>([]);
  protected readonly loading = signal(true);
  protected readonly error = signal<string | null>(null);
  protected readonly saving = signal(false);
  protected readonly busyId = signal<number | null>(null);

  protected readonly form = this.fb.nonNullable.group({
    name: ['', [Validators.required, Validators.minLength(2), Validators.maxLength(150)]],
    content_type: ['instagram_caption' as ContentType],
    product_or_service: ['', [Validators.required, Validators.maxLength(200)]],
    objective: [''],
    target_audience: [''],
    tone: [''],
    frequency: ['weekly' as RuleFrequency],
    weekday: [0],
    run_hour: [8],
    use_company_context: [true],
  });
  private readonly frequency = signal<RuleFrequency>('weekly');
  protected readonly weekly = computed(() => this.frequency() === 'weekly');

  constructor() {
    this.form.controls.frequency.valueChanges.subscribe((value) => this.frequency.set(value));
  }

  ngOnInit(): void {
    this.service.list().subscribe({
      next: (rules) => {
        this.rules.set(rules);
        this.loading.set(false);
      },
      error: (err: unknown) => {
        this.error.set(apiErrorMessage(err));
        this.loading.set(false);
      },
    });
  }

  protected typeLabel(type: string): string {
    return contentTypeLabel(type);
  }

  protected scheduleOf(rule: GenerationRule): string {
    return scheduleText(rule);
  }

  protected statusOf(rule: GenerationRule): string {
    return ruleStatusText(rule.last_status);
  }

  protected create(): void {
    this.form.markAllAsTouched();
    if (this.form.invalid || this.saving()) return;
    const v = this.form.getRawValue();
    this.saving.set(true);
    this.service
      .create({
        name: v.name.trim(),
        content_type: v.content_type,
        product_or_service: v.product_or_service.trim(),
        objective: emptyToNull(v.objective),
        target_audience: emptyToNull(v.target_audience),
        tone: emptyToNull(v.tone),
        length: 'medium',
        additional_info: null,
        use_company_context: v.use_company_context,
        frequency: v.frequency,
        weekday: v.frequency === 'weekly' ? Number(v.weekday) : null,
        run_hour: Number(v.run_hour),
      })
      .subscribe({
        next: (rule) => {
          this.rules.update((list) => [...list, rule]);
          this.saving.set(false);
          this.form.patchValue({ name: '', product_or_service: '', objective: '', target_audience: '', tone: '' });
          this.form.markAsUntouched();
          this.toast.success('Regra criada.');
        },
        error: (err: unknown) => {
          this.saving.set(false);
          this.toast.error(apiErrorMessage(err));
        },
      });
  }

  protected toggle(rule: GenerationRule): void {
    this.busyId.set(rule.id);
    this.service.update(rule.id, { active: !rule.active }).subscribe({
      next: (updated) => {
        this.rules.update((list) => list.map((r) => (r.id === updated.id ? updated : r)));
        this.busyId.set(null);
        this.toast.success(updated.active ? 'Regra reativada.' : 'Regra pausada.');
      },
      error: (err: unknown) => {
        this.busyId.set(null);
        this.toast.error(apiErrorMessage(err));
      },
    });
  }

  protected async remove(rule: GenerationRule): Promise<void> {
    const ok = await this.confirm.confirm({
      title: 'Excluir regra?',
      message: `“${rule.name}” deixará de gerar conteúdo. Conteúdos já gerados não são apagados.`,
      confirmText: 'Excluir',
    });
    if (!ok) return;
    this.busyId.set(rule.id);
    this.service.delete(rule.id).subscribe({
      next: () => {
        this.rules.update((list) => list.filter((r) => r.id !== rule.id));
        this.busyId.set(null);
        this.toast.success('Regra excluída.');
      },
      error: (err: unknown) => {
        this.busyId.set(null);
        this.toast.error(apiErrorMessage(err));
      },
    });
  }
}
