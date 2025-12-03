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
    <a href="#overview">Overview</a> •
    <a href="#features">Features</a> •
    <a href="#getting-started">Getting Started</a> •
    <a href="#api-overview">API Overview</a> •
    <a href="#examples">Examples</a> •
    <a href="#testing">Testing</a> •
    <a href="#status--licence">Status & Licence</a>
    </p>
    <p></p>
</p>

<br>

## Overview

Testing hardware designs often requires writing repetitive SystemVerilog testbench code, manually parsing simulation outputs, and comparing results against expected values. This becomes tedious when iterating on parameterised modules or running many test cases.

`verilog_tb` provides a Python interface that automates this workflow:

- Define your module's inputs, outputs, and parameters in Python dictionaries.
- Add test cases with input values and expected outputs.
- Run the simulation with a single method call.
- Evaluate results with configurable tolerances.

The library generates SystemVerilog testbench code, compiles and runs it via a simulation backend (currently Icarus Verilog), parses the output, and reports pass/fail status for each test case.

It is particularly useful for fixed-point numeric designs where you want to verify hardware outputs against floating-point reference models in Python.

<br>

## Features

- **Automatic testbench generation**
  - Generates complete SystemVerilog testbench files from Python specifications.
  - Handles module instantiation, parameter overrides, and signal declarations.
  - Supports multi-dimensional arrays and packed signals.
- **Fixed-point numeric support**
  - Converts Python floats and NumPy arrays to Verilog fixed-point literals.
  - Configurable bit-widths and fractional scaling.
  - Signed and unsigned representations.
- **Parameterised module testing**
  - Test multiple parameter configurations in a single run.
  - Automatic deduplication of parameter sets.
  - Each unique parameter set gets its own DUT instance.
- **Flexible tolerance checking**
  - Per-output absolute and relative tolerance settings.
  - Supports `None` expected values for outputs you just want to observe.
  - Detailed pass/fail reporting with configurable verbosity.
- **Backend abstraction**
  - Clean separation between testbench logic and simulation execution.
  - Icarus Verilog backend included (uses `iverilog`).
  - Easy to extend for other simulators.
- **Temporary or persistent run directories**
  - Automatic cleanup of temporary directories.
  - Option to specify a persistent directory for debugging.

<br>

## Getting Started

### Prerequisites

