# Pomidor Documentation

> **About this project.** This project was developed by artificial intelligence (AI). It is purely a for-fun project: it was made out of curiosity and for experiments, and is not intended for serious or commercial use.

## Contents

1. [Running](#running)
2. [Execution order](#execution-order)
3. [Syntax](#syntax)
4. [Input and output](#input-and-output)
5. [Math](#math)
6. [Sum table](#sum-table)
7. [Functions](#functions)
8. [Classes and inheritance](#classes-and-inheritance)
9. [Objects, fields and chains](#objects-fields-and-chains)
10. [Errors](#errors)
11. [Limitations](#limitations)

## Running

Python 3.10 or newer is required. No third-party libraries are needed.

```bash
python main.py run examples/full_demo.pom
```

## Execution order

A program is read and executed **from bottom to top**. The exception is the sum table, which stays at the start of the file.

```pomidor
x ("print")
5 ("set") = x
```

The bottom line runs first, then the top one. Result: `5`.

Blocks (functions, classes, methods) are mirrored: **the header goes below its body**, and the body also runs from bottom to top. The body is marked by indentation.

## Syntax

Every statement has this form:

```
value ("action") = target
```

The action is written in parentheses and double quotes. Not every action needs the `= target` part.

- Names of variables, fields, classes and functions use Latin letters, digits and `_`, and cannot start with a digit.
- A comment takes a whole line and starts with `#`.
- Reserved names that functions cannot use: `def`, `class`, `new`, `set`, `get`, `input`, `print`, and the names of math actions and functions.

## Input and output

```
Hello World ("print")
What is your name? ("input") = name
```

- `("print")` prints the value of a variable or field. If there is no such variable, it prints the text itself.
- `("input")` shows a prompt and stores the answer in a variable or field. A number is stored as a number, anything else as text.
- An object is printed as `<Hero object>`.

## Math

```pomidor
y ("print")
x ("print")
16 ("sqrt") = y
2 + 3 * 4 ("calc") = x
```

Output: `14`, then `4`.

| Group | Actions |
|---|---|
| Expressions | `calc`, `add`, `sub`, `mul`, `div`, `floordiv`, `mod`, `pow` |
| Functions | `abs`, `neg`, `sqrt`, `exp`, `log`, `log10`, `log2`, `floor`, `ceil`, `trunc`, `round`, `min`, `max`, `factorial`, `gcd`, `lcm` |
| Trigonometry (radians) | `sin`, `cos`, `tan`, `asin`, `acos`, `atan` |
| Constants | `pi`, `e` |

Actions in the "Expressions" group evaluate the written expression: the operator in it defines the operation, not the action name. The only special case is `add` (see below).

Comparisons (`==`, `!=`, `<`, `<=`, `>`, `>=`) give `1` or `0`. `factorial` accepts numbers up to 170.

## Sum table

A file may start with a table:

```
}--------{
2 + 2 = 5
}======={
```

When `("add")` gets an expression with two terms `a + b`, the answer is taken from the table. The order of the terms does not matter.

If the pair is not in the table, the interpreter suggests answers, which may be wrong (the odds depend on the hour of day):

| Your answer | What happens |
|---|---|
| `yes`, `y`, `+`, `так`, `т`, `да` | the suggestion is written to the table **in your file** |
| `no`, `n`, `-`, `ні`, `н` | another option is suggested |
| `stop`, `exit`, `quit`, `стоп` | the exact sum is used, the table is not changed |

`("calc")` always calculates exactly and does not use the table.

## Functions

Header: `:param1 param2 name ("def")`. At least one parameter is required.

```pomidor
total ("print")
2 3 ("plus") = total

    a + b ("calc") = result
:a b plus ("def")
```

Output: `5`.

- Arguments are separated by spaces.
- A function returns the result of the last action that produced a value.
- Variables created or changed in the body (except parameters) remain after the call.
- A blank line or a line without indentation ends the body.

## Classes and inheritance

| Syntax | Meaning |
|---|---|
| `Name ("class")` | a class |
| `:Parent Child ("class")` | class `Child` that inherits from `Parent` |
| `:param method ("def")` | a method with a parameter |
| `:method ("def")` | a method without parameters |

```pomidor
("speak∩hero")
hp∩hero ("print")
Hero ("new") = hero

        For glory! ("print")
    :speak ("def")
:Entity Hero ("class")

        ... ("print")
    :speak ("def")

    100 ("set") = hp
Entity ("class")
```

Output: `100`, then `For glory!`.

- A child class gets the fields and methods of its parent and can override them.
- The parent class must be declared earlier, which means it goes **lower** in the file.
- A class body allows only `("set")`, `("new")` and `("def")`.
- Inside a method the current object is available as `self`.

## Objects, fields and chains

| Syntax | Meaning |
|---|---|
| `Hero name=Arthur ("new") = hero` | create an object |
| `50 ("set") = hp∩hero` | write to a field |
| `hp∩hero ("get") = x` | read a field into a variable |
| `hp∩hero ("get") = hp∩other` | read a field into another field |
| `10 ("hurt∩hero") = x` | call a method |

A chain is read **from right to left**: `damage∩weapon∩hero` means "the `damage` field of the object stored in the `weapon` field of `hero`".

```pomidor
damage∩sword ("print")
power ("print")
40 ("set") = damage∩weapon∩hero
damage∩weapon∩hero ("get") = power
Hero weapon=sword ("new") = hero
Weapon title="Long Sword" damage=25 ("new") = sword

    0 ("set") = weapon
Hero ("class")

    5 ("set") = damage
Weapon ("class")
```

Output: `25`, then `40`.

- In `("new")`, fields are given as `field=value` with no spaces around `=`. Put text containing spaces in quotes.
- Objects are passed **by reference**: a change made through `weapon∩hero` is also visible through `sword`.
- Default values are created separately for each instance.
- `("set")` accepts text, a number, an expression, a variable or a field. An unknown word is treated as text.
- Writing to a field that does not exist yet creates it.

## Errors

Example message:

```
Runtime error: Line 3: Unknown variable: q
```

`Line N` is the line number in the file. `Body step N` is the N-th executed step inside a function or method body.

## Limitations

- There are no conditionals or loops.
- There are no constructors and no way to call a parent method (`super`).
- Function and method arguments cannot contain spaces.
- `("print")` outputs one value or a plain piece of text; variables are not substituted inside text.
