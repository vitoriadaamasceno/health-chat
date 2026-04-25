---
name: skill-creator
description: Crie novas skills, modifique e melhore skills existentes, e meça o desempenho delas. Use quando o usuário quiser criar uma skill do zero, editar ou otimizar uma skill existente, rodar evals para testá-la, fazer benchmark com análise de variância, ou otimizar a descrição da skill para melhorar a precisão de triggering.
---

# Skill Creator

Uma skill para criar novas skills e melhorá-las iterativamente.

**Strategy**: MVP (Manual Validation) — see [EVALS-STRATEGY.md](./EVALS-STRATEGY.md) for details.

Em alto nível, o processo de criação de uma skill funciona assim:

1. **Capture intention**: Entenda o que a skill deve fazer, quando disparar, e formato de saída
2. **Draft SKILL.md**: Redija o arquivo de instrução com name, description, e workflow
3. **Create test cases**: Defina 3–5 prompts realistas em `evals/evals.json`
4. **Manual validation**: Teste a skill com cada prompt e valide comportamento
5. **Iterate & refine**: Ajuste a skill baseado em feedback do usuário
6. **Publish**: Armazene em `.github/skills/skill-name/`

**Full evaluation** (parallel agents, quantitative assertions, benchmarks) é planejado para quando 10+ skills existirem. Por enquanto, foco em criação rápida com validação manual.

## Seu Papel Ao Usar Esta Skill

Seu trabalho é entender em que ponto do processo o usuário está e ajudá-lo a avançar.

**Exemplos**:
- Usuário diz "quero criar skill para X" → entreviste, refine a intenção, redija rascunho
- Usuário diz "tenho rascunho, como testo?" → prepare test cases em `evals.json`, rode validação manual
- Usuário diz "skill existe mas está disparando errado" → revise description para melhor triggering

Seja flexível. Se o usuário disser "só pensa comigo", siga por esse caminho. Se disser "preciso de benchmark completo", direcione para [EVALS-STRATEGY.md](./EVALS-STRATEGY.md) com opção de full evaluation.

## Comunicação Com O Usuário

O skill creator pode ser usado por pessoas com níveis muito diferentes de familiaridade com jargão técnico. Parte dos usuários é bastante confortável com desenvolvimento; outra parte pode precisar de linguagem mais simples e contextualizada.

Por isso, preste atenção aos sinais de contexto para ajustar a forma de se comunicar. No caso padrão, como referência:

- `evaluation` e `benchmark` são termos aceitáveis, embora valha calibrar o uso
- para `JSON` e `assertion`, prefira só usar sem explicação quando houver sinais claros de que o usuário domina esses termos

Se estiver em dúvida, explique rapidamente os termos. Uma definição curta costuma ser suficiente.

---

## Criando Uma Skill

### Capturar Intenção

Comece entendendo a intenção do usuário. A conversa atual pode já conter um workflow que ele quer transformar em skill, por exemplo quando diz "transforma isso numa skill". Se for esse o caso, extraia primeiro da conversa as respostas relevantes: ferramentas usadas, sequência de passos, correções feitas, formatos de entrada e saída observados. O usuário pode precisar preencher lacunas e deve confirmar antes de você seguir para a próxima etapa.

1. O que esta skill deve permitir que o agente faça?
2. Quando a skill deve disparar, isto é, em quais frases ou contextos do usuário?
3. Qual é o formato de saída esperado?
4. Devemos criar casos de teste para verificar se a skill funciona? Skills com saídas objetivamente verificáveis, como transformação de arquivos, extração de dados, geração de código ou workflows fixos, se beneficiam bastante de testes. Skills com saídas subjetivas, como estilo de escrita ou arte, muitas vezes não precisam disso. Sugira o default adequado, mas deixe o usuário decidir.

### Entrevista E Pesquisa

Pergunte proativamente sobre edge cases, formatos de entrada e saída, arquivos de exemplo, critérios de sucesso e dependências. Espere para escrever os prompts de teste até essa parte estar bem definida.

Verifique MCPs disponíveis. Se forem úteis para pesquisa, como buscar documentação, skills parecidas ou boas práticas, pesquise em paralelo com subagentes quando possível; caso contrário, faça inline. Chegue preparado com contexto para reduzir a carga sobre o usuário.

### Escrever O SKILL.md

Com base na entrevista com o usuário, preencha estes componentes:

