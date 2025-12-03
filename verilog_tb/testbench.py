import os
import shutil
import tempfile
from typing import Any

import numpy as np
from numcodec import bin_to_int

from .backends import IcarusBackend
from .numeric import value_to_verilog_string


class Testbench:
    def __init__(
        self,
        module_name: str,
        parameters: dict[str, dict],
        connections: dict[str, dict],
        run_dir: str | os.PathLike | None = None,
        source_dir: str | os.PathLike | None = None,
        copy_sources: bool = True,
        backend: IcarusBackend | None = None,
    ):
        self.module_name = module_name
        self.parameters = parameters
        self.connections = connections

        if run_dir is not None:
            self.run_dir = os.fspath(run_dir)
            self.run_dir_is_temp = False
        else:
            self.run_dir = tempfile.mkdtemp()
            self.run_dir_is_temp = True

        self.source_dir = os.fspath(source_dir) if source_dir is not None else None
        self.copy_sources = copy_sources
        self.backend = backend or IcarusBackend()

        self.been_run = False
        self.test_cases = [ ]
        self.parameter_sets = [ ]
        self.parameter_set_hashes = [ ]
        self.module_definition_template = self._generate_module_definition_template()
        self.required_parameters = set([ name for name, params in self.parameters.items() if params['value'] is None ])


    def __del__(self):
        if hasattr(self, 'run_dir_is_temp') and self.run_dir_is_temp and os.path.exists(self.run_dir):
            shutil.rmtree(self.run_dir)


    def add_test_case(self,
                      name: str,
                      parameters: dict[str, dict],
                      inputs: dict[str, Any],
                      outputs_expected: dict[str, Any],
                      err_tol: dict[str, dict] | None = None
                    ):
        # Get error tolerances cleanly
        err_tol_in = err_tol.copy() if err_tol is not None else {}
        err_tol = { }
        for output_name in outputs_expected.keys():
            err_tol[output_name] = { }
            for key_name in ('rtol', 'atol'):
                try:
                    err_tol[output_name][key_name] = err_tol_in[output_name][key_name]
                except (TypeError, KeyError):
                    err_tol[output_name][key_name] = 0.0

        for parameter in self.required_parameters:
            if parameter not in parameters:
                raise Exception(f'Parameter {parameter} is required for test case')

        parameter_set_hash = str(abs(hash(str(parameters))))
        if parameter_set_hash not in self.parameter_set_hashes:
            self.parameter_set_hashes.append(parameter_set_hash)
            self.parameter_sets.append({ })
            test_case_parameters = self.parameters | parameters
            for name, params in test_case_parameters.items():
                value_str = value_to_verilog_string(params['value'], params['shape'][-1], params['scale_bits'])
                self.parameter_sets[-1][name] = value_str
        parameter_set_id = len(self.parameter_sets) - 1

        test_case = {
            'name': name,
            'parameter_set_id': parameter_set_id,
            'inputs': inputs,
            'outputs_expected': outputs_expected,
            'outputs_received': { },
            'err_tol': err_tol,
            'passed': None
        }
        self.test_cases.append(test_case)

        self.been_run = False


    def run(self):
        # Fail silently if no test cases have been added
        if len(self.test_cases) == 0:
            return

        # Prepare run directory and copy sources
        os.makedirs(self.run_dir, exist_ok=True)
        if self.source_dir is not None and self.copy_sources:
            for root, _, files in os.walk(self.source_dir):
                rel_root = os.path.relpath(root, self.source_dir)
                target_root = os.path.join(self.run_dir, rel_root)
                os.makedirs(target_root, exist_ok=True)
                for name in files:
                    src_path = os.path.join(root, name)
                    dst_path = os.path.join(target_root, name)
                    with open(src_path, 'rb') as src_f, open(dst_path, 'wb') as dst_f:
                        dst_f.write(src_f.read())

        # Generate testbench
        tb_str = self._generate_verilog_testbench()

        # Write testbench to file
        with open(os.path.join(self.run_dir, f'tb_{self.module_name}.sv'), 'w') as f:
            f.write(tb_str)

        # Compile and run simulation via backend
        result_output = self.backend.run_testbench(
            run_dir=self.run_dir,
            module_name=self.module_name,
        )
        if 'TESTBENCH FINISHED' not in result_output:
            raise Exception('Testbench failed')

        # Parse results
        test_case_id = -1
        for line in result_output.split('\n'):
            if len(line) == 0:
                continue
            elif line == 'TESTBENCH FINISHED':
                break
            elif line.startswith('TEST CASE'):
                test_case_id += 1
            else:
                name, value = line.split()
                value = int(value, 16)

                # Get output connection parameters
                connection = self.connections[name]
                shape = connection['shape']
                scale_bits = connection['scale_bits']
                signed = connection['signed']

                # Split value into shape
                n_bits = np.prod(shape)
                value_bin = f'{value:0{n_bits}b}'
                value_arr_bin = np.array([ bit for bit in value_bin ])
                value_arr_bin = value_arr_bin.reshape(shape)
                value_arr_bin = np.apply_along_axis(''.join, -1, value_arr_bin)
                value_arr_int = np.vectorize(bin_to_int)(value_arr_bin, signed)
                value_arr = value_arr_int / (1 << scale_bits)
                self.test_cases[test_case_id]['outputs_received'][name] = value_arr

        # Update been_run flag
        self.been_run = True


    def evaluate(self,
                 err_tol: dict = None,
                 verbosity: int = 0,
                 mask_passes: int = 0
                ):
        # Check that testbench has been run
        if not self.been_run:
            raise Exception('Testbench has not been run')

        # Analyse results
        n_cases = len(self.test_cases)
        n_passed = 0
        n_failed = 0
        for test_case_id, test_case in enumerate(self.test_cases):
            status_lines = [ ]
            if verbosity >= 2:
                status_lines.append(f'TEST CASE {test_case_id}: ')
                status_lines.append(f'  * NAME: {test_case["name"]}')

            any_outputs_failed = False
            for output_name in test_case['outputs_expected'].keys():
                expected = test_case['outputs_expected'][output_name]
                received = test_case['outputs_received'][output_name]

                # Get error tolerances cleanly
                try:
                    atol = err_tol[output_name]['atol']
                    rtol = err_tol[output_name]['rtol']
                except (AttributeError, TypeError, KeyError):
                    atol = test_case['err_tol'][output_name]['atol']
                    rtol = test_case['err_tol'][output_name]['rtol']

                if expected is None:
                    expected_str = 'None'
                    received_str = str(np.vectorize(lambda x: f'{x:.3e}')(received)).replace('\'', '')
                else:
                    expected_str = str(np.vectorize(lambda x: f'{x:.3e}')(expected)).replace('\'', '')
                    received_str = str(np.vectorize(lambda x: f'{x:.3e}')(received)).replace('\'', '')
                    abs_diff_str = str(np.vectorize(lambda x: f'{x:.3e}')(abs(received - expected))).replace('\'', '')
                    err_tol_str =  str(np.vectorize(lambda x: f'{x:.3e}')(atol + rtol * abs(expected))).replace('\'', '')

                # Check pass criteria
                output_passed = None
                # Always pass if expected is None
                if expected is None:
                    output_passed = True
                else:
                    abs_diff = abs(received - expected)
                    output_passed = abs_diff <= atol + rtol * abs(expected)
                    output_passed = np.all(output_passed)

                if not output_passed:
                    any_outputs_failed = True

                # TODO: clean this up
                if verbosity >= 3:
                    if output_passed and mask_passes >= 3:
                        continue
                    if output_passed:
                        status_lines.append(f'  * {output_name}: PASSED')
                    else:
                        status_lines.append(f'  * {output_name}: FAILED')
                    if expected is None:
                        status_lines.append(f'    * Expected: (anything)')
                        status_lines.append(f'    * Received: {received_str}')
                    else:
                        status_lines.append(f'    * Expected: {expected_str}')
                        status_lines.append(f'    * Received: {received_str}')
                        status_lines.append(f'    * Abs diff: {abs_diff_str}')
                        status_lines.append(f'    * Err tol:  {err_tol_str}')

            test_passed = not any_outputs_failed

            if test_passed:
                if verbosity >= 2:
                    status_lines[0] += 'PASSED ✅'
                n_passed += 1
            else:
                if verbosity >= 2:
                    status_lines[0] += 'FAILED ❌'
                n_failed += 1

            if verbosity >= 2:
                if test_passed and mask_passes >= 2:
                    continue
                print()
                print('\n'.join(status_lines))

        if verbosity >= 1:
            print()
            print('SUMMARY')
            print('-------')
            print(f'{n_passed}/{n_cases} passed ({n_passed / n_cases * 100:.2f}%)')
            print(f'{n_failed}/{n_cases} failed ({n_failed / n_cases * 100:.2f}%)')
            print()

        return n_passed, n_failed, n_cases


    def _generate_module_definition_template(self, indent: int = 4) -> str:
        definition_lines = [ ]

        # Only add parameter section if there are parameters
        if len(self.parameters) > 0:
            definition_lines.append(f'{self.module_name} #(')

            for name, params in self.parameters.items():
                definition_lines.append(f'    .{name}({{{name}}}),')
            definition_lines[-1] = definition_lines[-1][:-1]

            definition_lines.append(f') dut_{{dut_id}} (')
        else:
            definition_lines.append(f'{self.module_name} dut_{{dut_id}} (')

        for name, params in self.connections.items():
            if params['type'] == 'input':
                definition_lines.append(f'    .{name}({name}),')
            elif params['type'] == 'output':
                definition_lines.append(f'    .{name}({name}_{{dut_id}}),')
        definition_lines[-1] = definition_lines[-1][:-1]

        definition_lines.append(');')
        for line_id in range(len(definition_lines)):
            definition_lines[line_id] = ' ' * indent + definition_lines[line_id]

        module_definition = '\n'.join(definition_lines)

        return module_definition


    def _generate_verilog_testbench(self) -> str:
        tb_lines = [ ]

        # Define testbench module
        tb_lines.append('module tb;')
        tb_lines.append('')

        # Declare inputs
        for name, params in self.connections.items():
            if params['type'] != 'input':
                continue
            shape = ' '.join( f'[{width-1}:0]' for width in params['shape'] )
            signed = 'signed' if params['signed'] else ''
            tb_lines.append(f'    logic {signed} {shape} {name};'.replace('  ', ' '))

        # Declare outputs (one set for each parameter set)
        for name, params in self.connections.items():
            if params['type'] != 'output':
                continue
            shape = ' '.join( f'[{width-1}:0]' for width in params['shape'] )
            signed = 'signed' if params['signed'] else ''
            for ps_id in range(len(self.parameter_sets)):
                tb_lines.append(f'    logic {signed} {shape} {name}_{ps_id};'.replace('  ', ' '))
        tb_lines.append('')

        # Instantiate DUTs (one for each parameter set)
        for ps_id, ps in enumerate(self.parameter_sets):
            module_definition = self.module_definition_template.format(
                dut_id=ps_id,
                **ps
            )
            tb_lines.append(module_definition)
            tb_lines.append('')

        # Add test cases
        tb_lines.append('    initial begin')
        for test_case_id, test_case in enumerate(self.test_cases):
            tb_lines.append('')
            for input_name, input_value in test_case['inputs'].items():
                bit_width = self.connections[input_name]['shape'][-1]
                scale_bits = self.connections[input_name]['scale_bits']
                input_value_str = value_to_verilog_string(input_value, bit_width, scale_bits)
                tb_lines.append(f'        {input_name} = {input_value_str};')
            tb_lines.append('        #1;')
            tb_lines.append('        $display("");')
            tb_lines.append(f'        $display("TEST CASE {test_case_id}");')
            for output_name in test_case['outputs_expected'].keys():
                tb_lines.append(f'        $display("{output_name} %h", {output_name}_{test_case["parameter_set_id"]});')
        tb_lines.append('')
        tb_lines.append('        $display("");')
        tb_lines.append('        $display("TESTBENCH FINISHED");')
        tb_lines.append('        $display("");')
        tb_lines.append('        $finish;')
        tb_lines.append('')
        tb_lines.append('    end')
        tb_lines.append('endmodule')

        tb_str = '\n'.join(tb_lines)
        return tb_str
