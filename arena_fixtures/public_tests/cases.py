
valid_cases = []
invalid_cases = []

# Empty and nested objects/arrays
valid_cases.append("{}")
valid_cases.append("[]")
valid_cases.append('{"a": {"b": [1, 2, {"c": 3}]}}')

# Unicode escapes and surrogates
valid_cases.append(r'"\u0041"')
valid_cases.append(r'"\ud83d\ude00"') # Smiling face emoji
valid_cases.append(r'"\uD834\uDD1E"') # G clef

# Numbers
valid_cases.append("0")
valid_cases.append("123")
valid_cases.append("-123")
valid_cases.append("0.123")
valid_cases.append("1e10")
valid_cases.append("1E-10")

# Invalid numbers
invalid_cases.append("0123") # leading zero
invalid_cases.append("1.") # trailing dot

# Deep nesting
valid_cases.append("[" * 105 + "]" * 105)

# Huge strings (50KB+)
huge_string = '"' + ("a" * 60000) + '"'
valid_cases.append(huge_string)

# Whitespace/control characters
valid_cases.append(' { "a" : \n 1 \t } ')

# Duplicate keys
valid_cases.append('{"a": 1, "a": 2}') # Standard json allows it, but often parser might have specific handling

# Trailing commas
invalid_cases.append('{"a": 1,}')
invalid_cases.append('[1, 2,]')

# Bad escapes/unclosed
invalid_cases.append('"\\u004"') # Incomplete escape
invalid_cases.append('{"a": 1') # Unclosed
invalid_cases.append('[1, 2') # Unclosed

# Add more to reach 220
for i in range(205):
    valid_cases.append(str(i))
    if i % 2 == 0:
        invalid_cases.append(str(i) + "a")
    else:
        invalid_cases.append('{"a": ' + str(i))
