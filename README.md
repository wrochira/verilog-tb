<p align="center">
    <img src=".assets/img/icon.svg" alt="Project Icon" width="150">
    <br>
    <h1 align="center">
        Verilog-TB
    </h1>
    <h3 align="center">
        A Python library for generating and running SystemVerilog testbenches.
    </h3>
    <p></p>
    <p align="center">
    <a href="#about">About</a> •
    <a href="#key-features">Key Features</a> •
    <a href="#quick-start">Quick Start</a> •
    <a href="#learn-more">Learn More</a>
    </p>
    <p></p>
</p>

## About

`verilog_tb` automates the workflow of testing Verilog/SystemVerilog hardware modules from Python. It generates testbench code, runs the simulation, parses the output, and reports pass/fail status – all from a simple Python API.

It is particularly useful for fixed-point numeric designs where you want to verify hardware outputs against floating-point reference models in Python.

## Key Features

- **Automatic testbench generation** – Generates complete SystemVerilog testbench files from Python specifications. Handles module instantiation, parameter overrides, and signal declarations.
- **Fixed-point numeric support** – Converts Python floats and NumPy arrays to Verilog fixed-point literals with configurable bit-widths and fractional scaling.
- **Parameterised module testing** – Test multiple parameter configurations in a single run with automatic deduplication of parameter sets.
- **Flexible tolerance checking** – Per-output absolute and relative tolerance settings with detailed pass/fail reporting.
- **Backend abstraction** – Clean separation between testbench logic and simulation execution. Icarus Verilog backend included; easy to extend for other simulators.

## Quick Start

### Installation

Clone the repository and install it into your environment (for development you will typically want an editable install):

```bash
pip install -e .
```

You can then import the module as:

```python
from verilog_tb import Testbench
```

### Basic Usage

Define your module interface and add test cases:

```python
from verilog_tb import Testbench

connections = {
    'a': {'type': 'input',  'shape': (8,), 'scale_bits': 0, 'signed': False},
    'b': {'type': 'input',  'shape': (8,), 'scale_bits': 0, 'signed': False},
    'y': {'type': 'output', 'shape': (9,), 'scale_bits': 0, 'signed': False},
}

tb = Testbench(
    module_name='adder',
    parameters={},
    connections=connections,
    source_dir='./verilog',
)

tb.add_test_case(
    name='one_plus_one',
    parameters={},
    inputs={'a': 1, 'b': 1},
    outputs_expected={'y': 2},
)

tb.run()
passed, failed, total = tb.evaluate(verbosity=1)
```

For more examples, including fixed-point multipliers and parameterised modules, see **[DOCUMENTATION.md](DOCUMENTATION.md)**.

## Learn More

The full API, design notes, and additional examples are documented in **[DOCUMENTATION.md](DOCUMENTATION.md)**.

## Status & Licence

This module is small and stable and is not under active development beyond occasional refinements.

This project is licensed under the [CC BY-NC-SA 4.0 Licence](https://creativecommons.org/licenses/by-nc-sa/4.0/). You can freely use, modify, and share this work for non-commercial purposes. You must give appropriate credit. Any modifications must be shared under the same licence. You cannot use this work for commercial purposes without permission.

[![CC BY-NC-SA 4.0](https://licensebuttons.net/l/by-nc-sa/4.0/88x31.png)](https://creativecommons.org/licenses/by-nc-sa/4.0/)
