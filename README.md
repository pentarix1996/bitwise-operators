# Shift Operators Lab

![License](https://img.shields.io/badge/license-MIT-green) ![Status](https://img.shields.io/badge/status-stable-brightgreen) ![Python](https://img.shields.io/badge/python-3.11%2B-blue) ![Topic](https://img.shields.io/badge/topic-bitwise%20operators-orange) ![Pipelines](https://img.shields.io/badge/%3C%3C%20%7C%20%3E%3E-declarative%20API-ff69b4)

A small lab to explore how Python's bitwise operators (`<<`, `>>`, `&`, `|`, `^`, `~`) solve real-world problems and how overloading them can power a declarative API. It includes three practical cases plus a tiny queue/pipeline prototype that is composed entirely with shift operators.

## Purpose
- Show realistic, compact patterns for packing, masking, and parsing data with bitwise operations.
- Provide runnable examples that highlight why these techniques are still useful outside of systems programming.
- Demonstrate operator overloading to chain producers, transforms, and consumers into readable data pipelines.

## Repository map
- `examples/case_1/masks.py` — permission and status masks for users (`<<`, `>>`, `&`, `|`).
- `examples/case_2/rgb.py` — pack/unpack 24-bit RGB values and generate gradients (`<<`, `>>`).
- `examples/case_3/header_parser.py` — build and parse a compact 20-bit protocol header (`<<`, `>>`, masks).
- `queueflow/` — minimal runtime that overloads `>>` / `<<` to wire pipelines; see `in_memory.py` for an end-to-end demo.

## Real-world inspired cases
**1) Permissions & status masks** (`examples/case_1/masks.py`)
- Packs READ/WRITE/EXECUTE plus ACTIVE/ADMIN flags into a single integer, ideal for DB columns or tokens.
- Uses `<<` to position bits, `>>` and masks to deserialize quickly.
- Run: `python examples/case_1/masks.py`.

**2) RGB packing** (`examples/case_2/rgb.py`)
- Stores an RGB color in 24 bits (`red << 16 | green << 8 | blue`) for LEDs, buffers, or sockets.
- Demonstrates dimming with `channel >> 1` and generating gradients as packed integers.
- Run: `python examples/case_2/rgb.py`.

**3) Binary protocol header** (`examples/case_3/header_parser.py`)
- Layout `[version:3][type:5][flags:2][payload_length:10]` packed into 20 bits.
- `>>` plus small masks recover each field, mirroring common IoT/network headers.
- Run: `python examples/case_3/header_parser.py`.

## Declarative pipelines with operator overloading
`queueflow` overloads `>>` / `<<` so data pipelines read like a diagram. The same shift operators used in the bitwise demos power the composition API:

```python
from queueflow import BackendScope, InMemoryBackend, Producer, Transform, Consumer

with BackendScope(InMemoryBackend()):
    pipe = (
        Producer("numbers", source=lambda: range(1, 6))
        >> Transform("square", fn=lambda x: x * x)
        >> Consumer("printer", fn=lambda x: print(f"out={x}"))
    )

    # Reverse wiring works too: Consumer << Transform << Producer
    pipe2 = (
        Consumer("printer2", fn=lambda x: print(f"out2={x}"))
        << Transform("inc", fn=lambda x: x + 1)
        << Producer("numbers2", source=lambda: range(10, 13))
    )

    with pipe, pipe2:
        pipe.join(timeout=5.0)
        pipe2.join(timeout=5.0)
```

### Why overload?
- Keeps the “flow” readable without helper builders or DSL strings.
- Enforces directionality (`A >> B` reads left-to-right, `C << B` reads right-to-left) while producing the same `Pipeline` object.
- Encourages composability: any `Producer`, `Transform`, or `Consumer` can be chained in one expression.

## Getting started
1) Python 3.11+. Create a virtualenv if desired: `python -m venv .venv && source .venv/bin/activate`.
2) Install the only runtime dependency for the demos: `pip install -r requirents.txt` (Typer for colored CLI output).
3) Run any example (see commands above) or the pipeline demo: `python in_memory.py`.

## License
This project is licensed under the MIT License — see `LICENSE` for details.
