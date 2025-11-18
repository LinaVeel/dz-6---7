from enum import Enum
from typing import List, Union
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

app = FastAPI(title="Calculator API", version="1.0.0")


class CalcRequest(BaseModel):
    num1: float = Field(..., description="Первый операнд")
    num2: float = Field(..., description="Второй операнд")


class CalcResponse(BaseModel):
    result: float = Field(..., description="Результат операции")


@app.get("/")
def root():
    return {"message": "Calculator API. Use /docs"}


@app.post("/add", response_model=CalcResponse, summary="Сложение")
def add(req: CalcRequest) -> CalcResponse:
    return CalcResponse(result=req.num1 + req.num2)


@app.post("/subtract", response_model=CalcResponse, summary="Вычитание")
def subtract(req: CalcRequest) -> CalcResponse:
    return CalcResponse(result=req.num1 - req.num2)


@app.post("/multiply", response_model=CalcResponse, summary="Умножение")
def multiply(req: CalcRequest) -> CalcResponse:
    return CalcResponse(result=req.num1 * req.num2)


@app.post("/divide", response_model=CalcResponse, summary="Деление")
def divide(req: CalcRequest) -> CalcResponse:
    if req.num2 == 0:
        raise HTTPException(status_code=400, detail="Деление на ноль запрещено")
    return CalcResponse(result=req.num1 / req.num2)


class Op(str, Enum):
    add = "+"
    sub = "-"
    mul = "*"
    div = "/"


class StepIn(BaseModel):
    a: float
    op: Op
    b: float


class ExprOut(BaseModel):
    expression: str


CURRENT_EXPR: List[str] = []


@app.post("/expr/reset", response_model=ExprOut, summary="Сброс выражения")
def expr_reset() -> ExprOut:
    CURRENT_EXPR.clear()
    return ExprOut(expression="")


@app.post(
    "/expr/add-step", response_model=ExprOut, summary="Добавить простой шаг a op b"
)
def expr_add_step(step: StepIn) -> ExprOut:
    CURRENT_EXPR.append(f"({step.a} {step.op.value} {step.b})")
    return ExprOut(expression=" ".join(CURRENT_EXPR))


@app.get("/expr/show", response_model=ExprOut, summary="Текущее выражение")
def expr_show() -> ExprOut:
    return ExprOut(expression=" ".join(CURRENT_EXPR))


@app.post(
    "/expr/compute",
    response_model=CalcResponse,
    summary="Выполнить собранное выражение",
)
def expr_compute() -> CalcResponse:
    if not CURRENT_EXPR:
        raise HTTPException(status_code=400, detail="Выражение пустое")
    expr = " ".join(CURRENT_EXPR)
    result = evaluate_expression(expr)
    return CalcResponse(result=result)


class ExprIn(BaseModel):
    expression: str = Field(
        ..., examples=["(a+b)*c + (d - e)/(f - g)", "3 + 4 * 2 / (1 - 5)"]
    )


@app.post(
    "/calculate", response_model=CalcResponse, summary="Вычислить строковое выражение"
)
def calculate(inp: ExprIn) -> CalcResponse:
    try:
        value = evaluate_expression(inp.expression)
    except ZeroDivisionError:
        raise HTTPException(status_code=400, detail="Деление на ноль")
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    return CalcResponse(result=value)


def tokenize(expr: str) -> List[str]:
    tokens: List[str] = []
    i = 0
    while i < len(expr):
        ch = expr[i]
        if ch.isspace():
            i += 1
            continue
        if ch in "+-*/()":
            if ch == "-":
                prev = tokens[-1] if tokens else None
                if prev in (None, "(", "+", "-", "*", "/"):
                    j = i + 1
                    num = "-"
                    dot = False
                    while j < len(expr) and (
                        expr[j].isdigit() or (expr[j] == "." and not dot)
                    ):
                        dot = dot or (expr[j] == ".")
                        num += expr[j]
                        j += 1
                    if num != "-" and (len(num) > 1):
                        tokens.append(num)
                        i = j
                        continue
            tokens.append(ch)
            i += 1
        elif ch.isdigit() or ch == ".":
            j = i
            dot = False
            while j < len(expr) and (expr[j].isdigit() or (expr[j] == "." and not dot)):
                dot = dot or (expr[j] == ".")
                j += 1
            tokens.append(expr[i:j])
            i = j
        else:
            raise ValueError(f"Недопустимый символ: {ch}")
    return tokens


PRECEDENCE = {"+": 1, "-": 1, "*": 2, "/": 2}


def to_rpn(tokens: List[str]) -> List[str]:
    output: List[str] = []
    ops: List[str] = []
    for t in tokens:
        if t.replace(".", "", 1).lstrip("-").isdigit():
            output.append(t)
        elif t in PRECEDENCE:
            while (
                ops and ops[-1] in PRECEDENCE and PRECEDENCE[ops[-1]] >= PRECEDENCE[t]
            ):
                output.append(ops.pop())
            ops.append(t)
        elif t == "(":
            ops.append(t)
        elif t == ")":
            while ops and ops[-1] != "(":
                output.append(ops.pop())
            if not ops:
                raise ValueError("Несоответствие скобок")
            ops.pop()
        else:
            raise ValueError(f"Неожиданный токен: {t}")
    while ops:
        op = ops.pop()
        if op in ("(", ")"):
            raise ValueError("Несоответствие скобок")
        output.append(op)
    return output


def eval_rpn(rpn: List[str]) -> float:
    stack: List[float] = []
    for t in rpn:
        if t in PRECEDENCE:
            if len(stack) < 2:
                raise ValueError("Ошибочное выражение")
            b = stack.pop()
            a = stack.pop()
            if t == "+":
                stack.append(a + b)
            elif t == "-":
                stack.append(a - b)
            elif t == "*":
                stack.append(a * b)
            else:
                if b == 0:
                    raise ZeroDivisionError("Деление на ноль")
                stack.append(a / b)
        else:
            stack.append(float(t))
    if len(stack) != 1:
        raise ValueError("Ошибочное выражение")
    return stack[0]


def evaluate_expression(expr: str) -> float:
    tokens = tokenize(expr)
    rpn = to_rpn(tokens)
    return eval_rpn(rpn)

#/