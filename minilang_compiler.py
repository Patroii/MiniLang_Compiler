#!/usr/bin/env python3
"""
Compilador MiniLang -> assembly (CPU de 8 bits, Grupo 8, Von Neumann)

Uso:
    python minilang_compiler.py programa.src            # escreve programa.asm
    python minilang_compiler.py programa.src -o x.asm   # ficheiro de saida a escolha
    python minilang_compiler.py programa.src -o -       # escreve no ecra

Traducao (secao 9.3 do relatorio):
    x = 5      -> ANDI 0 / ADDI 5 / STR x
    x = y      -> LDR y / STR x
    x = y + 3  -> LDR y / ADDI 3 / STR x
    x = y - 3  -> LDR y / SUBI 3 / STR x
    print x    -> LDR x / STR 0xFF
    if/while   -> LDR x / ADDI 0 (atualiza Z) / salto condicional
    halt       -> HALT
Variaveis em memoria a partir de 0x80, pela ordem da primeira atribuicao.
Labels L1, L2, ... numeradas pela ordem em que sao criadas (na abertura do bloco).
"""
import argparse
import re
import sys

# ---------------------------------------------------------------- configuracao
VAR_BASE = 0x80          # endereco da primeira variavel
OUT_PORT = 0xFF          # porto de saida (print)
MAX_VARS = OUT_PORT - VAR_BASE   # 0x80..0xFE
COMMENT = ";"            # caracter de comentario aceite pelo assembler
INDENT = "    "          

KEYWORDS = {"print", "if", "while", "end", "halt"}
RE_VAR = re.compile(r"^[A-Za-z][A-Za-z0-9]*$")
RE_NUM = re.compile(r"^[0-9]+$")


class CompileError(Exception):
    pass


def err(line_no, msg):
    raise CompileError(f"linha {line_no}: {msg}")


