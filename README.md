# Access Review Tool — Revisão de Acessos

**Em 10 segundos:** você entrega a lista de usuários de um sistema e a
ferramenta devolve quem é risco agora — ex-funcionário ainda ativo, conta
sem dono, privilégio esquecido — com severidade e ação do auditor.

```mermaid
flowchart LR
    A["📋 Sua planilha<br/>do jeito que ela está"] --> B["🔎 5 regras de auditoria<br/>dono · desligamento · privilégio<br/>dormência · aprovador"]
    B --> C["🚨 Relatório de achados<br/>severidade + ação do auditor"]
```

```text
📋 Sua planilha  →  🔎 5 regras de auditoria  →  🚨 Relatório de achados
```

> Todos os dados deste repositório são fictícios, criados para estudo e
> portfólio. Nenhuma conta, pessoa ou empresa real está representada.

## Anexe sua planilha do jeito que ela está

Não precisa arrumar a planilha antes. A ferramenta detecta sozinha:

- **Separador:** vírgula, ponto e vírgula, tab ou barra vertical
- **Codificação:** UTF-8 ou latin-1 (Excel antigo)
- **Cabeçalhos em português ou inglês:** `Usuário`, `login`, `Gestor`,
  `manager`, `Perfil`, `access_level`, `Último Acesso`, `last_login`…
- **Datas variadas:** `AAAA-MM-DD`, `DD/MM/AAAA`, `DD-MM-AAAA`
- **Excel:** `.xlsx` direto, se a biblioteca `openpyxl` estiver instalada
  (`pip install openpyxl`); sem ela, a ferramenta avisa e pede CSV

O relatório mostra o **mapeamento de colunas detectado** e uma seção de
**melhorias da própria planilha**: coluna faltando, linha e usuário
duplicados, campo vazio, data inválida ou futura, status desconhecido,
gestor igual ao próprio usuário, e-mail no lugar do login e espaços/caixa
inconsistentes — cada item com sugestão prática. Se faltar uma coluna
importante, a regra ligada a ela é pausada com aviso, sem quebrar e sem
condenar todo mundo.

**Privacidade:** tudo roda local, no seu PC ou no seu navegador. Nenhum
dado sai da máquina, nada é enviado para servidor nenhum.

Teste com a planilha bagunçada de exemplo (ponto e vírgula, cabeçalho em
português, duplicado, data inválida e um crítico escondido):

```bash
python3 access_review.py examples/planilha-baguncada.csv \
  --reference-date 2026-12-22 \
  --output-html meu_relatorio.html
```

Ou abra [`docs/index.html`](docs/index.html) no navegador e clique em
**“Anexar minha planilha”** — arrastar e soltar também funciona.

## Para quem serve

- **Analista de GRC ou auditor júnior** fazendo a revisão trimestral de
  acessos que o SOC 2 CC6 pede: em vez de olhar conta por conta numa
  planilha por horas, roda a ferramenta e recebe o relatório pronto, com
  critério consistente e evidência organizada.
- **Empresa pequena sem time de segurança:** exporta os usuários do
  sistema, roda a ferramenta e descobre ex-funcionário ativo, conta
  genérica e privilégio esquecido antes de virar incidente.

## Perguntas rápidas

### Como funciona?

1. Exporte a lista de usuários do sistema em CSV ou XLSX.
2. Anexe a planilha na demo do navegador (CSV) ou rode a versão Python
   (CSV ou XLSX).
3. Receba os achados por severidade, a ação recomendada para cada conta
   e as melhorias da própria planilha.

### Quantas linhas cabem?

Não há uma trava de linhas; o limite prático é a memória do computador e,
na demo, o desenho de muitos achados na tela. Benchmark em 22/12/2026,
com CSV fictício de 14 colunas, cerca de 4% das contas sinalizadas,
mediana de 3 execuções e geração dos relatórios HTML, Markdown e CSV:

| Linhas | Python (relatórios gerados) | Núcleo JS da demo† |
| ---: | ---: | ---: |
| 1.000 | 0,25s | 0,06s |
| 10.000 | 1,27s | 0,58s |
| 50.000 | 5,62s | 2,69s |

