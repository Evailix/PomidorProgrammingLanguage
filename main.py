from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
import ast
import math
import operator
import random
import re
import sys

IDENT_RE = re.compile(r"^[a-zA-Z_][a-zA-Z0-9_]*$")
PATH_SEP = "∩"  # field∩object: "damage∩weapon∩hero" is hero.weapon.damage
NAME = r"[a-zA-Z_][a-zA-Z0-9_]*"
PATH_RE = re.compile(rf"{NAME}(?:{PATH_SEP}{NAME})+")
NEW_ARG_RE = re.compile(rf'\s*({NAME})=("[^"]*"|[^\s"]+)(?=\s|$)')
# If a ("set") value contains one of these, it is an expression, not plain text
EXPR_HINT_RE = re.compile(r"[∩+*/%()<>]|==|!=|\s-\s")
TABLE_START = "}--------{"
TABLE_END = "}======={"
YES_ANSWERS = {"yes", "y", "+", "так", "т", "да"}
NO_ANSWERS = {"no", "n", "-", "ні", "н"}
STOP_ANSWERS = {"stop", "exit", "quit", "стоп"}


# Numeric operations
def _to_int(x: float) -> int:
    if not x.is_integer():
        raise ValueError(f"An integer is required, got {x}")
    return int(x)


def _factorial(x: float) -> int:
    n = _to_int(x)
    if n > 170:
        raise OverflowError("factorial supports numbers up to 170")
    return math.factorial(n)


def _round(x: float, digits: float = 0.0) -> float:
    return round(x, _to_int(digits))


BINARY_OPS = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.FloorDiv: operator.floordiv,
    ast.Mod: operator.mod,
    ast.Pow: operator.pow,
}
UNARY_OPS = {ast.UAdd: operator.pos, ast.USub: operator.neg}
COMPARE_OPS = {
    ast.Eq: operator.eq,
    ast.NotEq: operator.ne,
    ast.Lt: operator.lt,
    ast.LtE: operator.le,
    ast.Gt: operator.gt,
    ast.GtE: operator.ge,
}
MATH_FUNCS = {
    "abs": abs,
    "neg": operator.neg,
    "sqrt": math.sqrt,
    "exp": math.exp,
    "log": math.log,  # log(x) or log(x, base)
    "log10": math.log10,
    "log2": math.log2,
    "sin": math.sin,  # angles are in radians
    "cos": math.cos,
    "tan": math.tan,
    "asin": math.asin,
    "acos": math.acos,
    "atan": math.atan,
    "floor": math.floor,
    "ceil": math.ceil,
    "trunc": math.trunc,
    "round": _round,  # round(x) or round(x, digits)
    "min": lambda *xs: min(xs),
    "max": lambda *xs: max(xs),
    "factorial": _factorial,
    "gcd": lambda a, b: math.gcd(_to_int(a), _to_int(b)),
    "lcm": lambda a, b: math.lcm(_to_int(a), _to_int(b)),
}
CONSTANTS = {"pi": math.pi, "e": math.e}
EXPR_ACTIONS = ("add", "sub", "mul", "div", "floordiv", "mod", "pow", "calc")
BUILTIN_ACTIONS = {"def", "class", "new", "set", "get", "input", "print", *EXPR_ACTIONS, *MATH_FUNCS}


# 1. AST nodes
@dataclass
class PrintStmt:
    expr: str

@dataclass
class InputAssignStmt:
    prompt: str
    var_name: str

@dataclass
class MathActionStmt:
    expr: str
    action: str
    target_var: str | None = None

@dataclass
class FuncDefStmt:
    name: str
    params: list[str]
    body_lines: list[str]

@dataclass
class FuncCallStmt:
    args: list[str]
    func_name: str
    target_var: str | None = None

@dataclass
class FunctionDef:
    params: list[str]
    body_lines: list[str]


@dataclass
class ClassDefStmt:
    name: str
    parent: str | None = None
    body_lines: list[str] = field(default_factory=list)

@dataclass
class NewStmt:
    class_name: str
    args: list[tuple[str, str]]
    target_var: str

