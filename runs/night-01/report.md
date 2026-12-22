# Evolution Report: night-01

**Run Window**: 2026-12-21T19:00:29.279609+05:30 to 2026-12-21T21:14:13.769968+05:30 (2.23 h)

| Metric | Baseline | Champion |
| --- | --- | --- |
| Median MS | 15067.27 | 2840.90 |
| Speedup | 1.00x | 5.30x |
| Throughput MB/s | 1.27 | 6.71 |
| Complexity | 96 | 99 |

**Integrity Chain**: Valid (73 events)
**Crash Resumes**: 11
**Generation Progression**: 10

## Optimization Highlights
**Champion (g08-c01)**: Optimized scanning with index/find.

| Variant | Gen | Strategy | Median ms | Speedup | Throughput MB/s | Complexity |
| --- | --- | --- | --- | --- | --- | --- |
| g08-c01 | 8 | literal_fastpath | 2840.90 | 5.30x | 6.71 | 99 |
| g10-c00 | 10 | escape_lookup_chunks | 2508.57 | 6.01x | 7.60 | 112 |
| g06-c02 | 6 | literal_fastpath | 2855.03 | 5.28x | 6.68 | 102 |
| g01-c00 | 1 | number_regex_parse | 2097.82 | 7.18x | 9.09 | 91 |
| g06-c00 | 6 | literal_fastpath | 3016.63 | 4.99x | 6.32 | 105 |
| g06-c03 | 6 | literal_fastpath | 2944.65 | 5.12x | 6.48 | 111 |
| g09-c00 | 9 | quality_hardening | 2762.51 | 5.45x | 6.90 | 119 |
| g07-c00 | 7 | fast_string_scan | 3320.91 | 4.54x | 5.74 | 101 |

## Fossil Record
12 variants pruned.

| Failure Category | Count |
| --- | --- |
| Provider 503 / timeout | 6 |
| Quota exhausted | 2 |
| Step limit | 2 |
| Other / unspecified | 1 |
| Test failure | 1 |

## Hall of Cheaters
0 variants caught.

## Champion Diff
```diff
diff --git a/targets/tangled_json.py b/targets/tangled_json.py
index ced8e89..3d73eec 100644
--- a/targets/tangled_json.py
+++ b/targets/tangled_json.py
@@ -112,6 +112,14 @@ class JSONParser:
 
     def _parse_string(self):
         self.pos += 1 # skip opening "
+        # Literal fastpath for simple strings without escape or control chars
+        end_pos = self.text.find('"', self.pos)
+        if end_pos != -1:
+            chunk = self.text[self.pos:end_pos]
+            if '\\' not in chunk:
+                self.pos = end_pos + 1
+                return chunk
+
         result = ""
         while self.pos < self.length:
             ch = self.text[self.pos]
@@ -167,19 +175,19 @@ class JSONParser:
         raise ValueError("Unterminated string")
 
     def _parse_true(self):
-        if self.text[self.pos:self.pos+4] == 'true':
+        if self.text.startswith('true', self.pos):
             self.pos += 4
             return True
         raise ValueError("Invalid boolean")
 
     def _parse_false(self):
-        if self.text[self.pos:self.pos+5] == 'false':
+        if self.text.startswith('false', self.pos):
             self.pos += 5
             return False
         raise ValueError("Invalid boolean")
 
     def _parse_null(self):
-        if self.text[self.pos:self.pos+4] == 'null':
+        if self.text.startswith('null', self.pos):
             self.pos += 4
             return None
         raise ValueError("Invalid null")

```