# Compilador MiniLang

Traduz programas escritos em **MiniLang** (ficheiros `.src`) para **assembly** do CPU de 8 bits do Grupo 8 (ficheiros `.asm`). O assembler converte depois o `.asm` em `.hex`, que se carrega na memória do Logisim.

```
programa.src  --(minilang_compiler.py)-->  programa.asm  --(assembler)-->  programa.hex  --> CPU no Logisim
```

## Ficheiros

| Ficheiro | Para que serve |
|---|---|
| `minilang_compiler.py` | O compilador. |
| `test_compiler.py` | Testes automáticos do compilador. |

Só é preciso Python 3, sem bibliotecas externas.

## Como usar

```
python minilang_compiler.py programa.src               # gera programa.asm
python minilang_compiler.py programa.src -o saida.asm  # escolhe o nome da saída
python minilang_compiler.py programa.src -o -          # mostra o resultado no ecrã
```

Se houver um erro, o compilador escreve `erro: linha N: ...` e para no primeiro erro.

## A linguagem em resumo

```
# comentário
n = 3            # atribuir constante
m = n            # copiar variável
m = n + 2        # somar / subtrair uma constante (n - 2)
print m          # escrever o valor no porto de saída
while n != 0     # ciclo (também aceita == 0)
  n = n - 1
end
if n == 0        # condição (também aceita != 0)
  print n
end
halt             # terminar o programa
```

Regras:
- As variáveis são inteiros de 8 bits (0 a 255), com aritmética módulo 256.
- Os testes só comparam com 0, porque os saltos do CPU só consultam a flag Z.
- O segundo operando de `+` e `-` tem de ser uma constante, porque ADDI e SUBI trabalham com imediatos.

## Como o código funciona

### Configuração (topo do ficheiro)
Valores que se podem alterar sem mexer no resto:
- `VAR_BASE = 0x80`: endereço da primeira variável.
- `OUT_PORT = 0xFF`: endereço do porto de saída usado pelo `print`.
- `COMMENT = ";"` e `INDENT`: como os comentários e a indentação aparecem no `.asm`. Devem ser aceites pelo assembler.

### Classe `Compiler`
Guarda o estado da compilação:
- `vars`: tabela de variáveis (nome → endereço).
- `out`: as linhas de assembly geradas.
- `label_n`: contador para criar labels `L1`, `L2`, ...
- `blocks`: pilha dos `if` e `while` ainda abertos.

Funções auxiliares:
- `new_label()`, `ins()`, `label()`, `note()`: criam uma label nova e escrevem instruções, labels e comentários no resultado.
- `declare()`: dá um endereço a uma variável nova (0x80, 0x81, ...).
- `check_name()`, `need_defined()`, `number()`: validam nomes, variáveis já definidas e valores entre 0 e 255.

### Tradução de cada construção
| Função | O que faz |
|---|---|
| `do_assign` | Trata `x = 5`, `x = y`, `x = y + 3` e `x = y - 3`. |
| `do_block_open` | Abre um `if` ou `while` e escolhe o salto condicional (JPZ ou JNZ). |
| `do_end` | Fecha o bloco: num `while` acrescenta `JMP` para o início e coloca a label de fim. |
| `compile_line` | Lê uma linha, ignora comentários e linhas vazias, e decide que construção é. |
| `compile` | Percorre o ficheiro todo e no fim verifica se ficou algum `end` por fechar. |

Padrões gerados (o `ADDI 0` serve para atualizar a flag Z, porque o `LDR` não a atualiza):

| MiniLang | Assembly |
|---|---|
| `x = 5` | `ANDI 0` / `ADDI 5` / `STR x` |
| `x = y + 3` | `LDR y` / `ADDI 3` / `STR x` |
| `print x` | `LDR x` / `STR 0xFF` |
| `while x != 0` | `L1:` / `LDR x` / `ADDI 0` / `JPZ L2` ... `JMP L1` / `L2:` |
| `if x == 0` | `LDR x` / `ADDI 0` / `JNZ L1` ... `L1:` |

### Halt implícito
Se o programa não acabar em `halt`, o compilador acrescenta um `HALT` no fim. Sem isso o CPU continuava a executar a zona de dados da memória.

### `main`
Lê o ficheiro, chama o compilador, grava o `.asm` e mostra os erros.

## Erros detetados

| Erro | Mensagem |
|---|---|
| Variável não definida | `linha N: variável 'z' não definida` |
| Instrução desconhecida | `linha N: instrução desconhecida 'loop'` |
| `end` a mais | `linha N: 'end' inesperado` |
| `end` em falta | `fim do ficheiro: faltam K 'end'` |
| Constante fora de 0 a 255 | `linha N: valor 300 fora do intervalo 0..255` |
| Comparação com outro valor que não 0 | `linha N: só são permitidas comparações com 0` |
| Soma de duas variáveis | `linha N: o segundo operando tem de ser uma constante` |
| Nome de variável inválido | `linha N: nome de variável inválido '1x'` |

## Testes

```
python test_compiler.py
```

O teste faz duas coisas:
1. Compila os programas P1, P2 e P3 e compara o resultado (já montado em palavras de 16 bits) com os códigos esperados.
2. Verifica que cada erro da tabela acima dá a mensagem certa.

No fim aparece `TODOS OS TESTES PASSARAM`. O teste usa um mini-assembler de referência, que serve só para comparar. Não substitui o assembler do grupo.

## Limitações
- Não há funções, arrays, strings nem operações entre duas variáveis.
- Uma variável só ganha endereço quando é atribuída pela primeira vez, mesmo dentro de um `if`. Se o `if` não executar, a variável fica com lixo.
- Os nomes das variáveis só têm letras e dígitos.