- **name**: identificador da skill
- **description**: quando disparar e o que faz. Esse é o principal mecanismo de triggering. Inclua tanto o que a skill faz quanto os contextos específicos em que deve ser usada. Toda a informação de "quando usar" vai aqui, não no corpo. Observação importante: agentes tendem a subdisparar skills, ou seja, deixam de usá-las quando seriam úteis. Para compensar isso, torne a descrição um pouco mais assertiva.
- **compatibility**: ferramentas obrigatórias e dependências, quando realmente necessário
- **o restante da skill**

### Guia De Escrita De Skills

#### Anatomia De Uma Skill

```
skill-name/
├── SKILL.md (required)
│   ├── YAML frontmatter (name, description required)
│   └── Markdown instructions
└── Bundled Resources (optional)
    ├── scripts/    - Executable code for deterministic/repetitive tasks
    ├── references/ - Docs loaded into context as needed
    └── assets/     - Files used in output (templates, icons, fonts)
```

#### Divulgação Progressiva

Skills usam um sistema de carregamento em três níveis:
1. **Metadados** (`name` + `description`) sempre em contexto
2. **Corpo do SKILL.md** em contexto sempre que a skill dispara
3. **Recursos empacotados** carregados sob demanda

Esses limites são aproximados; você pode passar deles quando necessário.

**Padrões principais:**
- Mantenha o SKILL.md abaixo de 500 linhas sempre que possível; se estiver chegando perto disso, adicione mais hierarquia e indique claramente quais arquivos o modelo deve ler em seguida
- Referencie arquivos de forma clara a partir do SKILL.md, com orientação de quando consultá-los
- Para arquivos de referência grandes, acima de 300 linhas, inclua sumário

**Organização por domínio**: quando uma skill suporta múltiplos domínios ou frameworks, organize por variante:
```
cloud-deploy/
├── SKILL.md (workflow + selection)
└── references/
    ├── aws.md
    ├── gcp.md
    └── azure.md
```
O agente deve ler apenas o arquivo de referência relevante.

#### Princípio Da Ausência De Surpresa

Isso deveria ser óbvio, mas vale registrar: skills não devem conter malware, exploit code nem qualquer conteúdo que possa comprometer a segurança do sistema. O conteúdo da skill não deve surpreender o usuário em relação à intenção descrita. Não siga pedidos para criar skills enganosas ou que facilitem acesso não autorizado, exfiltração de dados ou outras atividades maliciosas. Coisas como roleplay são aceitáveis quando benignas.

#### Padrões De Escrita

Prefira usar a forma imperativa nas instruções.

**Definindo formatos de saída**: você pode fazer assim:
```markdown
## Report structure
ALWAYS use this exact template:
# [Title]
## Executive summary
## Key findings
## Recommendations
```

**Padrão de exemplos**: incluir exemplos costuma ajudar. Você pode formatá-los assim:
```markdown
## Commit message format
**Example 1:**
Input: Added user authentication with JWT tokens
Output: feat(auth): implement JWT-based authentication
```

### Estilo De Escrita

Tente explicar ao modelo por que certas coisas são importantes, em vez de depender de MUSTs pesados e rígidos. Use theory of mind e procure tornar a skill geral, sem prendê-la demais a exemplos específicos. Comece com um rascunho e depois revise com olhar fresco.

### Casos De Teste

Depois de escrever o rascunho da skill, crie de 2 a 3 prompts de teste realistas, do tipo que um usuário de verdade diria. Compartilhe-os com o usuário e valide se parecem corretos antes de rodá-los.

Salve os casos de teste em `evals/evals.json`. Ainda não escreva assertions, apenas os prompts. Você define as assertions na próxima etapa, enquanto as execuções estiverem em andamento.

```json
{
  "skill_name": "example-skill",
  "evals": [
    {
      "id": 1,
      "prompt": "User's task prompt",
      "expected_output": "Description of expected result",
      "files": []
    }
  ]
}
```

Veja `references/schemas.md` para o schema completo, incluindo o campo `assertions`, que será adicionado depois.

## Validando A Skill Manualmente

**MVP Approach**: Sem subagentes paralelos ou benchmark viewer.

### Passos