- Python 3.10 or later
- NumPy
- [numcodec](https://github.com/wrochira/numcodec) (for binary/integer conversions)
- Icarus Verilog (the `iverilog` command must be available)

### Installation

From the project root:

```bash
pip install -e .
```

This installs `verilog_tb` in editable mode so changes to the source are reflected immediately in your environment.

You can then import the package:

```python
import verilog_tb
```

Or import specific components:

```python
from verilog_tb import Testbench, IcarusBackend
```

### Basic Example

Here's a minimal example testing a simple adder module:

```python
from verilog_tb import Testbench

# Define the module interface
connections = {
    'a': {'type': 'input',  'shape': (8,), 'scale_bits': 0, 'signed': False},
    'b': {'type': 'input',  'shape': (8,), 'scale_bits': 0, 'signed': False},
    'y': {'type': 'output', 'shape': (9,), 'scale_bits': 0, 'signed': False},
}

# Create the testbench
tb = Testbench(
    module_name='adder',
    parameters={},
    connections=connections,
    source_dir='./verilog',
)

# Add test cases
tb.add_test_case(
    name='zero_plus_zero',
    parameters={},
    inputs={'a': 0, 'b': 0},
    outputs_expected={'y': 0},
)

tb.add_test_case(
    name='one_plus_one',
    parameters={},
    inputs={'a': 1, 'b': 1},
    outputs_expected={'y': 2},
)

# Run and evaluate
tb.run()
passed, failed, total = tb.evaluate(verbosity=1)
```

<br>

## API Overview

The main implementation is spread across three modules:

- `verilog_tb.testbench` – the `Testbench` class
- `verilog_tb.backends` – simulation backend implementations
- `verilog_tb.numeric` – Verilog literal conversion utilities

### Testbench Class

#### `Testbench.__init__(...)`

Create a new testbench instance.

```python
Testbench(
    module_name: str,
    parameters: dict[str, dict],
    connections: dict[str, dict],
    run_dir: str | os.PathLike | None = None,
    source_dir: str | os.PathLike | None = None,
    copy_sources: bool = True,
    backend: IcarusBackend | None = None,
)
```

**Parameters:**

- `module_name` – the name of the Verilog module under test.
- `parameters` – a dictionary defining module parameters. Each entry maps a parameter name to a dict with keys:
  - `value` – the default value, or `None` if required per test case.
  - `shape` – a tuple giving the bit dimensions (e.g. `(32,)`).
  - `scale_bits` – number of fractional bits for fixed-point scaling.
- `connections` – a dictionary defining the module's ports. Each entry maps a signal name to a dict with keys:
  - `type` – either `'input'` or `'output'`.
  - `shape` – a tuple giving the dimensions (e.g. `(8,)` for 8 bits, `(4, 8)` for 4×8).
  - `scale_bits` – number of fractional bits.
  - `signed` – `True` for signed signals, `False` for unsigned.
- `run_dir` – optional directory for simulation files. If `None`, a temporary directory is used and cleaned up automatically.
- `source_dir` – directory containing the Verilog source files.
- `copy_sources` – if `True`, copies source files to the run directory before simulation.
- `backend` – an `IcarusBackend` instance, or `None` to use the default.

#### `Testbench.add_test_case(...)`

Add a test case to the testbench.

```python
tb.add_test_case(
    name: str,
    parameters: dict,
    inputs: dict,
    outputs_expected: dict,
    err_tol: dict | None = None,
)
```

**Parameters:**

- `name` – a descriptive name for the test case.
- `parameters` – values for any required parameters (those with `value=None` in the constructor).
- `inputs` – a dictionary mapping input signal names to values. Values can be:
  - Scalars (int or float)
  - Lists or NumPy arrays for multi-dimensional signals
- `outputs_expected` – a dictionary mapping output signal names to expected values. Use `None` to skip comparison (the output will still be captured).
- `err_tol` – optional per-output tolerance settings. Structure:
  ```python
  {
      'output_name': {'atol': 0.01, 'rtol': 0.001},
      ...
  }
  ```

#### `Testbench.run()`

Run all test cases.

- Prepares the run directory and copies sources if configured.
- Generates the SystemVerilog testbench file.
- Invokes the simulation backend.
- Parses the simulation output and stores results.

Raises an exception if the testbench fails to complete (i.e. if `TESTBENCH FINISHED` is not found in the output).

#### `Testbench.evaluate(...) -> tuple[int, int, int]`

Evaluate test results and report pass/fail status.

```python
passed, failed, total = tb.evaluate(
    err_tol: dict = None,
    verbosity: int = 0,
    mask_passes: int = 0,
)
```

**Parameters:**

- `err_tol` – optional override for per-output tolerances (same structure as in `add_test_case`).
- `verbosity` – controls output detail:
  - `0` – silent
  - `1` – print summary only
  - `2` – print each test case result
  - `3` – print detailed per-output comparisons
- `mask_passes` – hide passing results when verbosity is at or above this level.

**Returns:**

A tuple `(passed, failed, total)` with the counts of passed, failed, and total test cases.

### IcarusBackend Class

#### `IcarusBackend.__init__(...)`

Configure the Icarus Verilog backend.

```python
IcarusBackend(
    iverilog_cmd: str = 'iverilog',
    compile_args: list[str] | None = None,
)
```

**Parameters:**

- `iverilog_cmd` – path to the `iverilog` executable.
- `compile_args` – additional arguments to pass to `iverilog`. Defaults to `['-g2012']` for SystemVerilog 2012 support.

#### `IcarusBackend.run_testbench(...) -> str`

Compile and run the testbench.

```python
output = backend.run_testbench(
    run_dir: str | Path,
    module_name: str,
)
```

**Parameters:**

- `run_dir` – directory containing the source and testbench files.
- `module_name` – the module name (used to locate `<module_name>.sv` and `tb_<module_name>.sv`).

**Returns:**

The simulation's standard output as a string.

### Numeric Utilities

#### `value_to_verilog_string(...) -> str`

Convert a Python value to a Verilog literal string.

```python
value_to_verilog_string(
    x,
    bit_width: int = 32,
    scale_bits: int = 0,
    format: str = 'd',
) -> str
```

**Parameters:**

- `x` – a scalar, list, or NumPy array.
- `bit_width` – the bit-width of each element.
- `scale_bits` – number of fractional bits (value is multiplied by $2^{\text{scale\_bits}}$).
- `format` – output format: `'d'` (decimal), `'h'` (hex), or `'b'` (binary).

**Returns:**

A Verilog literal such as `8'd255` or `{ 8'd1, 8'd2, 8'd3 }` for arrays.

#### `number_to_verilog_string(...) -> str`

Convert a single number to a Verilog literal.

```python
number_to_verilog_string(
    x,
    bit_width: int = 32,
    scale_bits: int = 0,
    format: str = 'd',
) -> str
```

Same parameters as `value_to_verilog_string`, but for scalar values only.

<br>

## Examples

### Testing a Fixed-Point Multiplier

```python
import numpy as np
from verilog_tb import Testbench

# 16-bit inputs with 8 fractional bits (Q8.8 format)
connections = {
    'a': {'type': 'input',  'shape': (16,), 'scale_bits': 8, 'signed': True},
    'b': {'type': 'input',  'shape': (16,), 'scale_bits': 8, 'signed': True},
    'y': {'type': 'output', 'shape': (32,), 'scale_bits': 16, 'signed': True},
}

tb = Testbench(
    module_name='fixed_mult',
    parameters={},
    connections=connections,
    source_dir='./verilog',
)

# Test some values
test_values = [
    (0.5, 0.5, 0.25),
    (-1.0, 0.5, -0.5),
    (1.5, -2.0, -3.0),
]

for a, b, expected in test_values:
    tb.add_test_case(
        name=f'{a} * {b}',
        parameters={},
        inputs={'a': a, 'b': b},
        outputs_expected={'y': expected},
        err_tol={'y': {'atol': 0.01, 'rtol': 0}},
    )

tb.run()
passed, failed, total = tb.evaluate(verbosity=2)
```

### Testing a Parameterised Module

```python
from verilog_tb import Testbench

# Module has a configurable DATA_WIDTH parameter
parameters = {
    'DATA_WIDTH': {'value': None, 'shape': (32,), 'scale_bits': 0},
}

connections = {
    'in_data':  {'type': 'input',  'shape': (32,), 'scale_bits': 0, 'signed': False},
    'out_data': {'type': 'output', 'shape': (32,), 'scale_bits': 0, 'signed': False},
}

tb = Testbench(
    module_name='data_processor',
    parameters=parameters,
    connections=connections,
    source_dir='./verilog',
)

# Test with 8-bit width
tb.add_test_case(
    name='8-bit mode',
    parameters={'DATA_WIDTH': {'value': 8, 'shape': (32,), 'scale_bits': 0}},
    inputs={'in_data': 0xFF},
    outputs_expected={'out_data': 0xFF},
)

# Test with 16-bit width
tb.add_test_case(
    name='16-bit mode',
    parameters={'DATA_WIDTH': {'value': 16, 'shape': (32,), 'scale_bits': 0}},
    inputs={'in_data': 0xFFFF},
    outputs_expected={'out_data': 0xFFFF},
)

tb.run()
tb.evaluate(verbosity=2)
```

### Testing Multi-Dimensional Signals

```python
import numpy as np
from verilog_tb import Testbench

# A module with a 4-element array of 8-bit values
connections = {
    'vec_in':  {'type': 'input',  'shape': (4, 8), 'scale_bits': 0, 'signed': False},
    'vec_out': {'type': 'output', 'shape': (4, 8), 'scale_bits': 0, 'signed': False},
}

tb = Testbench(
    module_name='vector_processor',
    parameters={},
    connections=connections,
    source_dir='./verilog',
)

# Pass a NumPy array as input
input_vec = np.array([1, 2, 3, 4])
expected_vec = np.array([2, 4, 6, 8])  # Assume module doubles each element

tb.add_test_case(
    name='double_vector',
    parameters={},
    inputs={'vec_in': input_vec},
    outputs_expected={'vec_out': expected_vec},
)

tb.run()
tb.evaluate(verbosity=3)
```

<br>

## Testing

The library is designed to be tested via the modules you use it with. A typical workflow:

1. Create a Verilog module and a reference Python implementation.
2. Write a test script that creates a `Testbench`, adds test cases, and calls `run()` and `evaluate()`.
3. Run the test script with `pytest` or directly.

Example test file structure:

```python
import pytest
from verilog_tb import Testbench

def test_my_module():
    # ... set up testbench ...
    tb.run()
    passed, failed, total = tb.evaluate(verbosity=1)
    assert failed == 0, f'{failed}/{total} test cases failed'
```

Run with:

```bash
pytest test_my_module.py -v
```

<br>

## Status & Licence

This project is small and stable and is not undergoing active development, aside from occasional refinements or extensions.

This project is licensed under the [CC BY-NC-SA 4.0 Licence](https://creativecommons.org/licenses/by-nc-sa/4.0/). You can freely use, modify, and share this work for non-commercial purposes. You must give appropriate credit. Any modifications must be shared under the same licence. You cannot use this work for commercial purposes without permission.

[![CC BY-NC-SA 4.0](https://licensebuttons.net/l/by-nc-sa/4.0/88x31.png)](https://creativecommons.org/licenses/by-nc-sa/4.0/)