@dataclass
class SetStmt:
    value: str
    target_var: str

@dataclass
class GetStmt:
    path: str
    target_var: str

@dataclass
class MethodCallStmt:
    args: list[str]
    method_name: str
    object_path: str
    target_var: str | None = None

@dataclass
class ClassDef:
    name: str
    parent: "ClassDef | None" = None
    field_inits: list[SetStmt | NewStmt] = field(default_factory=list)
    methods: dict[str, FunctionDef] = field(default_factory=dict)

    def lineage(self) -> list["ClassDef"]:
        """Classes from the root parent down to this one."""
        return (self.parent.lineage() if self.parent else []) + [self]

    def find_method(self, name: str) -> FunctionDef | None:
        for cls in reversed(self.lineage()):
            if name in cls.methods:
                return cls.methods[name]
        return None

@dataclass(eq=False)
class Instance:
    cls: ClassDef
    fields: dict = field(default_factory=dict)


# 2. Parsing the sum table at the top of the file
def parse_sum_table_lines(table_lines: list[str]) -> dict[tuple[float, float], float]:
    table: dict[tuple[float, float], float] = {}
    for raw in table_lines:
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        if "=" not in line or "+" not in line:
            raise SyntaxError(f"Invalid line in the sum table: {line!r} (expected format: 2 + 2 = 4)")
        left, right = line.split("=", 1)
        parts = left.split("+")
        if len(parts) != 2:
            raise SyntaxError(f"The sum table only supports adding two numbers: {line!r}")
        a = float(parts[0].strip())
        b = float(parts[1].strip())
        table[(a, b)] = float(right.strip())
    return table

def extract_header_table(code: str) -> tuple[dict[tuple[float, float], float], str]:
    lines = code.splitlines()
    start_idx: int | None = None
    end_idx: int | None = None

    for idx, raw in enumerate(lines):
        stripped = raw.strip()
        if stripped == TABLE_START and start_idx is None:
            start_idx = idx
        elif stripped == TABLE_END and start_idx is not None:
            end_idx = idx
            break

    if start_idx is None:
        return {}, code

    if end_idx is None:
        raise SyntaxError(f"Found {TABLE_START}, but the closing {TABLE_END} is missing")

    table = parse_sum_table_lines(lines[start_idx + 1:end_idx])
    return table, "\n".join(lines[end_idx + 1:])

def format_number(num: float) -> str:
    return str(int(num)) if num.is_integer() else str(num)

def append_sum_to_file(file_path: Path | None, a: float, b: float, value: float) -> None:
    if not file_path or not file_path.exists():
        return
    lines = file_path.read_text(encoding="utf-8").splitlines()
    entry = f"{format_number(a)} + {format_number(b)} = {format_number(value)}"

    for idx, raw in enumerate(lines):
        if raw.strip() == TABLE_END:
            lines.insert(idx, entry)
            file_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
            return

    header_block = [TABLE_START, entry, TABLE_END, ""]
    file_path.write_text("\n".join(header_block + lines) + "\n", encoding="utf-8")


# 3. Parsing the language and expressions
def is_name_or_path(text: str) -> bool:
    return bool(IDENT_RE.match(text) or PATH_RE.fullmatch(text))

def lookup_path(path: str, env: dict):
    """Read 'name' or 'field∩...∩object'. The rightmost part is the variable."""
    *fields, root = path.split(PATH_SEP)
    if root not in env:
        raise NameError(f"Unknown variable: {root}")
    value, seen = env[root], root
    for name in reversed(fields):
        if not isinstance(value, Instance):
            raise TypeError(f"{seen!r} is not an object, cannot access {name!r}")
        if name not in value.fields:
            raise NameError(f"{value.cls.name} object {seen!r} has no field {name!r}")
        value, seen = value.fields[name], f"{name}{PATH_SEP}{seen}"
    return value