† O núcleo JavaScript foi medido no Node, executando leitura, mapeamento,
regras, qualidade e geração do HTML em memória. Não havia navegador
headless disponível para medir a pintura da página; por isso, a
recomendação conservadora para a demo é **até 10.000 linhas**. Acima
disso — ou se quase todas as contas forem sinalizadas e a lista ficar
pesada — divida por sistema ou departamento, ou use a versão Python,
testada aqui até 50.000 linhas. Os tempos variam conforme o computador.

### Por que não jogar a planilha numa IA?

- **Privacidade:** aqui, nome, login e gestor não saem do PC. Colar a
  lista numa IA pode expor dados de funcionários ao serviço usado.
- **Regra fixa e repetível:** a mesma planilha produz o mesmo resultado,
  conferível depois. Uma IA pode mudar a resposta entre tentativas ou
  inventar um detalhe.
- **Evidência para auditoria:** critério documentado, código aberto e
  testes automatizados sustentam melhor uma revisão SOC 2 CC6 do que uma
  resposta solta de chat.
- **Velocidade e custo em escala:** milhares de linhas são conferidas de
  uma vez, sem copiar e colar pedaços nem depender de limite de contexto.

A IA continua útil depois: interpretar um resumo anonimizado, explicar
uma regra ou ajudar a montar o plano de ação. Ela não substitui o
controle que produz a evidência.

### O que a ferramenta não faz?

Ela não acessa o sistema da empresa, não bloqueia nem altera contas
sozinha e não substitui a revisão humana. Ela mostra onde olhar
primeiro; a decisão e a execução continuam com a pessoa responsável.

## Exemplo guiado: o achado crítico

Rode com os dados de exemplo e abra o relatório visual:

```bash
python3 access_review.py data/sample_users.csv \
  --reference-date 2026-12-22 \
  --output-html examples/sample_report.html
```

Nas 42 contas fictícias, o primeiro cartão do relatório é o achado
**crítico**: `diego.rocha`, desligado em setembro, com login em novembro.
Login após desligamento é possível incidente até provar o contrário — é
esse o tipo de conta que uma revisão manual deixa passar e a ferramenta
coloca no topo, em vermelho. Resumo do exemplo: **1 crítico, 4 altos,
1 médio, 2 para confirmar e 34 limpas**.

## O problema

Numa revisão de acessos, o auditor recebe uma lista de contas e precisa
responder perguntas simples, mas decisivas:

- Esta conta tem dono?
- Quem aprovou este acesso?
- A pessoa ainda trabalha aqui?
- O privilégio tem fundamento e prazo?
- Se a conta está parada, ela deveria existir?

Política escrita não é evidência. A evidência é a lista real de contas
confrontada com regras claras — e é isso que esta ferramenta faz.

## As regras

As regras foram desenhadas a partir de experiência prática em auditoria,
controles internos e liderança de operações.

### 1. Conta dormente

Conta sem login há mais de 90 dias, sozinha, não é achado: depende do
sistema. Ela vira item para **confirmar** com o gestor. Combinada com
privilégio ou ausência de gestor aprovador, vira achado.

> “Se ela está parada, tem alguma coisa: ou a pessoa nem sabe que tem
> acesso ou não faz parte do trabalho dela.”

### 2. Conta genérica

Conta genérica ou compartilhada, sem dono individual, é achado **alto**.

> “Conta genérica nunca é aceita, conta precisa ter dono.”

Sem dono, não há responsabilidade nem trilha de auditoria confiável.

### 3. Desligamento

Login após a data de desligamento é **crítico**: possível incidente até
provar o contrário.

Ex-funcionário com acesso ativo, mesmo sem login após a saída, é achado
**alto**:

> “É a sorte para o lado da empresa, e empresa não deve brincar com a
> sorte; deve ter processos bem desenhados, funcionais e testados.”

### 4. Privilégio

Acesso privilegiado exige fundamento da liberação e aprovador.

- **Temporário** — teste em nova área, projeto ou cobertura de férias —
  exige data de início e data de conclusão. Vencido sem revogar é achado.
