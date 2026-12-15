# Geração agendada

Regras (`/api/generation-rules`) geram conteúdo automaticamente e o enviam para a **fila de aprovação** (`pending_approval`). Nada é publicado sem aprovação.

## Como funciona
1. O usuário cria uma regra: tipo de conteúdo, tema, frequência (`daily` ou `weekly` + dia da semana) e hora local (fuso `USAGE_TIMEZONE`). Máximo de 10 regras por usuário.
2. O workflow `.github/workflows/scheduled-generation.yml` roda a cada hora e chama `POST /api/internal/run-scheduled` com o header `X-Scheduler-Token`.
3. O endpoint executa até 10 regras vencidas por chamada, usando o **mesmo limite diário** da geração manual:
   - limite atingido: a regra não avança e volta a ser tentada quando o limite renovar;
   - falha da IA: não consome o limite, a regra não avança e é tentada no próximo ciclo;
   - sucesso: cria o conteúdo `pending_approval`, registra a geração e calcula a próxima execução.

## Ativação (somente quando decidir ir para produção)
1. **Migration (cria só a tabela `generation_rules`, sem alterar nada existente):**
   `cd backend && alembic upgrade head` apontando para o banco de produção (com backup antes).
2. **Token:** gere um valor aleatório com 32+ caracteres (ex.: `openssl rand -hex 32`) e configure:
   - Vercel: variável `SCHEDULER_TOKEN`;
   - GitHub (Settings > Secrets and variables > Actions): `SCHEDULER_TOKEN` (mesmo valor) e `SCHEDULER_URL`
     (`https://<dominio-publico>/api/internal/run-scheduled`; use um domínio sem Deployment Protection).
3. Sem `SCHEDULER_TOKEN` (ou com menos de 32 caracteres) o endpoint responde 503 e fica desligado. Sem os secrets, o workflow não faz nada.

## Observações
- Disparo manual: Actions > "Geração agendada" > Run workflow.
- O cron do GitHub pode atrasar alguns minutos e é pausado em repositórios sem atividade por 60 dias.
- Execuções concorrentes são evitadas pelo `concurrency` do workflow.