def assign_path(path: str, value, env: dict) -> None:
    """Write to a variable or to a field; a missing last field is created."""
    if PATH_SEP not in path:
        env[path] = value
        return
    name, owner_path = path.split(PATH_SEP, 1)
    owner = lookup_path(owner_path, env)
    if not isinstance(owner, Instance):
        raise TypeError(f"{owner_path!r} is not an object, cannot set {name!r}")
    owner.fields[name] = value

def parse_class_header(left: str) -> tuple[str, str | None]:
    """'Name' or ':Parent Name' (the new name comes last, as in "def")."""
    parts = left.lstrip(":").split()
    expected = 2 if left.startswith(":") else 1
    if len(parts) != expected or not all(IDENT_RE.match(p) for p in parts):
        raise SyntaxError('Expected: Name ("class") or :Parent Name ("class")')
    return parts[-1], parts[0] if expected == 2 else None

def parse_new_args(left: str) -> tuple[str, list[tuple[str, str]]]:
    """'ClassName field=value field2="some text"'."""
    class_name, _, rest = left.partition(" ")
    if not IDENT_RE.match(class_name):
        raise SyntaxError(f"Invalid class name: {class_name!r}")
    args: list[tuple[str, str]] = []
    rest, pos = rest.strip(), 0
    while pos < len(rest):
        match = NEW_ARG_RE.match(rest, pos)
        if not match:
            raise SyntaxError(f"Expected field=value, got {rest[pos:].strip()!r}")
        args.append((match.group(1), match.group(2)))
        pos = match.end()
    return class_name, args

def parse_method_header(left: str) -> tuple[str, list[str]]:
    """Like a function header, but a method may have no parameters."""
    parts = left[1:].split() if left.startswith(":") else []
    if not parts or not all(IDENT_RE.match(p) for p in parts):
        raise SyntaxError('A method looks like: :param method ("def") or :method ("def")')
    if "self" in parts[:-1]:
        raise SyntaxError('"self" is added automatically, do not list it as a parameter')
    return parts[-1], parts[:-1]

def parse_class_body(lines: list[str], cls: ClassDef) -> None:
    code = [(len(l) - len(l.lstrip()), l.strip()) for l in lines
            if l.strip() and not l.strip().startswith("#")]
    if not code:
        return
    base = code[0][0]
    i = 0
    while i < len(code):
        indent, line = code[i]
        if indent != base:
            raise SyntaxError(f"Bad indentation in class {cls.name}: {line!r}")
        left, action, target = split_text_and_action(line)
        i += 1
        if action == "def" and target is None:
            name, params = parse_method_header(left)
            body: list[str] = []
            while i < len(code) and code[i][0] > base:
                body.append(code[i][1])
                i += 1
            cls.methods[name] = FunctionDef(params=params, body_lines=body)
        elif action in ("set", "new"):
            stmt = parse_statement(line, set())
            if not IDENT_RE.match(stmt.target_var):
                raise SyntaxError(f"A class field must be a simple name: {stmt.target_var!r}")
            cls.field_inits.append(stmt)
        else:
            raise SyntaxError(f'A class body allows only ("set"), ("new") and ("def"): {line!r}')

def split_text_and_action(line: str) -> tuple[str, str, str | None]:
    """Split 'left ("action") = var' into its three parts."""
    open_idx = line.rfind("(")
    close_idx = line.rfind(")")
    if open_idx == -1 or close_idx == -1 or close_idx < open_idx:
        raise SyntaxError('Expected a call in parentheses, for example: Hello World ("print")')

    # Only the text after the action is an assignment, so '==' works in expressions
    target_var: str | None = None
    tail = line[close_idx + 1:].strip()
    if tail:
        if not tail.startswith("="):
            raise SyntaxError("Unexpected characters after the closing parenthesis")
        target_var = tail[1:].strip()
        if not is_name_or_path(target_var):
            raise SyntaxError(f"Invalid variable name after '=': {target_var!r}")

    left = line[:open_idx].strip()
    inner = line[open_idx + 1:close_idx].strip()
    if not (inner.startswith('"') and inner.endswith('"') and len(inner) >= 2):
        raise SyntaxError(f"The action in parentheses must be quoted, got ({inner})")

    return left, inner[1:-1], target_var

