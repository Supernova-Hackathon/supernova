"""English number words (task B1.2). `four fifty` = 450 is handled by the pair rule in __init__."""

WORDS: dict[int, tuple[str, ...]] = {
    1: ("one",), 2: ("two",), 3: ("three",), 4: ("four",), 5: ("five",),
    6: ("six",), 7: ("seven",), 8: ("eight",), 9: ("nine",), 10: ("ten",),
    11: ("eleven",), 12: ("twelve",), 13: ("thirteen",), 14: ("fourteen",), 15: ("fifteen",),
    16: ("sixteen",), 17: ("seventeen",), 18: ("eighteen",), 19: ("nineteen",),
    20: ("twenty",), 30: ("thirty",), 40: ("forty", "fourty"), 50: ("fifty",),
    60: ("sixty",), 70: ("seventy",), 80: ("eighty",), 90: ("ninety",),
}

TENS = frozenset({20, 30, 40, 50, 60, 70, 80, 90})

MULTIPLIERS: dict[str, int] = {
    "hundred": 100,
    "thousand": 1000,
    "lakh": 100000, "lakhs": 100000, "lac": 100000,
}

PREFIXES: dict[str, int] = {}

FRACTIONS: dict[str, int] = {}
