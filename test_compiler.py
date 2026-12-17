#!/usr/bin/env python3
"""Testes do compilador MiniLang.
Compila os programas P1-P3 do relatorio (9.4), monta o assembly com um
mini-assembler de referencia (opcodes da tabela ISA) e compara com os
codigos de 16 bits esperados. Testa tambem os erros da tabela 9.5."""
from minilang_compiler import compile_source, CompileError

OPC = {"NOP":0,"ADDI":1,"SUBI":2,"ORI":3,"ANDI":4,"LDR":5,"STR":6,
       "JMP":7,"JPZ":8,"JNZ":9,"HALT":15}

def assemble(asm):
    lines = [l.split(";")[0].strip() for l in asm.splitlines()]
    lines = [l for l in lines if l]
    labels, pc, prog = {}, 0, []
    for l in lines:
        if l.endswith(":"):
            labels[l[:-1]] = pc
        else:
            prog.append(l); pc += 1
    words = []
    for l in prog:
        p = l.split()
        op = OPC[p[0]]
        arg = 0
        if len(p) > 1:
            arg = labels[p[1]] if p[1] in labels else int(p[1], 0)
        words.append(f"{(op << 12) | arg:04X}")
    return words

P1 = "# conta de 3 ate 1\nn = 3\nwhile n != 0\n  print n\n  n = n - 1\nend\nhalt\n"
P2 = "a = 5\nb = a + 3\nprint b\nhalt\n"
P3 = ("i = 4\npar = 0\nwhile i != 0\n  i = i - 1\n  x = i - 2\n  if x == 0\n"
      "    par = 1\n  end\nend\nprint par\nhalt\n")
EXP = {
 "P1": ("4000 1003 6080 5080 1000 800C 5080 60FF 5080 2001 6080 7003 F000", P1),
 "P2": ("4000 1005 6080 5080 1003 6081 5081 60FF F000", P2),
 "P3": ("4000 1004 6080 4000 1000 6081 5080 1000 8016 5080 2001 6080 "
        "5080 2002 6082 5082 1000 9015 4000 1001 6081 7006 5081 60FF F000", P3),
}
ERR = [
 ("print z\n", "linha 1: variável 'z' não definida"),
 ("loop x\n", "linha 1: instrução desconhecida 'loop'"),
 ("end\n", "linha 1: 'end' inesperado"),
 ("x = 1\nwhile x != 0\n", "fim do ficheiro: faltam 1 'end'"),
 ("x = 300\n", "linha 1: valor 300 fora do intervalo 0..255"),
 ("x = 1\nif x == 5\nend\n", "linha 2: só são permitidas comparações com 0"),
 ("y = 1\nx = y + y\n", "linha 2: o segundo operando tem de ser uma constante"),
 ("1x = 3\n", "linha 1: nome de variável inválido '1x'"),
]

ok = True
for nome, (exp, src) in EXP.items():
    got = " ".join(assemble(compile_source(src)))
    r = got == exp
    ok &= r
    print(f"{nome}: {'OK' if r else 'FALHOU'}")
    if not r:
        print("  esperado:", exp); print("  obtido:  ", got)
for src, msg in ERR:
    try:
        compile_source(src); got = "(sem erro)"
    except CompileError as e:
        got = str(e)
    r = got == msg
    ok &= r
    print(f"erro '{msg[:40]}': {'OK' if r else 'FALHOU -> ' + got}")
print("\nTODOS OS TESTES PASSARAM" if ok else "\nHA FALHAS")
