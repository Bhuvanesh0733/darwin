# Evolution Report: night-02

**Run Window**: 2026-12-21T21:15:36.056613+05:30 to 2026-12-22T05:11:10.277976+05:30 (7.93 h)

| Metric | Baseline | Champion |
| --- | --- | --- |
| Median MS | 15067.27 | 2206.18 |
| Speedup | 1.00x | 6.83x |
| Throughput MB/s | 1.27 | 8.65 |
| Complexity | 96 | 95 |

**Integrity Chain**: Valid (117 events)
**Crash Resumes**: 7
**Generation Progression**: 34

## Optimization Highlights
**Champion (g01-c00)**: Used precompiled regex dispatch.

| Variant | Gen | Strategy | Median ms | Speedup | Throughput MB/s | Complexity |
| --- | --- | --- | --- | --- | --- | --- |
| g01-c00 | 1 | number_regex_parse | 2206.18 | 6.83x | 8.65 | 95 |
| g07-c00 | 7 | number_regex_parse | 3659.99 | 4.12x | 5.21 | 99 |
| g05-c00 | 5 | escape_lookup_chunks | 3836.82 | 3.93x | 4.97 | 96 |
| g03-c00 | 3 | escape_lookup_chunks | 3881.81 | 3.88x | 4.91 | 96 |
| g03-c01 | 3 | whitespace_regex | 5225.91 | 2.88x | 3.65 | 96 |
| g06-c01 | 6 | dispatch_table | 4201.72 | 3.59x | 4.54 | 99 |
| g02-c01 | 2 | flat_decomposition | 3962.41 | 3.80x | 4.81 | 103 |
| g07-c01 | 7 | number_regex_parse | 4465.72 | 3.37x | 4.27 | 96 |

## Fossil Record
47 variants pruned.

| Failure Category | Count |
| --- | --- |
| DNS / network outage | 46 |
| Process terminated (SIGTERM) | 1 |

## Hall of Cheaters
0 variants caught.

## Champion Diff
```diff
diff --git a/targets/tangled_json.py b/targets/tangled_json.py
index ced8e89..da80d37 100644
--- a/targets/tangled_json.py
+++ b/targets/tangled_json.py
@@ -1,6 +1,7 @@
-"""
-A deliberately naive, slow, complex pure-Python JSON parser.
-"""
+import re
+
+# Optimized number regex for JSON numbers: optional minus, int part (0 or non-zero followed by digits), optional frac, optional exp
+_NUMBER_RE = re.compile(r'-?(?:0|[1-9]\d*)(?:\.\d+)?(?:[eE][-+]?\d+)?')
 
 class JSONParser:
     def __init__(self, text: str):
@@ -185,12 +186,12 @@ class JSONParser:
         raise ValueError("Invalid null")
 
     def _parse_number(self):
-        start = self.pos
-        # Naive number scanner
-        while self.pos < self.length and self.text[self.pos] in "0123456789.eE+-":
-            self.pos += 1
+        match = _NUMBER_RE.match(self.text, self.pos)
+        if not match:
+            raise ValueError("Invalid number format")
+        num_str = match.group(0)
+        self.pos += len(num_str)
         
-        num_str = self.text[start:self.pos]
         # Check for invalid cases like '1.' or '.1'
         if num_str.startswith('.') or num_str.endswith('.'):
              raise ValueError("Invalid number format")

```