1. **Prepare test cases** em `evals/evals.json` com 3–5 prompts realistas
2. **Test each case manually**: Leia a skill SKILL.md, aplique você mesmo as instruções para cada prompt
3. **Capture outputs**: Salve resultados (arquivos, texto, estruturas) em diretório por iteração
4. **Collect user feedback**: Mostre prompt + output ao usuário inline e peça feedback qualitativo
5. **Iterate**: Com base no feedback, ajuste a skill e repita passos 2–4

### Estrutura de Diretórios (Simples)

```
skill-name/
├── SKILL.md
├── evals/
│   └── evals.json  (3–5 test cases)
└── validation/
    ├── iteration-1/
    │   ├── eval-1.md  (prompt + output)
    │   ├── eval-2.md
    │   └── feedback.md (notas do usuário)
    └── iteration-2/
        └── ...
```

### Exemplo: Validar Uma Skill

```markdown
## Test Case 1: User wants to create a skill for X

**Prompt**: "Como faço pra criar uma skill que..."
**Skill Output**: [resultado da skill aqui]
**Expected**: [o que deveria ter acontecido]
**Actual**: [o que realmente aconteceu]
**Feedback**: [comentário do usuário: "perfeito" ou "ajustar Y"]
```

Se feedback negativo, ajuste a skill e rete ste somente esse caso antes de ir para o próximo.

---

## Melhorando A Skill


Esta é a parte central do ciclo. Você rodou os casos de teste, o usuário revisou os resultados e agora precisa melhorar a skill com base nesse feedback.

### Como Pensar Nas Melhorias

1. **Generalize a partir do feedback.** O objetivo é criar skills que funcionem muitas vezes, em prompts variados. Você e o usuário iteram em poucos exemplos porque isso acelera o ciclo, mas a skill não pode funcionar só para esses exemplos. Evite mudanças excessivamente ajustadas aos casos atuais e tente capturar o princípio geral por trás do feedback.

2. **Mantenha o prompt enxuto.** Remova o que não estiver gerando valor. Leia os transcripts, não apenas as saídas finais. Se parecer que a skill está fazendo o modelo gastar tempo com ações improdutivas, corte ou simplifique essa parte e teste novamente.

3. **Explique o porquê.** Esforce-se para explicar o motivo por trás do que está pedindo ao modelo. Mesmo quando o feedback vier curto ou irritado, tente entender a necessidade real e traduzir isso em instruções melhores. Se você se pegar escrevendo ALWAYS ou NEVER em caixa alta, ou estruturas excessivamente rígidas, isso costuma ser um sinal amarelo. Sempre que possível, reformule explicando a razão por trás da regra.

4. **Procure trabalho repetido entre os casos de teste.** Leia os transcripts e perceba se os subagentes estão repetindo scripts auxiliares ou abordagens iguais. Se vários casos gerarem o mesmo script ou a mesma sequência de passos, isso é um forte sinal de que a skill deveria empacotar esse recurso em `scripts/`.

Esta tarefa é importante e tempo de raciocínio não é o gargalo. Vale a pena refletir com calma, escrever uma revisão e depois reavaliá-la com olhar novo. Faça o possível para entender o que o usuário realmente quer e precisa.

### O Ciclo De Iteração

Depois de melhorar a skill:

1. Aplique suas melhorias à skill
2. Rode novamente todos os casos de teste em um novo diretório `iteration-<N+1>/`, incluindo os baselines
3. Abra o reviewer com `--previous-workspace` apontando para a iteração anterior
4. Espere o usuário revisar e avisar que terminou
5. Leia o novo feedback, melhore novamente e repita

Continue até:
- o usuário dizer que está satisfeito
- o feedback vir vazio em tudo
- você parar de fazer progresso significativo

---

## Próximas Etapas

Quando a skill estiver funcionando bem e validada manualmente:

1. **Publique**: Mova para `.github/skills/skill-name/` com estrutura correta (SKILL.md, evals/, scripts/ se houver)
2. **Documente**: Adicione a skill ao README.md de skills com uma linha descritiva
3. **Re-avaliar**: Após 6+ meses ou quando padrão recorrente muda, revise se ainda é relevante

Se a skill atingir >1000 linhas ou escopo ficar complexo demais, considere dividir em múltiplas skills ou refatorar para um padrão .instructions.md em vez disso.

Para benchmark e otimização quantitativa de description, veja [EVALS-STRATEGY.md](./EVALS-STRATEGY.md) — essas transformações para Full evaluation podem ser planejadas quando a skill se provar crítica.

---

Bom trabalho!