def parse_func_header(left: str) -> tuple[str, list[str]]:
    if not left.startswith(":"):
        raise SyntaxError('A function definition must start with ":", for example: :value1 value2 fn ("def")')
    raw_params = left[1:].strip().split()
    if len(raw_params) < 2:
        raise SyntaxError('("def") needs parameters and a function name: :value1 value2 fn ("def")')

    func_name = raw_params[-1]
    params = raw_params[:-1]
    if not IDENT_RE.match(func_name):
        raise SyntaxError(f"Invalid function name: {func_name!r}")
    if func_name in BUILTIN_ACTIONS:
        raise SyntaxError(f"{func_name!r} is a built-in action, choose another function name")
    for p in params:
        if not IDENT_RE.match(p):
            raise SyntaxError(f"Invalid parameter name: {p!r}")
    return func_name, params

def eval_math_expr(expr: str, env: dict) -> float:
    """Evaluate a numeric expression without using eval()."""
    if PATH_SEP in expr:
        # Python's parser rejects "∩", so each field path becomes a temporary name
        env = dict(env)

        def replace(match: re.Match) -> str:
            value = lookup_path(match.group(0), env)
            if not isinstance(value, float):
                raise TypeError(f"Field {match.group(0)!r} is not a number")
            temp = f"__path{len(env)}"
            env[temp] = value
            return temp

        expr = PATH_RE.sub(replace, expr)

    def visit(node: ast.AST) -> float:
        if isinstance(node, ast.Constant) and type(node.value) in (int, float):
            return float(node.value)

        if isinstance(node, ast.Name):
            if node.id in env:
                try:
                    return float(env[node.id])
                except (ValueError, TypeError) as err:
                    raise TypeError(f"Variable {node.id!r} is not a number") from err
            if node.id in CONSTANTS:
                return CONSTANTS[node.id]
            raise NameError(f"Unknown variable: {node.id}")

        if isinstance(node, ast.BinOp) and type(node.op) in BINARY_OPS:
            result = BINARY_OPS[type(node.op)](visit(node.left), visit(node.right))
            if isinstance(result, complex):
                raise ValueError("The result is not a real number")
            return result

        if isinstance(node, ast.UnaryOp) and type(node.op) in UNARY_OPS:
            return UNARY_OPS[type(node.op)](visit(node.operand))

        if isinstance(node, ast.Compare) and all(type(op) in COMPARE_OPS for op in node.ops):
            left = visit(node.left)
            for op, right_node in zip(node.ops, node.comparators):
                right = visit(right_node)
                if not COMPARE_OPS[type(op)](left, right):
                    return 0.0
                left = right
            return 1.0

        if (isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
                and node.func.id in MATH_FUNCS and not node.keywords):
            return float(MATH_FUNCS[node.func.id](*(visit(arg) for arg in node.args)))

        raise SyntaxError(f"Unsupported element in numeric expression: {expr!r}")

    if not expr.strip():
        raise SyntaxError("Empty numeric expression")
    try:
        tree = ast.parse(expr.strip(), mode="eval")
    except SyntaxError as err:
        raise SyntaxError(f"Invalid numeric expression: {expr!r}") from err
    return float(visit(tree.body))

