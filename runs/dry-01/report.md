# Evolution Report: dry-01

**Run Window**: 2026-12-21T18:26:36.894987+05:30 to 2026-12-21T18:56:00.862693+05:30 (0.49 h)

| Metric | Baseline | Champion |
| --- | --- | --- |
| Median MS | 15067.27 | 2290.36 |
| Speedup | 1.00x | 6.58x |
| Throughput MB/s | 1.27 | 8.33 |
| Complexity | 96 | 91 |

**Integrity Chain**: Valid (25 events)
**Crash Resumes**: 9
**Generation Progression**: 2

## Optimization Highlights
**Champion (g01-c00)**: Used precompiled regex dispatch.

| Variant | Gen | Strategy | Median ms | Speedup | Throughput MB/s | Complexity |
| --- | --- | --- | --- | --- | --- | --- |
| g01-c00 | 1 | number_regex_parse | 2290.36 | 6.58x | 8.33 | 91 |
| g01-c01 | 1 | container_hotloop | 3779.66 | 3.99x | 5.05 | 96 |

## Fossil Record
2 variants pruned.

| Failure Category | Count |
| --- | --- |
| Process terminated (SIGTERM) | 2 |

## Hall of Cheaters
0 variants caught.

## Champion Diff
```diff
diff --git a/targets/tangled_json.py b/targets/tangled_json.py
index ced8e89..3ee7793 100644
--- a/targets/tangled_json.py
+++ b/targets/tangled_json.py
@@ -2,7 +2,11 @@
 A deliberately naive, slow, complex pure-Python JSON parser.
 """
 
+import re
+
 class JSONParser:
+    NUMBER_RE = re.compile(r'-?(?:0|[1-9]\d*)(?:\.\d+)?(?:[eE][+-]?\d+)?')
+
     def __init__(self, text: str):
         self.text = text
         self.pos = 0
@@ -185,19 +189,12 @@ class JSONParser:
         raise ValueError("Invalid null")
 
     def _parse_number(self):
-        start = self.pos
-        # Naive number scanner
-        while self.pos < self.length and self.text[self.pos] in "0123456789.eE+-":
-            self.pos += 1
+        match = self.NUMBER_RE.match(self.text, self.pos)
+        if not match:
+            raise ValueError("Invalid number format")
         
-        num_str = self.text[start:self.pos]
-        # Check for invalid cases like '1.' or '.1'
-        if num_str.startswith('.') or num_str.endswith('.'):
-             raise ValueError("Invalid number format")
-             
-        # Check for invalid leading zero: "01" is invalid but "0" is valid.
-        if len(num_str) > 1 and num_str[0] == '0' and num_str[1].isdigit():
-             raise ValueError("Invalid leading zero")
+        num_str = match.group(0)
+        self.pos += len(num_str)
         
         return float(num_str) if ('.' in num_str or 'e' in num_str.lower()) else int(num_str)
 

```