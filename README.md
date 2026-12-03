# 🍅 Pomidor Programming Language

**Learn Pomidor, become a Senior Pomidor.** Read bottom to top. Ripeness not guaranteed.

> This project was developed by AI and is purely for fun.

Pomidor is a tiny interpreted language written in Python. Programs run **from bottom to top**, and `("add")` trusts the sum table at the start of the file more than it trusts math.

## Features

- Bottom-to-top execution
- A sum table that can disagree with arithmetic
- Functions
- Classes with inheritance and method overriding
- Reading fields with `("get")`
- Nested objects and `∩` chains

## Quick start

You need Python 3.10 or newer. No third-party libraries.

```bash
python main.py run examples/full_demo.pom
```

## Example

Read it from the bottom up:

```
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

Output:

```
100
For glory!
```

## Career ladder

| Level | Achievement |
|---|---|
| 🌱 Seedling | Printed `Hello World` |
| 🟢 Junior Green Tomato | Understood why the program starts at the end |
| 🟡 Middle Pomidor | Never confuses `hp∩hero` with `hero∩hp` |
| 🍅 Senior Pomidor | Reads everything bottom to top, even contracts |
| 🥫 Tomato Paste Team Lead | Burned out, but still useful |

## Documentation

See the [full documentation](DOCUMENTATION_EN.md).

## License

MIT, see [LICENSE](LICENSE). Take it, use it, grow your own tomatoes.

*No tomatoes were harmed during development.*