- **Rotina** — privilégio permanente do cargo — exige revisão periódica.

> “Precisa ter fundamento o acesso e a liberação também… ainda assim é um
> risco e precisa existir o dia que começou e vai concluir esse acesso.”

### 5. Sem gestor aprovador

É um achado **combinado**. Sozinho, é sinal de alerta para confirmar quem
liberou. Combinado com privilégio, dormência, conta genérica ou
ex-funcionário, vira achado.

> “Achado combinado — imagine quanta coisa sem filtro foi liberada.”

## Ligação com SOC 2 CC6

Este projeto pratica, em escala pequena, o raciocínio do critério
**CC6 — Logical and Physical Access Controls** do SOC 2: restringir
acesso a quem precisa, aprovar concessões, revisar periodicamente e
remover acesso quando ele não é mais necessário.

Não é uma ferramenta de auditoria certificada. É um exercício prático de
como transformar critério de controle em regra verificável e evidência.

## Como rodar

Requer Python 3.10 ou mais novo. CSV sem dependências; `.xlsx` usa a
biblioteca opcional `openpyxl` (`pip install openpyxl`).

```bash
python3 access_review.py data/sample_users.csv \
  --reference-date 2026-12-22 \
  --output-html examples/sample_report.html \
  --output-md examples/sample_report.md \
  --output-csv examples/sample_findings.csv
```

Saída esperada no terminal:

```text
Resumo: 42 contas | Crítico 1 | Alto 4 | Médio 1 | Confirmar 2 | Sem sinalização 34
```

O relatório visual de exemplo está em
[`examples/sample_report.html`](examples/sample_report.html) — baixe e abra
no navegador, sem instalar nada. A versão em texto está em
[`examples/sample_report.md`](examples/sample_report.md), e os achados em
CSV em [`examples/sample_findings.csv`](examples/sample_findings.csv).

## Testes

```bash
python3 -m unittest discover -s tests -v
```

Os testes cobrem cada regra e severidade, incluindo a conferência de que
a base fictícia de 42 contas produz 1 crítico, 4 altos, 1 médio,
2 itens para confirmar e 34 contas sem sinalização.

## Formato da planilha de entrada

Os nomes abaixo são os campos internos; sua planilha pode usar os
apelidos em português ou inglês descritos acima. Tabela de referência:

| Coluna | Significado |
| --- | --- |
| `username` | Login da conta |
| `name` | Nome exibido da pessoa ou conta |
| `account_owner` | Dono individual responsável pela conta |
| `department` | Departamento |
| `employment_status` | `Ativo` ou `Desligado` |
| `approving_manager` | Gestor que aprovou o acesso |
| `access_level` | `Padrao` ou `Privilegiado` |
| `privilege_justification` | Fundamento da liberação do privilégio |
| `privilege_type` | `Rotina` ou `Temporário` |
| `privilege_start` | Início do privilégio (`AAAA-MM-DD`) |
| `privilege_end` | Conclusão do privilégio temporário |
| `privilege_last_review` | Última revisão do privilégio de rotina |
| `last_login` | Último login (`AAAA-MM-DD`) |
| `termination_date` | Data de desligamento, quando houver |

## Estrutura

```text
access-review-tool/
├── access_review.py          # ferramenta principal
├── data/
│   └── sample_users.csv      # 42 contas fictícias
├── examples/
│   ├── sample_report.html    # relatório visual gerado
│   ├── sample_report.md      # relatório em texto gerado
│   ├── sample_findings.csv   # achados gerados
│   └── planilha-baguncada.csv # exemplo genérico para testar o anexo
├── docs/
│   └── index.html            # demo visual com anexo de planilha
├── tests/
│   └── test_access_review.py # testes das regras
├── README.md
└── README.en.md
```

## Sobre o autor

Thiago Samuel Brunetta — trajetória em auditoria, controles internos e
liderança de operações, formado em Análise e Desenvolvimento de Sistemas
e com MBA em Gestão de Serviços de Segurança. Em preparação estruturada
em SOC 2 e ISO 27001 e estudando inglês para auditoria.