def parse_statement(line: str, known_funcs: set[str]):
    left, action, target_var = split_text_and_action(line.strip())

    if action == "def":
        if target_var is not None:
            raise SyntaxError('A ("def") statement cannot be assigned with "="')
        func_name, params = parse_func_header(left)
        return FuncDefStmt(name=func_name, params=params, body_lines=[])

    if action == "class":
        if target_var is not None:
            raise SyntaxError('A ("class") statement cannot be assigned with "="')
        name, parent = parse_class_header(left)
        return ClassDefStmt(name=name, parent=parent)

    if action in ("new", "set", "get"):
        if not left or target_var is None:
            raise SyntaxError(f'("{action}") needs a value before it and a target after "="')
        if action == "new":
            class_name, args = parse_new_args(left)
            return NewStmt(class_name=class_name, args=args, target_var=target_var)
        if action == "set":
            return SetStmt(value=left, target_var=target_var)
        if not PATH_RE.fullmatch(left):
            raise SyntaxError(f'("get") reads a field, for example hp{PATH_SEP}hero, got {left!r}')
        return GetStmt(path=left, target_var=target_var)

    if PATH_SEP in action:
        if not PATH_RE.fullmatch(action):
            raise SyntaxError(f'Invalid method call: "{action}"')
        method_name, object_path = action.split(PATH_SEP, 1)
        return MethodCallStmt(args=left.split(), method_name=method_name,
                              object_path=object_path, target_var=target_var)

    if action == "input":
        if not left:
            raise SyntaxError('A prompt text is required before ("input")')
        if target_var is None:
            raise SyntaxError('("input") needs a variable after "="')
        return InputAssignStmt(prompt=left, var_name=target_var)

    if action == "print":
        if not left:
            raise SyntaxError('A value or text is required before ("print")')
        if target_var is not None:
            raise SyntaxError('("print") does not take an "=" assignment')
        return PrintStmt(expr=left)

    if action in EXPR_ACTIONS or action in MATH_FUNCS:
        if not left:
            raise SyntaxError(f'A numeric expression is required before ("{action}")')
        return MathActionStmt(expr=left, action=action, target_var=target_var)

    if action in known_funcs:
        return FuncCallStmt(args=left.split(), func_name=action, target_var=target_var)

    raise SyntaxError(f'Unknown action in parentheses: "{action}"')


