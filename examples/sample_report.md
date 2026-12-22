# Relatório de revisão de acessos

Data de referência: 2026-12-22

## Resumo

- Contas analisadas: 42
- Crítico: 1
- Alto: 4
- Médio: 1
- Confirmar: 2
- Sem sinalização: 34

## Mapeamento de colunas detectado

- `username` → Usuário/login
- `name` → Nome
- `account_owner` → Dono da conta
- `department` → Departamento
- `employment_status` → Status (ativo/desligado)
- `approving_manager` → Gestor aprovador
- `access_level` → Nível/perfil de acesso
- `privilege_justification` → Justificativa do privilégio
- `privilege_type` → Tipo de privilégio
- `privilege_start` → Início do privilégio
- `privilege_end` → Conclusão do privilégio
- `privilege_last_review` → Última revisão do privilégio
- `last_login` → Último login/acesso
- `termination_date` → Data de desligamento

## Melhorias da própria planilha

- [Médio] Campo vazio: Dono da conta: 2 de 42 conta(s) sem dono da conta preenchido. Sugestão: Preencha na origem ou confirme com o gestor; campo vazio vira achado ou item para confirmar.
- [Médio] Campo vazio: Gestor aprovador: 3 de 42 conta(s) sem gestor aprovador preenchido. Sugestão: Preencha na origem ou confirme com o gestor; campo vazio vira achado ou item para confirmar.

## Achados

### diego.rocha — Diego Rocha

- Departamento: RH
- Severidade final: **Crítico**
- [Crítico] Login após desligamento: Login após desligamento — possível incidente até provar o contrário. Ação: Bloquear já, preservar logs e investigar como possível incidente.

### paulo.vieira — Paulo Vieira

- Departamento: RH
- Severidade final: **Alto**
- [Alto] Privilégio sem fundamento: Acesso privilegiado sem fundamento da liberação. Ação: Justificar com fundamento e aprovador, reduzir ou revogar.

### vinicius.cardoso — Vinicius Cardoso

- Departamento: Comercial
- Severidade final: **Alto**
- [Alto] Ex-funcionário com acesso ativo: Ex-funcionário com acesso ativo, sem login após a saída. É a sorte para o lado da empresa, e empresa não deve brincar com a sorte; deve ter processos bem desenhados, funcionais e testados. Ação: Bloquear já e testar o processo de desligamento.

### admin

- Departamento: TI
- Severidade final: **Alto**
- [Alto] Conta genérica: Conta genérica/compartilhada sem dono individual — nunca aceita; conta precisa ter dono. Ação: Bloquear ou vincular a uma pessoa dona responsável.
- [Alto] Privilégio sem fundamento: Acesso privilegiado sem fundamento da liberação. Ação: Justificar com fundamento e aprovador, reduzir ou revogar.
- [Médio] Sem gestor aprovador (combinado): Sem gestor aprovador em conta com outro sinal de risco — imagine quanta coisa sem filtro foi liberada. Ação: Identificar quem liberou e confirmar necessidade por escrito.

### suporte.externo — Conta compartilhada

- Departamento: Suporte
- Severidade final: **Alto**
- [Alto] Conta genérica: Conta genérica/compartilhada sem dono individual — nunca aceita; conta precisa ter dono. Ação: Bloquear ou vincular a uma pessoa dona responsável.
- [Alto] Privilégio sem fundamento: Acesso privilegiado sem fundamento da liberação. Ação: Justificar com fundamento e aprovador, reduzir ou revogar.

### eduardo.martins — Eduardo Martins

- Departamento: Financeiro
- Severidade final: **Médio**
- [Médio] Conta dormente: Conta dormente há 143 dias combinada com conta sem gestor aprovador. Ação: Gestor confirma necessidade por escrito ou revogar.
- [Médio] Sem gestor aprovador (combinado): Sem gestor aprovador em conta com outro sinal de risco — imagine quanta coisa sem filtro foi liberada. Ação: Identificar quem liberou e confirmar necessidade por escrito.

### hugo.alves — Hugo Alves

- Departamento: Comercial
- Severidade final: **Confirmar**
- [Confirmar] Conta dormente: Conta dormente há 165 dias — confirmar necessidade com o gestor. Se está parada, ou a pessoa nem sabe que tem acesso ou não faz parte do trabalho dela. Ação: Confirmar necessidade/filtro com o gestor.

### lucas.barros — Lucas Barros

- Departamento: Financeiro
- Severidade final: **Confirmar**
- [Confirmar] Sem gestor aprovador: Sem gestor aprovador — sinal de alerta. Imagine quanta coisa sem filtro foi liberada. Ação: Confirmar quem liberou e quem aprova a necessidade.
