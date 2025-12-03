import numpy as np


def value_to_verilog_string(
    x,
    bit_width: int = 32,
    scale_bits: int = 0,
    format: str = 'd',
) -> str:
    value = x
    if isinstance(value, list):
        value = np.array(value)
        for i in range(value.ndim):
            value = np.flip(value, axis=i)

    if isinstance(value, np.ndarray):
        value = np.vectorize(number_to_verilog_string)(
            value,
            bit_width,
            scale_bits,
            format,
        ).tolist()
        value = (
            str(value)
            .replace('"', '')
            .replace('[', '{ ')
            .replace(']', ' }')
        )
    else:
        value = number_to_verilog_string(value, bit_width, scale_bits, format)

    return value


def number_to_verilog_string(
    x,
    bit_width: int = 32,
    scale_bits: int = 0,
    format: str = 'd',
) -> str:
    value = int(np.round(x * (1 << scale_bits)))
    is_negative = value < 0
    value = abs(value)

    value_str = ''
    if format.lower() in ('d', 'dec', 'decimal'):
        format = 'd'
        value_str = f'{value:d}'
    elif format.lower() in ('h', 'hex', 'hexadecimal'):
        format = 'h'
        value_str = f'{value:X}'
    elif format.lower() in ('b', 'bin', 'binary'):
        format = 'b'
        value_str = f'{value:b}'
    else:
        raise ValueError(f'Unrecognised format specifier: {format}')

    prefix = '-' if is_negative else ''
    value_str = f'{prefix}{bit_width}\'{format}{value_str}'
    return value_str