# 4. Interpreter with the "sum table" and the "hourly chance"
@dataclass
class Interpreter:
    env: dict = field(default_factory=dict)
    classes: dict[str, ClassDef] = field(default_factory=dict)
    funcs: dict[str, FunctionDef] = field(default_factory=dict)
    sum_table: dict[tuple[float, float], float] = field(default_factory=dict)
    source_file: Path | None = None
    last_result: str | float | None = None

    def resolve_value(self, text: str) -> str:
        if text in self.env:
            val = self.env[text]
        elif PATH_RE.fullmatch(text):
            val = lookup_path(text, self.env)
        else:
            return text
        if isinstance(val, float):
            return format_number(val)
        if isinstance(val, Instance):
            return f"<{val.cls.name} object>"
        return str(val)

    def _value_of(self, text: str):
        """A value for ("set") / ("new"): text, variable, field, number or expression."""
        if len(text) >= 2 and text[0] == text[-1] == '"' and '"' not in text[1:-1]:
            return text[1:-1]
        if text in self.env:
            return self.env[text]  # objects are shared by reference, not copied
        if PATH_RE.fullmatch(text):
            return lookup_path(text, self.env)
        try:
            return eval_math_expr(text, self.env)
        except (SyntaxError, NameError):
            if EXPR_HINT_RE.search(text):
                raise
            return text

    def _argument(self, raw: str):
        try:
            return float(raw)
        except ValueError:
            if PATH_RE.fullmatch(raw):
                return lookup_path(raw, self.env)
            return self.env.get(raw, raw)

    def _store(self, target: str | None, value) -> None:
        self.last_result = value
        if target:
            assign_path(target, value, self.env)

    def _create(self, node: NewStmt) -> Instance:
        cls = self.classes.get(node.class_name)
        if not cls:
            raise NameError(f"Unknown class: {node.class_name}")
        obj = Instance(cls)
        # Parent defaults first, so the child can override them
        for klass in cls.lineage():
            for init in klass.field_inits:
                scope = self._child({**self.env, **obj.fields})
                value = scope._create(init) if isinstance(init, NewStmt) else scope._value_of(init.value)
                obj.fields[init.target_var] = value
        for name, raw in node.args:
            obj.fields[name] = self._value_of(raw)
        return obj

    def _child(self, env: dict) -> "Interpreter":
        return Interpreter(
            env=env,
            classes=self.classes,
            funcs=self.funcs,
            sum_table=self.sum_table,
            source_file=self.source_file,
        )

    def _call(self, name: str, fn: FunctionDef, args: list[str], target: str | None,
              bound: dict | None = None):
        if len(args) != len(fn.params):
            raise TypeError(f"{name!r} expects {len(fn.params)} arguments, got {len(args)}")
        bound = dict(bound or {})
        bound.update({p: self._argument(a) for p, a in zip(fn.params, args)})

        sub_interp = self._child({**self.env, **bound})
        run_lines(fn.body_lines, sub_interp)

        for k, v in sub_interp.env.items():
            if k not in bound:
                self.env[k] = v

        res = sub_interp.last_result
        if target and res is not None:
            assign_path(target, res, self.env)
        return res

    def _hourly_biased_guess(self, a: float, b: float, exact_sum: float) -> float:
        """Return a candidate sum; the odds of each mode depend on the hour of day."""
        hour = datetime.now().hour
        rng = random.Random(f"{hour}-{a}-{b}-{random.random()}")
        # An exact answer is more likely near noon (12:00) and less likely at night
        exact_weight = max(15, 65 - abs(12 - hour) * 4)
        high_weight = 20 if hour < 12 else 25
        low_weight = 100 - exact_weight - high_weight

        mode = rng.choices(["exact", "greater", "less"], weights=[exact_weight, high_weight, low_weight], k=1)[0]
        delta = float(rng.randint(1, max(2, int(abs(exact_sum) // 2) + 2)))

        if mode == "greater":
            return exact_sum + delta
        if mode == "less":
            return exact_sum - delta
        return exact_sum

    def _resolve_uncertain_sum(self, a: float, b: float) -> float:
        exact_sum = a + b
        if (a, b) in self.sum_table:
            return self.sum_table[(a, b)]
        if (b, a) in self.sum_table:
            return self.sum_table[(b, a)]

        pair = f"{format_number(a)} + {format_number(b)}"
        print(f"The sum {pair} is not in the table. Are you sure you know the answer?")

        while True:
            candidate = self._hourly_biased_guess(a, b, exact_sum)
            print(f"{pair} = {format_number(candidate)}")
            answer = input("Is this correct? (yes / no / stop): ").strip().lower()

            if answer in YES_ANSWERS:
                self.sum_table[(a, b)] = candidate
                append_sum_to_file(self.source_file, a, b, candidate)
                print(f"Added to the table: {pair} = {format_number(candidate)}")
                return candidate

            if answer in NO_ANSWERS:
                print("Okay, trying another option...")
                continue

            if answer in STOP_ANSWERS:
                print(f"Guessing stopped. Using the exact value: {format_number(exact_sum)}")
                return exact_sum

            print("Please enter 'yes', 'no' or 'stop'.")

    def _eval_math_action(self, node: MathActionStmt) -> float:
        if node.action in MATH_FUNCS:
            # '16 ("sqrt")' is the same as 'sqrt(16) ("calc")'
            return eval_math_expr(f"{node.action}({node.expr})", self.env)

        if node.action == "add":
            parts = node.expr.split("+")
            if len(parts) == 2:
                a = eval_math_expr(parts[0], self.env)
                b = eval_math_expr(parts[1], self.env)
                return self._resolve_uncertain_sum(a, b)

        return eval_math_expr(node.expr, self.env)

    def eval_stmt(self, node) -> str | float | None:
        if isinstance(node, FuncDefStmt):
            self.funcs[node.name] = FunctionDef(params=node.params, body_lines=node.body_lines)
            return None

        if isinstance(node, InputAssignStmt):
            user_val = input(node.prompt + " ")
            try:
                num_val: str | float = float(user_val)
            except ValueError:
                num_val = user_val
            self._store(node.var_name, num_val)
            return num_val

        if isinstance(node, PrintStmt):
            print(self.resolve_value(node.expr))
            return None

        if isinstance(node, MathActionStmt):
            result = self._eval_math_action(node)
            self._store(node.target_var, result)
            return result

        if isinstance(node, FuncCallStmt):
            fn = self.funcs.get(node.func_name)
            if not fn:
                raise NameError(f"Unknown function: {node.func_name}")
            return self._call(node.func_name, fn, node.args, node.target_var)

        if isinstance(node, ClassDefStmt):
            parent = None
            if node.parent:
                parent = self.classes.get(node.parent)
                if not parent:
                    raise NameError(f"Unknown parent class: {node.parent}")
            cls = ClassDef(name=node.name, parent=parent)
            parse_class_body(node.body_lines, cls)
            self.classes[node.name] = cls
            return None

        if isinstance(node, NewStmt):
            obj = self._create(node)
            self._store(node.target_var, obj)
            return obj

        if isinstance(node, SetStmt):
            value = self._value_of(node.value)
            self._store(node.target_var, value)
            return value

        if isinstance(node, GetStmt):
            value = lookup_path(node.path, self.env)
            self._store(node.target_var, value)
            return value

        if isinstance(node, MethodCallStmt):
            obj = lookup_path(node.object_path, self.env)
            if not isinstance(obj, Instance):
                raise TypeError(f"{node.object_path!r} is not an object")
            method = obj.cls.find_method(node.method_name)
            if not method:
                raise NameError(f"Class {obj.cls.name} has no method {node.method_name!r}")
            return self._call(node.method_name, method, node.args, node.target_var, {"self": obj})

        raise TypeError(f"Unsupported AST node: {node}")

def run_lines(lines: list[str], interp: Interpreter, last_line: int | None = None) -> None:
    """Run lines that are already in execution order (bottom of the file first).

    last_line is the file line number of lines[0]; it is None inside a function body.
    """
    i = 0
    while i < len(lines):
        stripped = lines[i].strip()
        if not stripped or stripped.startswith("#"):
            i += 1
            continue

        try:
            stmt = parse_statement(stripped, set(interp.funcs.keys()))
            if isinstance(stmt, ClassDefStmt):
                end = i + 1
                while end < len(lines) and (
                    not lines[end].strip() or lines[end].startswith((" ", "\t", "#"))
                ):
                    end += 1
                stmt.body_lines = lines[i + 1:end]
                interp.eval_stmt(stmt)
                i = end
                continue

            if isinstance(stmt, FuncDefStmt):
                body: list[str] = []
                i += 1
                while i < len(lines):
                    body_raw = lines[i]
                    if not body_raw.strip() or not body_raw.startswith((" ", "\t")):
                        break
                    body.append(body_raw.strip())
                    i += 1
                stmt.body_lines = body
                interp.eval_stmt(stmt)
                continue

            interp.eval_stmt(stmt)
            i += 1
        except Exception as err:
            where = f"Body step {i + 1}" if last_line is None else f"Line {last_line - i}"
            raise SyntaxError(f"{where}: {err}") from err

def run_code(code: str, interp: Interpreter, first_line: int = 1) -> None:
    """Read and execute the program from the bottom line to the top one.

    Reversing once is enough: a block header written below its indented body
    comes first, and the body itself is then also executed bottom to top.
    """
    lines = code.splitlines()
    run_lines(lines[::-1], interp, last_line=first_line + len(lines) - 1)

def print_usage() -> None:
    print("Welcome to the Pomidor programming language")
    print("Usage: python main.py run <path_to_file>")

if __name__ == "__main__":
    if len(sys.argv) != 3 or sys.argv[1] != "run":
        print_usage()
        sys.exit(1)

    target_path = Path(sys.argv[2])
    if not target_path.is_file():
        print(f"Error: file not found: {target_path}", file=sys.stderr)
        sys.exit(1)

    try:
        raw_code = target_path.read_text(encoding="utf-8")
        sum_table, program_code = extract_header_table(raw_code)
        interpreter = Interpreter(sum_table=sum_table, source_file=target_path)
        first_line = len(raw_code.splitlines()) - len(program_code.splitlines()) + 1
        run_code(program_code, interpreter, first_line)
    except Exception as err:
        print(f"Runtime error: {err}", file=sys.stderr)
        sys.exit(1)