class Compiler:
    def __init__(self):
        self.vars = {}        # nome -> endereco
        self.out = []         # linhas de assembly
        self.label_n = 0
        self.blocks = []      # pilha de blocos abertos: (tipo, label_inicio, label_fim, linha)

    # utilitarios
    def new_label(self):
        self.label_n += 1
        return f"L{self.label_n}"

    def ins(self, text):
        self.out.append(INDENT + text)

    def label(self, name):
        self.out.append(f"{name}:")

    def note(self, text):
        self.out.append(f"{COMMENT} {text}")

    def addr(self, name):
        return f"0x{self.vars[name]:02X}"

    def check_name(self, name, n):
        if name in KEYWORDS:
            err(n, f"'{name}' é palavra reservada")
        if not RE_VAR.match(name):
            err(n, f"nome de variável inválido '{name}'")

    def need_defined(self, name, n):
        self.check_name(name, n)
        if name not in self.vars:
            err(n, f"variável '{name}' não definida")

    def number(self, tok, n):
        v = int(tok)
        if v > 255:
            err(n, f"valor {v} fora do intervalo 0..255")
        return v

    def declare(self, name, n):
        if name not in self.vars:
            if len(self.vars) >= MAX_VARS:
                err(n, f"demasiadas variáveis (máximo {MAX_VARS})")
            self.vars[name] = VAR_BASE + len(self.vars)

    # construcoes
    def do_assign(self, name, expr, n, src):
        self.check_name(name, n)
        toks = re.findall(r"[A-Za-z0-9]+|[+\-=]|\S", expr)
        # NUM
        if len(toks) == 1 and RE_NUM.match(toks[0]):
            v = self.number(toks[0], n)
            self.declare(name, n)
            self.note(src)
            self.ins("ANDI 0")
            self.ins(f"ADDI {v}")
            self.ins(f"STR {self.addr(name)}")
            return
        # VAR
        if len(toks) == 1 and RE_VAR.match(toks[0]) and toks[0] not in KEYWORDS:
            self.need_defined(toks[0], n)
            self.declare(name, n)
            self.note(src)
            self.ins(f"LDR {self.addr(toks[0])}")
            self.ins(f"STR {self.addr(name)}")
            return
        # VAR (+|-) operando
        if len(toks) == 3 and toks[1] in "+-" and RE_VAR.match(toks[0]):
            y, op, z = toks
            self.need_defined(y, n)
            if not RE_NUM.match(z):
                if RE_VAR.match(z):
                    err(n, "o segundo operando tem de ser uma constante")
                err(n, "expressão inválida")
            v = self.number(z, n)
            self.declare(name, n)
            self.note(src)
            self.ins(f"LDR {self.addr(y)}")
            self.ins(f"{'ADDI' if op == '+' else 'SUBI'} {v}")
            self.ins(f"STR {self.addr(name)}")
            return
        err(n, "expressão inválida")

    def parse_test(self, rest, n):
        m = re.match(r"^(\S+?)\s*(==|!=)\s*(\S+)$", rest)
        if not m:
            err(n, "teste inválido (esperado: variável == 0 ou variável != 0)")
        var, op, val = m.groups()
        self.need_defined(var, n)
        if not RE_NUM.match(val) or int(val) != 0:
            err(n, "só são permitidas comparações com 0")
        return var, op

    def do_block_open(self, kind, rest, n, src):
        var, op = self.parse_test(rest, n)
        # if x == 0  -> salta por cima se x != 0 (JNZ);  if x != 0 -> JPZ
        # while x != 0 -> sai se Z=1 (JPZ);  while x == 0 -> sai se Z=0 (JNZ)
        if kind == "if":
            jump = "JNZ" if op == "==" else "JPZ"
            end = self.new_label()
            start = None
        else:
            jump = "JPZ" if op == "!=" else "JNZ"
            start = self.new_label()
            end = self.new_label()
            self.label(start)
        self.note(src)
        self.ins(f"LDR {self.addr(var)}")
        self.ins("ADDI 0")
        self.ins(f"{jump} {end}")
        self.blocks.append((kind, start, end, n))

    def do_end(self, n):
        if not self.blocks:
            err(n, "'end' inesperado")
        kind, start, end, _ = self.blocks.pop()
        if kind == "while":
            self.ins(f"JMP {start}")
        self.label(end)

    # linha a linha
    def compile_line(self, raw, n):
        line = raw.split("#", 1)[0].strip()
        if not line:
            return
        src = line
        word = line.split(None, 1)[0]
        rest = line[len(word):].strip()

        if word not in KEYWORDS and re.match(r"^[^\s=!]+\s*=(?!=)", line):
            name, expr = (s.strip() for s in line.split("=", 1))
            self.do_assign(name, expr, n, src)
        elif word == "print":
            if not rest:
                err(n, "'print' precisa de uma variável")
            self.need_defined(rest, n)
            self.note(src)
            self.ins(f"LDR {self.addr(rest)}")
            self.ins(f"STR 0x{OUT_PORT:02X}")
        elif word in ("if", "while"):
            self.do_block_open(word, rest, n, src)
        elif word == "end":
            if rest:
                err(n, "'end' não leva argumentos")
            self.do_end(n)
        elif word == "halt":
            if rest:
                err(n, "'halt' não leva argumentos")
            self.note(src)
            self.ins("HALT")
        else:
            err(n, f"instrução desconhecida '{word}'")

    def compile(self, text):
        for n, raw in enumerate(text.splitlines(), start=1):
            self.compile_line(raw, n)
        if self.blocks:
            raise CompileError(f"fim do ficheiro: faltam {len(self.blocks)} 'end'")
        # garante terminacao: sem HALT final o CPU executaria a memoria de dados
        code = [l for l in self.out if not l.startswith(COMMENT)]
        if not code or code[-1].strip() != "HALT":
            self.note("halt implícito (fim do programa)")
            self.ins("HALT")
        return "\n".join(self.out) + "\n"


def compile_source(text):
    return Compiler().compile(text)


def main():
    ap = argparse.ArgumentParser(description="Compilador MiniLang -> assembly")
    ap.add_argument("fonte", help="ficheiro .src")
    ap.add_argument("-o", "--output", help="ficheiro .asm de saída ('-' = ecrã)")
    args = ap.parse_args()

    try:
        with open(args.fonte, encoding="utf-8") as f:
            asm = compile_source(f.read())
    except FileNotFoundError:
        print(f"erro: ficheiro '{args.fonte}' não encontrado", file=sys.stderr)
        sys.exit(1)
    except CompileError as e:
        print(f"erro: {e}", file=sys.stderr)
        sys.exit(1)

    out = args.output or re.sub(r"\.[^.]*$", "", args.fonte) + ".asm"
    if out == "-":
        sys.stdout.write(asm)
    else:
        with open(out, "w", encoding="utf-8") as f:
            f.write(asm)
        print(f"ok: {args.fonte} -> {out}")


if __name__ == "__main__":
    main()
