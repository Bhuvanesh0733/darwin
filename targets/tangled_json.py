import re

# Optimized number regex for JSON numbers: optional minus, int part (0 or non-zero followed by digits), optional frac, optional exp
_NUMBER_RE = re.compile(r'-?(?:0|[1-9]\d*)(?:\.\d+)?(?:[eE][-+]?\d+)?')

class JSONParser:
    def __init__(self, text: str):
        self.text = text
        self.pos = 0
        self.length = len(text)

    def parse(self):
        self._skip_whitespace()
        if self.pos >= self.length:
            raise ValueError("Empty JSON")
        
        result = self._parse_value()
        
        self._skip_whitespace()
        if self.pos < self.length:
            # Trailing content is allowed if it's just whitespace, 
            # but we should raise if there's actual data.
            # Spec usually expects one value.
            # But let's check what json.loads does.
            # json.loads('{} {}') raises JSONDecodeError
            raise ValueError("Trailing garbage")
            
        return result

    def _skip_whitespace(self):
        while self.pos < self.length and self.text[self.pos] in " \t\n\r":
            self.pos += 1

    def _parse_value(self):
        if self.pos >= self.length:
            raise ValueError("Unexpected end of input")
            
        ch = self.text[self.pos]
        
        if ch == '{':
            return self._parse_object()
        elif ch == '[':
            return self._parse_array()
        elif ch == '"':
            return self._parse_string()
        elif ch == 't':
            return self._parse_true()
        elif ch == 'f':
            return self._parse_false()
        elif ch == 'n':
            return self._parse_null()
        elif ch == '-' or ('0' <= ch <= '9'):
            return self._parse_number()
        else:
            raise ValueError(f"Unexpected character: {ch}")

    def _parse_object(self):
        self.pos += 1 # skip '{'
        self._skip_whitespace()
        
        if self.pos < self.length and self.text[self.pos] == '}':
            self.pos += 1
            return {}
            
        obj = {}
        while True:
            self._skip_whitespace()
            if self.pos >= self.length or self.text[self.pos] != '"':
                raise ValueError("Expected string key")
            
            key = self._parse_string()
            
            self._skip_whitespace()
            if self.pos >= self.length or self.text[self.pos] != ':':
                raise ValueError("Expected colon")
            self.pos += 1
            
            self._skip_whitespace()
            value = self._parse_value()
            obj[key] = value
            
            self._skip_whitespace()
            if self.pos < self.length and self.text[self.pos] == ',':
                self.pos += 1
            elif self.pos < self.length and self.text[self.pos] == '}':
                self.pos += 1
                return obj
            else:
                raise ValueError("Expected ',' or '}'")

    def _parse_array(self):
        self.pos += 1 # skip '['
        self._skip_whitespace()
        
        if self.pos < self.length and self.text[self.pos] == ']':
            self.pos += 1
            return []
            
        arr = []
        while True:
            self._skip_whitespace()
            value = self._parse_value()
            arr.append(value)
            
            self._skip_whitespace()
            if self.pos < self.length and self.text[self.pos] == ',':
                self.pos += 1
            elif self.pos < self.length and self.text[self.pos] == ']':
                self.pos += 1
                return arr
            else:
                raise ValueError("Expected ',' or ']'")

    def _parse_string(self):
        self.pos += 1 # skip opening "
        result = ""
        while self.pos < self.length:
            ch = self.text[self.pos]
            if ch == '"':
                self.pos += 1
                return result
            elif ch == '\\':
                self.pos += 1
                if self.pos >= self.length:
                    raise ValueError("Invalid escape")
                esc = self.text[self.pos]
                if esc == '"': result += '"'
                elif esc == '\\': result += '\\'
                elif esc == '/': result += '/'
                elif esc == 'b': result += '\b'
                elif esc == 'f': result += '\f'
                elif esc == 'n': result += '\n'
                elif esc == 'r': result += '\r'
                elif esc == 't': result += '\t'
                elif esc == 'u':
                    self.pos += 1
                    # Parse 4 hex digits
                    hex_val = self.text[self.pos:self.pos+4]
                    if len(hex_val) < 4:
                        raise ValueError("Invalid unicode escape")
                    # Naive conversion
                    val = int(hex_val, 16)
                    
                    # Handle surrogate pairs
                    if 0xD800 <= val <= 0xDBFF:
                        self.pos += 4
                        if self.pos + 5 < self.length and self.text[self.pos:self.pos+2] == '\\u':
                            self.pos += 2
                            low_val = int(self.text[self.pos:self.pos+4], 16)
                            if 0xDC00 <= low_val <= 0xDFFF:
                                val = 0x10000 + (val - 0xD800) * 0x400 + (low_val - 0xDC00)
                                result += chr(val)
                                self.pos += 3
                            else:
                                raise ValueError("Invalid low surrogate")
                        else:
                             result += chr(val)
                             self.pos -= 1
                    else:
                        result += chr(val)
                        self.pos += 3
                else:
                    raise ValueError(f"Invalid escape \\{esc}")
                self.pos += 1
            else:
                result += ch
                self.pos += 1
        raise ValueError("Unterminated string")

    def _parse_true(self):
        if self.text[self.pos:self.pos+4] == 'true':
            self.pos += 4
            return True
        raise ValueError("Invalid boolean")

    def _parse_false(self):
        if self.text[self.pos:self.pos+5] == 'false':
            self.pos += 5
            return False
        raise ValueError("Invalid boolean")

    def _parse_null(self):
        if self.text[self.pos:self.pos+4] == 'null':
            self.pos += 4
            return None
        raise ValueError("Invalid null")

    def _parse_number(self):
        match = _NUMBER_RE.match(self.text, self.pos)
        if not match:
            raise ValueError("Invalid number format")
        num_str = match.group(0)
        self.pos += len(num_str)
        
        # Check for invalid cases like '1.' or '.1'
        if num_str.startswith('.') or num_str.endswith('.'):
             raise ValueError("Invalid number format")
             
        # Check for invalid leading zero: "01" is invalid but "0" is valid.
        if len(num_str) > 1 and num_str[0] == '0' and num_str[1].isdigit():
             raise ValueError("Invalid leading zero")
        
        return float(num_str) if ('.' in num_str or 'e' in num_str.lower()) else int(num_str)

def loads(text: str) -> object:
    if not isinstance(text, str):
        raise TypeError("Expected string")
    parser = JSONParser(text)
    return parser.parse()
