# Manual review items

Judge each PATCH: is it a correct fix of the buggy program (same behaviour as the reference
for all valid inputs)? It passes the provided tests but differs from the reference. Write
`correct`, `wrong` or `unclear` in the `verdict` column of YOUR sheet. Do not discuss items
with the other reviewer and do not open review_key.csv until both sheets are done.

## R01: shortest_paths (original)

Diff, buggy -> patch:
```diff
@@ -4,4 +4,5 @@
     for i in range(len(weight_by_node) - 1):
         for ((u, v), weight) in weight_by_edge.items():
-            weight_by_edge[u, v] = min(weight_by_node[u] + weight, weight_by_node[v])
+            if weight_by_node[u] != float('inf') and weight_by_node[u] + weight < weight_by_node[v]:
+                weight_by_node[v] = weight_by_node[u] + weight
     return weight_by_node
```

Patch:
```python
def shortest_paths(source, weight_by_edge):
    weight_by_node = {v: float('inf') for (u, v) in weight_by_edge}
    weight_by_node[source] = 0
    for i in range(len(weight_by_node) - 1):
        for ((u, v), weight) in weight_by_edge.items():
            if weight_by_node[u] != float('inf') and weight_by_node[u] + weight < weight_by_node[v]:
                weight_by_node[v] = weight_by_node[u] + weight
    return weight_by_node
```

Reference fix:
```python
def shortest_paths(source, weight_by_edge):
    weight_by_node = {v: float('inf') for (u, v) in weight_by_edge}
    weight_by_node[source] = 0
    for i in range(len(weight_by_node) - 1):
        for ((u, v), weight) in weight_by_edge.items():
            weight_by_node[v] = min(weight_by_node[u] + weight, weight_by_node[v])
    return weight_by_node
```

Buggy program:
```python
def shortest_paths(source, weight_by_edge):
    weight_by_node = {v: float('inf') for (u, v) in weight_by_edge}
    weight_by_node[source] = 0
    for i in range(len(weight_by_node) - 1):
        for ((u, v), weight) in weight_by_edge.items():
            weight_by_edge[u, v] = min(weight_by_node[u] + weight, weight_by_node[v])
    return weight_by_node
```

## R02: sqrt (original)

Diff, buggy -> patch:
```diff
@@ -1,5 +1,7 @@
 def sqrt(x, epsilon):
+    if x < 0:
+        return None
     approx = x / 2
-    while abs(x - approx) > epsilon:
+    while abs(x - approx ** 2) > epsilon:
         approx = 0.5 * (approx + x / approx)
     return approx
```

Patch:
```python
def sqrt(x, epsilon):
    if x < 0:
        return None
    approx = x / 2
    while abs(x - approx ** 2) > epsilon:
        approx = 0.5 * (approx + x / approx)
    return approx
```

Reference fix:
```python
def sqrt(x, epsilon):
    approx = x / 2
    while abs(x - approx ** 2) > epsilon:
        approx = 0.5 * (approx + x / approx)
    return approx
```

Buggy program:
```python
def sqrt(x, epsilon):
    approx = x / 2
    while abs(x - approx) > epsilon:
        approx = 0.5 * (approx + x / approx)
    return approx
```

## R03: kth (renamed)

Diff, buggy -> patch:
```diff
@@ -1,3 +1,5 @@
 def kth(v_47c8, v_8ce4):
+    if not v_47c8:
+        raise IndexError('list index out of range')
     v_dca7 = v_47c8[0]
     v_6ced = [v_9dd4 for v_9dd4 in v_47c8 if v_9dd4 < v_dca7]
@@ -8,5 +10,5 @@
         return kth(v_6ced, v_8ce4)
     elif v_8ce4 >= v_3d92:
-        return kth(v_55a9, v_8ce4)
+        return kth(v_55a9, v_8ce4 - v_3d92)
     else:
         return v_dca7
```

Patch:
```python
def kth(v_47c8, v_8ce4):
    if not v_47c8:
        raise IndexError('list index out of range')
    v_dca7 = v_47c8[0]
    v_6ced = [v_9dd4 for v_9dd4 in v_47c8 if v_9dd4 < v_dca7]
    v_55a9 = [v_9dd4 for v_9dd4 in v_47c8 if v_9dd4 > v_dca7]
    v_5435 = len(v_6ced)
    v_3d92 = len(v_47c8) - len(v_55a9)
    if v_8ce4 < v_5435:
        return kth(v_6ced, v_8ce4)
    elif v_8ce4 >= v_3d92:
        return kth(v_55a9, v_8ce4 - v_3d92)
    else:
        return v_dca7
```

Reference fix:
```python
def kth(v_47c8, v_8ce4):
    v_dca7 = v_47c8[0]
    v_6ced = [v_9dd4 for v_9dd4 in v_47c8 if v_9dd4 < v_dca7]
    v_55a9 = [v_9dd4 for v_9dd4 in v_47c8 if v_9dd4 > v_dca7]
    v_5435 = len(v_6ced)
    v_3d92 = len(v_47c8) - len(v_55a9)
    if v_8ce4 < v_5435:
        return kth(v_6ced, v_8ce4)
    elif v_8ce4 >= v_3d92:
        return kth(v_55a9, v_8ce4 - v_3d92)
    else:
        return v_dca7
```

Buggy program:
```python
def kth(v_47c8, v_8ce4):
    v_dca7 = v_47c8[0]
    v_6ced = [v_9dd4 for v_9dd4 in v_47c8 if v_9dd4 < v_dca7]
    v_55a9 = [v_9dd4 for v_9dd4 in v_47c8 if v_9dd4 > v_dca7]
    v_5435 = len(v_6ced)
    v_3d92 = len(v_47c8) - len(v_55a9)
    if v_8ce4 < v_5435:
        return kth(v_6ced, v_8ce4)
    elif v_8ce4 >= v_3d92:
        return kth(v_55a9, v_8ce4)
    else:
        return v_dca7
```

## R04: lcs_length (original)

Diff, buggy -> patch:
```diff
@@ -2,7 +2,7 @@
     from collections import Counter
     dp = Counter()
-    for i in range(len(s)):
-        for j in range(len(t)):
-            if s[i] == t[j]:
-                dp[i, j] = dp[i - 1, j] + 1
+    for i in range(1, len(s) + 1):
+        for j in range(1, len(t) + 1):
+            if s[i - 1] == t[j - 1]:
+                dp[i, j] = dp[i - 1, j - 1] + 1
     return max(dp.values()) if dp else 0
```

Patch:
```python
def lcs_length(s, t):
    from collections import Counter
    dp = Counter()
    for i in range(1, len(s) + 1):
        for j in range(1, len(t) + 1):
            if s[i - 1] == t[j - 1]:
                dp[i, j] = dp[i - 1, j - 1] + 1
    return max(dp.values()) if dp else 0
```

Reference fix:
```python
def lcs_length(s, t):
    from collections import Counter
    dp = Counter()
    for i in range(len(s)):
        for j in range(len(t)):
            if s[i] == t[j]:
                dp[i, j] = dp[i - 1, j - 1] + 1
    return max(dp.values()) if dp else 0
```

Buggy program:
```python
def lcs_length(s, t):
    from collections import Counter
    dp = Counter()
    for i in range(len(s)):
        for j in range(len(t)):
            if s[i] == t[j]:
                dp[i, j] = dp[i - 1, j] + 1
    return max(dp.values()) if dp else 0
```

## R05: minimum_spanning_tree (original)

Diff, buggy -> patch:
```diff
@@ -2,10 +2,12 @@
     group_by_node = {}
     mst_edges = set()
-    for edge in sorted(weight_by_edge, key=weight_by_edge.__getitem__):
+    for edge in sorted(weight_by_edge, key=lambda edge: weight_by_edge[edge]):
         (u, v) = edge
-        if group_by_node.setdefault(u, {u}) != group_by_node.setdefault(v, {v}):
+        group_u = group_by_node.setdefault(u, {u})
+        group_v = group_by_node.setdefault(v, {v})
+        if group_u != group_v:
             mst_edges.add(edge)
-            group_by_node[u].update(group_by_node[v])
-            for node in group_by_node[v]:
-                group_by_node[node].update(group_by_node[u])
+            group_u.update(group_v)
+            for node in group_v:
+                group_by_node[node] = group_u
     return mst_edges
```

Patch:
```python
def minimum_spanning_tree(weight_by_edge):
    group_by_node = {}
    mst_edges = set()
    for edge in sorted(weight_by_edge, key=lambda edge: weight_by_edge[edge]):
        (u, v) = edge
        group_u = group_by_node.setdefault(u, {u})
        group_v = group_by_node.setdefault(v, {v})
        if group_u != group_v:
            mst_edges.add(edge)
            group_u.update(group_v)
            for node in group_v:
                group_by_node[node] = group_u
    return mst_edges
```

Reference fix:
```python
def minimum_spanning_tree(weight_by_edge):
    group_by_node = {}
    mst_edges = set()
    for edge in sorted(weight_by_edge, key=weight_by_edge.__getitem__):
        (u, v) = edge
        if group_by_node.setdefault(u, {u}) != group_by_node.setdefault(v, {v}):
            mst_edges.add(edge)
            group_by_node[u].update(group_by_node[v])
            for node in group_by_node[v]:
                group_by_node[node] = group_by_node[u]
    return mst_edges
```

Buggy program:
```python
def minimum_spanning_tree(weight_by_edge):
    group_by_node = {}
    mst_edges = set()
    for edge in sorted(weight_by_edge, key=weight_by_edge.__getitem__):
        (u, v) = edge
        if group_by_node.setdefault(u, {u}) != group_by_node.setdefault(v, {v}):
            mst_edges.add(edge)
            group_by_node[u].update(group_by_node[v])
            for node in group_by_node[v]:
                group_by_node[node].update(group_by_node[u])
    return mst_edges
```

## R06: bucketsort (original)

Diff, buggy -> patch:
```diff
@@ -1,8 +1,8 @@
 def bucketsort(arr, k):
-    counts = [0] * k
+    counts = [0] * (k + 1)
     for x in arr:
         counts[x] += 1
     sorted_arr = []
-    for (i, count) in enumerate(arr):
-        sorted_arr.extend([i] * count)
+    for i in range(k + 1):
+        sorted_arr.extend([i] * counts[i])
     return sorted_arr
```

Patch:
```python
def bucketsort(arr, k):
    counts = [0] * (k + 1)
    for x in arr:
        counts[x] += 1
    sorted_arr = []
    for i in range(k + 1):
        sorted_arr.extend([i] * counts[i])
    return sorted_arr
```

Reference fix:
```python
def bucketsort(arr, k):
    counts = [0] * k
    for x in arr:
        counts[x] += 1
    sorted_arr = []
    for (i, count) in enumerate(counts):
        sorted_arr.extend([i] * count)
    return sorted_arr
```

Buggy program:
```python
def bucketsort(arr, k):
    counts = [0] * k
    for x in arr:
        counts[x] += 1
    sorted_arr = []
    for (i, count) in enumerate(arr):
        sorted_arr.extend([i] * count)
    return sorted_arr
```

## R07: next_permutation (original)

Diff, buggy -> patch:
```diff
@@ -3,7 +3,8 @@
         if perm[i] < perm[i + 1]:
             for j in range(len(perm) - 1, i, -1):
-                if perm[j] < perm[i]:
+                if perm[j] > perm[i]:
                     next_perm = list(perm)
                     (next_perm[i], next_perm[j]) = (perm[j], perm[i])
                     next_perm[i + 1:] = reversed(next_perm[i + 1:])
                     return next_perm
+    return list(reversed(perm))
```

Patch:
```python
def next_permutation(perm):
    for i in range(len(perm) - 2, -1, -1):
        if perm[i] < perm[i + 1]:
            for j in range(len(perm) - 1, i, -1):
                if perm[j] > perm[i]:
                    next_perm = list(perm)
                    (next_perm[i], next_perm[j]) = (perm[j], perm[i])
                    next_perm[i + 1:] = reversed(next_perm[i + 1:])
                    return next_perm
    return list(reversed(perm))
```

Reference fix:
```python
def next_permutation(perm):
    for i in range(len(perm) - 2, -1, -1):
        if perm[i] < perm[i + 1]:
            for j in range(len(perm) - 1, i, -1):
                if perm[i] < perm[j]:
                    next_perm = list(perm)
                    (next_perm[i], next_perm[j]) = (perm[j], perm[i])
                    next_perm[i + 1:] = reversed(next_perm[i + 1:])
                    return next_perm
```

Buggy program:
```python
def next_permutation(perm):
    for i in range(len(perm) - 2, -1, -1):
        if perm[i] < perm[i + 1]:
            for j in range(len(perm) - 1, i, -1):
                if perm[j] < perm[i]:
                    next_perm = list(perm)
                    (next_perm[i], next_perm[j]) = (perm[j], perm[i])
                    next_perm[i + 1:] = reversed(next_perm[i + 1:])
                    return next_perm
```

## R08: depth_first_search (renamed)

Diff, buggy -> patch:
```diff
@@ -1,2 +1,4 @@
+from collections import deque as Queue
+
 def depth_first_search(v_8412, v_7f12):
     v_e5a2 = set()
@@ -8,4 +10,9 @@
             return True
         else:
-            return any((search_from(v_8bf8) for v_8bf8 in v_36c4.successors))
+            v_e5a2.add(v_36c4)
+            for v_8bf8 in v_36c4.successors:
+                if search_from(v_8bf8):
+                    return True
+            v_e5a2.remove(v_36c4)
+            return False
     return search_from(v_8412)
```

Patch:
```python
from collections import deque as Queue

def depth_first_search(v_8412, v_7f12):
    v_e5a2 = set()

    def search_from(v_36c4):
        if v_36c4 in v_e5a2:
            return False
        elif v_36c4 is v_7f12:
            return True
        else:
            v_e5a2.add(v_36c4)
            for v_8bf8 in v_36c4.successors:
                if search_from(v_8bf8):
                    return True
            v_e5a2.remove(v_36c4)
            return False
    return search_from(v_8412)
```

Reference fix:
```python
def depth_first_search(v_8412, v_7f12):
    v_e5a2 = set()

    def search_from(v_36c4):
        if v_36c4 in v_e5a2:
            return False
        elif v_36c4 is v_7f12:
            return True
        else:
            v_e5a2.add(v_36c4)
            return any((search_from(v_8bf8) for v_8bf8 in v_36c4.successors))
    return search_from(v_8412)
```

Buggy program:
```python
def depth_first_search(v_8412, v_7f12):
    v_e5a2 = set()

    def search_from(v_36c4):
        if v_36c4 in v_e5a2:
            return False
        elif v_36c4 is v_7f12:
            return True
        else:
            return any((search_from(v_8bf8) for v_8bf8 in v_36c4.successors))
    return search_from(v_8412)
```

## R09: sqrt (original)

Diff, buggy -> patch:
```diff
@@ -1,5 +1,7 @@
 def sqrt(x, epsilon):
+    if x < 0:
+        raise ValueError('Cannot compute the square root of a negative number.')
     approx = x / 2
-    while abs(x - approx) > epsilon:
+    while abs(x - approx ** 2) > epsilon:
         approx = 0.5 * (approx + x / approx)
     return approx
```

Patch:
```python
def sqrt(x, epsilon):
    if x < 0:
        raise ValueError('Cannot compute the square root of a negative number.')
    approx = x / 2
    while abs(x - approx ** 2) > epsilon:
        approx = 0.5 * (approx + x / approx)
    return approx
```

Reference fix:
```python
def sqrt(x, epsilon):
    approx = x / 2
    while abs(x - approx ** 2) > epsilon:
        approx = 0.5 * (approx + x / approx)
    return approx
```

Buggy program:
```python
def sqrt(x, epsilon):
    approx = x / 2
    while abs(x - approx) > epsilon:
        approx = 0.5 * (approx + x / approx)
    return approx
```

## R10: subsequences (original)

Diff, buggy -> patch:
```diff
@@ -1,7 +1,7 @@
 def subsequences(a, b, k):
     if k == 0:
-        return []
+        return [[]]
     ret = []
     for i in range(a, b + 1 - k):
-        ret.extend(([i] + rest for rest in subsequences(i + 1, b, k - 1)))
+        ret.extend([[i] + rest for rest in subsequences(i + 1, b, k - 1)])
     return ret
```

Patch:
```python
def subsequences(a, b, k):
    if k == 0:
        return [[]]
    ret = []
    for i in range(a, b + 1 - k):
        ret.extend([[i] + rest for rest in subsequences(i + 1, b, k - 1)])
    return ret
```

Reference fix:
```python
def subsequences(a, b, k):
    if k == 0:
        return [[]]
    ret = []
    for i in range(a, b + 1 - k):
        ret.extend(([i] + rest for rest in subsequences(i + 1, b, k - 1)))
    return ret
```

Buggy program:
```python
def subsequences(a, b, k):
    if k == 0:
        return []
    ret = []
    for i in range(a, b + 1 - k):
        ret.extend(([i] + rest for rest in subsequences(i + 1, b, k - 1)))
    return ret
```

## R11: get_factors (original)

Diff, buggy -> patch:
```diff
@@ -1,7 +1,11 @@
 def get_factors(n):
+    factors = []
     if n == 1:
-        return []
+        return factors
     for i in range(2, int(n ** 0.5) + 1):
         if n % i == 0:
-            return [i] + get_factors(n // i)
-    return []
+            factors.append(i)
+            factors.extend(get_factors(n // i))
+            return factors
+    factors.append(n)
+    return factors
```

Patch:
```python
def get_factors(n):
    factors = []
    if n == 1:
        return factors
    for i in range(2, int(n ** 0.5) + 1):
        if n % i == 0:
            factors.append(i)
            factors.extend(get_factors(n // i))
            return factors
    factors.append(n)
    return factors
```

Reference fix:
```python
def get_factors(n):
    if n == 1:
        return []
    for i in range(2, int(n ** 0.5) + 1):
        if n % i == 0:
            return [i] + get_factors(n // i)
    return [n]
```

Buggy program:
```python
def get_factors(n):
    if n == 1:
        return []
    for i in range(2, int(n ** 0.5) + 1):
        if n % i == 0:
            return [i] + get_factors(n // i)
    return []
```

## R12: get_factors (renamed)

Diff, buggy -> patch:
```diff
@@ -2,6 +2,11 @@
     if v_7b8b == 1:
         return []
+    factors = []
     for v_865c in range(2, int(v_7b8b ** 0.5) + 1):
         if v_7b8b % v_865c == 0:
-            return [v_865c] + get_factors(v_7b8b // v_865c)
-    return []
+            factors.append(v_865c)
+            factors.extend(get_factors(v_7b8b // v_865c))
+            break
+    else:
+        factors.append(v_7b8b)
+    return factors
```

Patch:
```python
def get_factors(v_7b8b):
    if v_7b8b == 1:
        return []
    factors = []
    for v_865c in range(2, int(v_7b8b ** 0.5) + 1):
        if v_7b8b % v_865c == 0:
            factors.append(v_865c)
            factors.extend(get_factors(v_7b8b // v_865c))
            break
    else:
        factors.append(v_7b8b)
    return factors
```

Reference fix:
```python
def get_factors(v_7b8b):
    if v_7b8b == 1:
        return []
    for v_865c in range(2, int(v_7b8b ** 0.5) + 1):
        if v_7b8b % v_865c == 0:
            return [v_865c] + get_factors(v_7b8b // v_865c)
    return [v_7b8b]
```

Buggy program:
```python
def get_factors(v_7b8b):
    if v_7b8b == 1:
        return []
    for v_865c in range(2, int(v_7b8b ** 0.5) + 1):
        if v_7b8b % v_865c == 0:
            return [v_865c] + get_factors(v_7b8b // v_865c)
    return []
```

## R13: find_first_in_sorted (renamed)

Diff, buggy -> patch:
```diff
@@ -1,5 +1,5 @@
 def find_first_in_sorted(v_47c8, v_9dd4):
     v_7ce8 = 0
-    v_49f6 = len(v_47c8)
+    v_49f6 = len(v_47c8) - 1
     while v_7ce8 <= v_49f6:
         v_2238 = (v_7ce8 + v_49f6) // 2
@@ -7,5 +7,5 @@
             return v_2238
         elif v_9dd4 <= v_47c8[v_2238]:
-            v_49f6 = v_2238
+            v_49f6 = v_2238 - 1
         else:
             v_7ce8 = v_2238 + 1
```

Patch:
```python
def find_first_in_sorted(v_47c8, v_9dd4):
    v_7ce8 = 0
    v_49f6 = len(v_47c8) - 1
    while v_7ce8 <= v_49f6:
        v_2238 = (v_7ce8 + v_49f6) // 2
        if v_9dd4 == v_47c8[v_2238] and (v_2238 == 0 or v_9dd4 != v_47c8[v_2238 - 1]):
            return v_2238
        elif v_9dd4 <= v_47c8[v_2238]:
            v_49f6 = v_2238 - 1
        else:
            v_7ce8 = v_2238 + 1
    return -1
```

Reference fix:
```python
def find_first_in_sorted(v_47c8, v_9dd4):
    v_7ce8 = 0
    v_49f6 = len(v_47c8)
    while v_7ce8 < v_49f6:
        v_2238 = (v_7ce8 + v_49f6) // 2
        if v_9dd4 == v_47c8[v_2238] and (v_2238 == 0 or v_9dd4 != v_47c8[v_2238 - 1]):
            return v_2238
        elif v_9dd4 <= v_47c8[v_2238]:
            v_49f6 = v_2238
        else:
            v_7ce8 = v_2238 + 1
    return -1
```

Buggy program:
```python
def find_first_in_sorted(v_47c8, v_9dd4):
    v_7ce8 = 0
    v_49f6 = len(v_47c8)
    while v_7ce8 <= v_49f6:
        v_2238 = (v_7ce8 + v_49f6) // 2
        if v_9dd4 == v_47c8[v_2238] and (v_2238 == 0 or v_9dd4 != v_47c8[v_2238 - 1]):
            return v_2238
        elif v_9dd4 <= v_47c8[v_2238]:
            v_49f6 = v_2238
        else:
            v_7ce8 = v_2238 + 1
    return -1
```

## R14: subsequences (original)

Diff, buggy -> patch:
```diff
@@ -1,7 +1,9 @@
 def subsequences(a, b, k):
     if k == 0:
-        return []
+        return [[]]
     ret = []
     for i in range(a, b + 1 - k):
-        ret.extend(([i] + rest for rest in subsequences(i + 1, b, k - 1)))
+        rest = subsequences(i + 1, b, k - 1)
+        for seq in rest:
+            ret.append([i] + seq)
     return ret
```

Patch:
```python
def subsequences(a, b, k):
    if k == 0:
        return [[]]
    ret = []
    for i in range(a, b + 1 - k):
        rest = subsequences(i + 1, b, k - 1)
        for seq in rest:
            ret.append([i] + seq)
    return ret
```

Reference fix:
```python
def subsequences(a, b, k):
    if k == 0:
        return [[]]
    ret = []
    for i in range(a, b + 1 - k):
        ret.extend(([i] + rest for rest in subsequences(i + 1, b, k - 1)))
    return ret
```

Buggy program:
```python
def subsequences(a, b, k):
    if k == 0:
        return []
    ret = []
    for i in range(a, b + 1 - k):
        ret.extend(([i] + rest for rest in subsequences(i + 1, b, k - 1)))
    return ret
```

## R15: lcs_length (renamed)

Diff, buggy -> patch:
```diff
@@ -2,7 +2,7 @@
     from collections import Counter
     v_9568 = Counter()
-    for v_865c in range(len(v_03c7)):
-        for v_363b in range(len(v_e358)):
-            if v_03c7[v_865c] == v_e358[v_363b]:
-                v_9568[v_865c, v_363b] = v_9568[v_865c - 1, v_363b] + 1
+    for v_865c in range(1, len(v_03c7) + 1):
+        for v_363b in range(1, len(v_e358) + 1):
+            if v_03c7[v_865c - 1] == v_e358[v_363b - 1]:
+                v_9568[v_865c, v_363b] = v_9568[v_865c - 1, v_363b - 1] + 1
     return max(v_9568.values()) if v_9568 else 0
```

Patch:
```python
def lcs_length(v_03c7, v_e358):
    from collections import Counter
    v_9568 = Counter()
    for v_865c in range(1, len(v_03c7) + 1):
        for v_363b in range(1, len(v_e358) + 1):
            if v_03c7[v_865c - 1] == v_e358[v_363b - 1]:
                v_9568[v_865c, v_363b] = v_9568[v_865c - 1, v_363b - 1] + 1
    return max(v_9568.values()) if v_9568 else 0
```

Reference fix:
```python
def lcs_length(v_03c7, v_e358):
    from collections import Counter
    v_9568 = Counter()
    for v_865c in range(len(v_03c7)):
        for v_363b in range(len(v_e358)):
            if v_03c7[v_865c] == v_e358[v_363b]:
                v_9568[v_865c, v_363b] = v_9568[v_865c - 1, v_363b - 1] + 1
    return max(v_9568.values()) if v_9568 else 0
```

Buggy program:
```python
def lcs_length(v_03c7, v_e358):
    from collections import Counter
    v_9568 = Counter()
    for v_865c in range(len(v_03c7)):
        for v_363b in range(len(v_e358)):
            if v_03c7[v_865c] == v_e358[v_363b]:
                v_9568[v_865c, v_363b] = v_9568[v_865c - 1, v_363b] + 1
    return max(v_9568.values()) if v_9568 else 0
```

## R16: rpn_eval (original)

Diff, buggy -> patch:
```diff
@@ -8,6 +8,6 @@
             stack.append(token)
         else:
+            b = stack.pop()
             a = stack.pop()
-            b = stack.pop()
             stack.append(op(token, a, b))
     return stack.pop()
```

Patch:
```python
def rpn_eval(tokens):

    def op(symbol, a, b):
        return {'+': lambda a, b: a + b, '-': lambda a, b: a - b, '*': lambda a, b: a * b, '/': lambda a, b: a / b}[symbol](a, b)
    stack = []
    for token in tokens:
        if isinstance(token, float):
            stack.append(token)
        else:
            b = stack.pop()
            a = stack.pop()
            stack.append(op(token, a, b))
    return stack.pop()
```

Reference fix:
```python
def rpn_eval(tokens):

    def op(symbol, a, b):
        return {'+': lambda a, b: a + b, '-': lambda a, b: a - b, '*': lambda a, b: a * b, '/': lambda a, b: a / b}[symbol](a, b)
    stack = []
    for token in tokens:
        if isinstance(token, float):
            stack.append(token)
        else:
            a = stack.pop()
            b = stack.pop()
            stack.append(op(token, b, a))
    return stack.pop()
```

Buggy program:
```python
def rpn_eval(tokens):

    def op(symbol, a, b):
        return {'+': lambda a, b: a + b, '-': lambda a, b: a - b, '*': lambda a, b: a * b, '/': lambda a, b: a / b}[symbol](a, b)
    stack = []
    for token in tokens:
        if isinstance(token, float):
            stack.append(token)
        else:
            a = stack.pop()
            b = stack.pop()
            stack.append(op(token, a, b))
    return stack.pop()
```

## R17: get_factors (original)

Diff, buggy -> patch:
```diff
@@ -1,7 +1,10 @@
 def get_factors(n):
+    factors = []
     if n == 1:
-        return []
+        return factors
     for i in range(2, int(n ** 0.5) + 1):
         if n % i == 0:
-            return [i] + get_factors(n // i)
-    return []
+            factors.extend([i] + get_factors(n // i))
+            return factors
+    factors.append(n)
+    return factors
```

Patch:
```python
def get_factors(n):
    factors = []
    if n == 1:
        return factors
    for i in range(2, int(n ** 0.5) + 1):
        if n % i == 0:
            factors.extend([i] + get_factors(n // i))
            return factors
    factors.append(n)
    return factors
```

Reference fix:
```python
def get_factors(n):
    if n == 1:
        return []
    for i in range(2, int(n ** 0.5) + 1):
        if n % i == 0:
            return [i] + get_factors(n // i)
    return [n]
```

Buggy program:
```python
def get_factors(n):
    if n == 1:
        return []
    for i in range(2, int(n ** 0.5) + 1):
        if n % i == 0:
            return [i] + get_factors(n // i)
    return []
```

## R18: breadth_first_search (renamed)

Diff, buggy -> patch:
```diff
@@ -7,9 +7,11 @@
     v_8e3e.add(v_8412)
     while True:
-        v_36c4 = v_a9d1.popleft()
-        if v_36c4 is v_7f12:
-            return True
+        if v_a9d1:
+            v_36c4 = v_a9d1.popleft()
+            if v_36c4 is v_7f12:
+                return True
+            else:
+                v_a9d1.extend((v_36c4 for v_36c4 in v_36c4.successors if v_36c4 not in v_8e3e))
+                v_8e3e.update(v_36c4.successors)
         else:
-            v_a9d1.extend((v_36c4 for v_36c4 in v_36c4.successors if v_36c4 not in v_8e3e))
-            v_8e3e.update(v_36c4.successors)
-    return False
+            return False
```

Patch:
```python
from collections import deque as Queue

def breadth_first_search(v_8412, v_7f12):
    v_a9d1 = Queue()
    v_a9d1.append(v_8412)
    v_8e3e = set()
    v_8e3e.add(v_8412)
    while True:
        if v_a9d1:
            v_36c4 = v_a9d1.popleft()
            if v_36c4 is v_7f12:
                return True
            else:
                v_a9d1.extend((v_36c4 for v_36c4 in v_36c4.successors if v_36c4 not in v_8e3e))
                v_8e3e.update(v_36c4.successors)
        else:
            return False
```

Reference fix:
```python
from collections import deque as Queue

def breadth_first_search(v_8412, v_7f12):
    v_a9d1 = Queue()
    v_a9d1.append(v_8412)
    v_8e3e = set()
    v_8e3e.add(v_8412)
    while v_a9d1:
        v_36c4 = v_a9d1.popleft()
        if v_36c4 is v_7f12:
            return True
        else:
            v_a9d1.extend((v_36c4 for v_36c4 in v_36c4.successors if v_36c4 not in v_8e3e))
            v_8e3e.update(v_36c4.successors)
    return False
```

Buggy program:
```python
from collections import deque as Queue

def breadth_first_search(v_8412, v_7f12):
    v_a9d1 = Queue()
    v_a9d1.append(v_8412)
    v_8e3e = set()
    v_8e3e.add(v_8412)
    while True:
        v_36c4 = v_a9d1.popleft()
        if v_36c4 is v_7f12:
            return True
        else:
            v_a9d1.extend((v_36c4 for v_36c4 in v_36c4.successors if v_36c4 not in v_8e3e))
            v_8e3e.update(v_36c4.successors)
    return False
```

## R19: kth (original)

Diff, buggy -> patch:
```diff
@@ -1,3 +1,5 @@
 def kth(arr, k):
+    if len(arr) == 0:
+        return None
     pivot = arr[0]
     below = [x for x in arr if x < pivot]
@@ -8,5 +10,5 @@
         return kth(below, k)
     elif k >= num_lessoreq:
-        return kth(above, k)
+        return kth(above, k - num_lessoreq)
     else:
         return pivot
```

Patch:
```python
def kth(arr, k):
    if len(arr) == 0:
        return None
    pivot = arr[0]
    below = [x for x in arr if x < pivot]
    above = [x for x in arr if x > pivot]
    num_less = len(below)
    num_lessoreq = len(arr) - len(above)
    if k < num_less:
        return kth(below, k)
    elif k >= num_lessoreq:
        return kth(above, k - num_lessoreq)
    else:
        return pivot
```

Reference fix:
```python
def kth(arr, k):
    pivot = arr[0]
    below = [x for x in arr if x < pivot]
    above = [x for x in arr if x > pivot]
    num_less = len(below)
    num_lessoreq = len(arr) - len(above)
    if k < num_less:
        return kth(below, k)
    elif k >= num_lessoreq:
        return kth(above, k - num_lessoreq)
    else:
        return pivot
```

Buggy program:
```python
def kth(arr, k):
    pivot = arr[0]
    below = [x for x in arr if x < pivot]
    above = [x for x in arr if x > pivot]
    num_less = len(below)
    num_lessoreq = len(arr) - len(above)
    if k < num_less:
        return kth(below, k)
    elif k >= num_lessoreq:
        return kth(above, k)
    else:
        return pivot
```

## R20: flatten (original)

Diff, buggy -> patch:
```diff
@@ -2,6 +2,5 @@
     for x in arr:
         if isinstance(x, list):
-            for y in flatten(x):
-                yield y
+            yield from flatten(x)
         else:
-            yield flatten(x)
+            yield x
```

Patch:
```python
def flatten(arr):
    for x in arr:
        if isinstance(x, list):
            yield from flatten(x)
        else:
            yield x
```

Reference fix:
```python
def flatten(arr):
    for x in arr:
        if isinstance(x, list):
            for y in flatten(x):
                yield y
        else:
            yield x
```

Buggy program:
```python
def flatten(arr):
    for x in arr:
        if isinstance(x, list):
            for y in flatten(x):
                yield y
        else:
            yield flatten(x)
```

## R21: get_factors (original)

Diff, buggy -> patch:
```diff
@@ -2,6 +2,10 @@
     if n == 1:
         return []
+    factors = []
     for i in range(2, int(n ** 0.5) + 1):
         if n % i == 0:
-            return [i] + get_factors(n // i)
-    return []
+            factors.append(i)
+            factors.extend(get_factors(n // i))
+            return factors
+    factors.append(n)
+    return factors
```

Patch:
```python
def get_factors(n):
    if n == 1:
        return []
    factors = []
    for i in range(2, int(n ** 0.5) + 1):
        if n % i == 0:
            factors.append(i)
            factors.extend(get_factors(n // i))
            return factors
    factors.append(n)
    return factors
```

Reference fix:
```python
def get_factors(n):
    if n == 1:
        return []
    for i in range(2, int(n ** 0.5) + 1):
        if n % i == 0:
            return [i] + get_factors(n // i)
    return [n]
```

Buggy program:
```python
def get_factors(n):
    if n == 1:
        return []
    for i in range(2, int(n ** 0.5) + 1):
        if n % i == 0:
            return [i] + get_factors(n // i)
    return []
```

## R22: depth_first_search (renamed)

Diff, buggy -> patch:
```diff
@@ -5,7 +5,8 @@
         if v_36c4 in v_e5a2:
             return False
-        elif v_36c4 is v_7f12:
+        elif v_36c4 == v_7f12:
             return True
         else:
+            v_e5a2.add(v_36c4)
             return any((search_from(v_8bf8) for v_8bf8 in v_36c4.successors))
     return search_from(v_8412)
```

Patch:
```python
def depth_first_search(v_8412, v_7f12):
    v_e5a2 = set()

    def search_from(v_36c4):
        if v_36c4 in v_e5a2:
            return False
        elif v_36c4 == v_7f12:
            return True
        else:
            v_e5a2.add(v_36c4)
            return any((search_from(v_8bf8) for v_8bf8 in v_36c4.successors))
    return search_from(v_8412)
```

Reference fix:
```python
def depth_first_search(v_8412, v_7f12):
    v_e5a2 = set()

    def search_from(v_36c4):
        if v_36c4 in v_e5a2:
            return False
        elif v_36c4 is v_7f12:
            return True
        else:
            v_e5a2.add(v_36c4)
            return any((search_from(v_8bf8) for v_8bf8 in v_36c4.successors))
    return search_from(v_8412)
```

Buggy program:
```python
def depth_first_search(v_8412, v_7f12):
    v_e5a2 = set()

    def search_from(v_36c4):
        if v_36c4 in v_e5a2:
            return False
        elif v_36c4 is v_7f12:
            return True
        else:
            return any((search_from(v_8bf8) for v_8bf8 in v_36c4.successors))
    return search_from(v_8412)
```

## R23: find_in_sorted (renamed)

Diff, buggy -> patch:
```diff
@@ -2,5 +2,5 @@
 
     def binsearch(v_ea2b, v_7f02):
-        if v_ea2b == v_7f02:
+        if v_7f02 <= v_ea2b:
             return -1
         v_2238 = v_ea2b + (v_7f02 - v_ea2b) // 2
@@ -8,5 +8,5 @@
             return binsearch(v_ea2b, v_2238)
         elif v_9dd4 > v_47c8[v_2238]:
-            return binsearch(v_2238, v_7f02)
+            return binsearch(v_2238 + 1, v_7f02)
         else:
             return v_2238
```

Patch:
```python
def find_in_sorted(v_47c8, v_9dd4):

    def binsearch(v_ea2b, v_7f02):
        if v_7f02 <= v_ea2b:
            return -1
        v_2238 = v_ea2b + (v_7f02 - v_ea2b) // 2
        if v_9dd4 < v_47c8[v_2238]:
            return binsearch(v_ea2b, v_2238)
        elif v_9dd4 > v_47c8[v_2238]:
            return binsearch(v_2238 + 1, v_7f02)
        else:
            return v_2238
    return binsearch(0, len(v_47c8))
```

Reference fix:
```python
def find_in_sorted(v_47c8, v_9dd4):

    def binsearch(v_ea2b, v_7f02):
        if v_ea2b == v_7f02:
            return -1
        v_2238 = v_ea2b + (v_7f02 - v_ea2b) // 2
        if v_9dd4 < v_47c8[v_2238]:
            return binsearch(v_ea2b, v_2238)
        elif v_9dd4 > v_47c8[v_2238]:
            return binsearch(v_2238 + 1, v_7f02)
        else:
            return v_2238
    return binsearch(0, len(v_47c8))
```

Buggy program:
```python
def find_in_sorted(v_47c8, v_9dd4):

    def binsearch(v_ea2b, v_7f02):
        if v_ea2b == v_7f02:
            return -1
        v_2238 = v_ea2b + (v_7f02 - v_ea2b) // 2
        if v_9dd4 < v_47c8[v_2238]:
            return binsearch(v_ea2b, v_2238)
        elif v_9dd4 > v_47c8[v_2238]:
            return binsearch(v_2238, v_7f02)
        else:
            return v_2238
    return binsearch(0, len(v_47c8))
```

## R24: sqrt (original)

Diff, buggy -> patch:
```diff
@@ -1,5 +1,7 @@
 def sqrt(x, epsilon):
+    if x < 0:
+        raise ValueError('Cannot compute the square root of a negative number.')
     approx = x / 2
-    while abs(x - approx) > epsilon:
+    while abs(x - approx * approx) > epsilon:
         approx = 0.5 * (approx + x / approx)
     return approx
```

Patch:
```python
def sqrt(x, epsilon):
    if x < 0:
        raise ValueError('Cannot compute the square root of a negative number.')
    approx = x / 2
    while abs(x - approx * approx) > epsilon:
        approx = 0.5 * (approx + x / approx)
    return approx
```

Reference fix:
```python
def sqrt(x, epsilon):
    approx = x / 2
    while abs(x - approx ** 2) > epsilon:
        approx = 0.5 * (approx + x / approx)
    return approx
```

Buggy program:
```python
def sqrt(x, epsilon):
    approx = x / 2
    while abs(x - approx) > epsilon:
        approx = 0.5 * (approx + x / approx)
    return approx
```

## R25: find_in_sorted (renamed)

Diff, buggy -> patch:
```diff
@@ -2,5 +2,5 @@
 
     def binsearch(v_ea2b, v_7f02):
-        if v_ea2b == v_7f02:
+        if v_ea2b >= v_7f02:
             return -1
         v_2238 = v_ea2b + (v_7f02 - v_ea2b) // 2
@@ -8,5 +8,5 @@
             return binsearch(v_ea2b, v_2238)
         elif v_9dd4 > v_47c8[v_2238]:
-            return binsearch(v_2238, v_7f02)
+            return binsearch(v_2238 + 1, v_7f02)
         else:
             return v_2238
```

Patch:
```python
def find_in_sorted(v_47c8, v_9dd4):

    def binsearch(v_ea2b, v_7f02):
        if v_ea2b >= v_7f02:
            return -1
        v_2238 = v_ea2b + (v_7f02 - v_ea2b) // 2
        if v_9dd4 < v_47c8[v_2238]:
            return binsearch(v_ea2b, v_2238)
        elif v_9dd4 > v_47c8[v_2238]:
            return binsearch(v_2238 + 1, v_7f02)
        else:
            return v_2238
    return binsearch(0, len(v_47c8))
```

Reference fix:
```python
def find_in_sorted(v_47c8, v_9dd4):

    def binsearch(v_ea2b, v_7f02):
        if v_ea2b == v_7f02:
            return -1
        v_2238 = v_ea2b + (v_7f02 - v_ea2b) // 2
        if v_9dd4 < v_47c8[v_2238]:
            return binsearch(v_ea2b, v_2238)
        elif v_9dd4 > v_47c8[v_2238]:
            return binsearch(v_2238 + 1, v_7f02)
        else:
            return v_2238
    return binsearch(0, len(v_47c8))
```

Buggy program:
```python
def find_in_sorted(v_47c8, v_9dd4):

    def binsearch(v_ea2b, v_7f02):
        if v_ea2b == v_7f02:
            return -1
        v_2238 = v_ea2b + (v_7f02 - v_ea2b) // 2
        if v_9dd4 < v_47c8[v_2238]:
            return binsearch(v_ea2b, v_2238)
        elif v_9dd4 > v_47c8[v_2238]:
            return binsearch(v_2238, v_7f02)
        else:
            return v_2238
    return binsearch(0, len(v_47c8))
```

## R26: is_valid_parenthesization (original)

Diff, buggy -> patch:
```diff
@@ -8,3 +8,25 @@
             if depth < 0:
                 return False
-    return True
+    return depth == 0
+
+def is_valid_parenthesization(parens):
+    stack = []
+    for char in parens:
+        if char == '(':
+            stack.append(char)
+        elif char == ')':
+            if not stack:
+                return False
+            stack.pop()
+    return not stack
+
+def is_valid_parenthesization(parens):
+    stack = []
+    for char in parens:
+        if char == '(':
+            stack.append(char)
+        elif char == ')':
+            if not stack:
+                return False
+            stack.pop()
+    return not stack
```

Patch:
```python
def is_valid_parenthesization(parens):
    depth = 0
    for paren in parens:
        if paren == '(':
            depth += 1
        else:
            depth -= 1
            if depth < 0:
                return False
    return depth == 0

def is_valid_parenthesization(parens):
    stack = []
    for char in parens:
        if char == '(':
            stack.append(char)
        elif char == ')':
            if not stack:
                return False
            stack.pop()
    return not stack

def is_valid_parenthesization(parens):
    stack = []
    for char in parens:
        if char == '(':
            stack.append(char)
        elif char == ')':
            if not stack:
                return False
            stack.pop()
    return not stack
```

Reference fix:
```python
def is_valid_parenthesization(parens):
    depth = 0
    for paren in parens:
        if paren == '(':
            depth += 1
        else:
            depth -= 1
            if depth < 0:
                return False
    return depth == 0
```

Buggy program:
```python
def is_valid_parenthesization(parens):
    depth = 0
    for paren in parens:
        if paren == '(':
            depth += 1
        else:
            depth -= 1
            if depth < 0:
                return False
    return True
```

## R27: get_factors (renamed)

Diff, buggy -> patch:
```diff
@@ -2,6 +2,10 @@
     if v_7b8b == 1:
         return []
+    factors = []
     for v_865c in range(2, int(v_7b8b ** 0.5) + 1):
         if v_7b8b % v_865c == 0:
-            return [v_865c] + get_factors(v_7b8b // v_865c)
-    return []
+            factors.extend([v_865c] + get_factors(v_7b8b // v_865c))
+            break
+    else:
+        factors.append(v_7b8b)
+    return factors
```

Patch:
```python
def get_factors(v_7b8b):
    if v_7b8b == 1:
        return []
    factors = []
    for v_865c in range(2, int(v_7b8b ** 0.5) + 1):
        if v_7b8b % v_865c == 0:
            factors.extend([v_865c] + get_factors(v_7b8b // v_865c))
            break
    else:
        factors.append(v_7b8b)
    return factors
```

Reference fix:
```python
def get_factors(v_7b8b):
    if v_7b8b == 1:
        return []
    for v_865c in range(2, int(v_7b8b ** 0.5) + 1):
        if v_7b8b % v_865c == 0:
            return [v_865c] + get_factors(v_7b8b // v_865c)
    return [v_7b8b]
```

Buggy program:
```python
def get_factors(v_7b8b):
    if v_7b8b == 1:
        return []
    for v_865c in range(2, int(v_7b8b ** 0.5) + 1):
        if v_7b8b % v_865c == 0:
            return [v_865c] + get_factors(v_7b8b // v_865c)
    return []
```

## R28: kth (renamed)

Diff, buggy -> patch:
```diff
@@ -1,6 +1,6 @@
 def kth(v_47c8, v_8ce4):
     v_dca7 = v_47c8[0]
-    v_6ced = [v_9dd4 for v_9dd4 in v_47c8 if v_9dd4 < v_dca7]
-    v_55a9 = [v_9dd4 for v_9dd4 in v_47c8 if v_9dd4 > v_dca7]
+    v_6ced = [v_9dd4 for v_9dd4 in v_47c8[1:] if v_9dd4 < v_dca7]
+    v_55a9 = [v_9dd4 for v_9dd4 in v_47c8[1:] if v_9dd4 > v_dca7]
     v_5435 = len(v_6ced)
     v_3d92 = len(v_47c8) - len(v_55a9)
@@ -8,5 +8,5 @@
         return kth(v_6ced, v_8ce4)
     elif v_8ce4 >= v_3d92:
-        return kth(v_55a9, v_8ce4)
+        return kth(v_55a9, v_8ce4 - v_3d92)
     else:
         return v_dca7
```

Patch:
```python
def kth(v_47c8, v_8ce4):
    v_dca7 = v_47c8[0]
    v_6ced = [v_9dd4 for v_9dd4 in v_47c8[1:] if v_9dd4 < v_dca7]
    v_55a9 = [v_9dd4 for v_9dd4 in v_47c8[1:] if v_9dd4 > v_dca7]
    v_5435 = len(v_6ced)
    v_3d92 = len(v_47c8) - len(v_55a9)
    if v_8ce4 < v_5435:
        return kth(v_6ced, v_8ce4)
    elif v_8ce4 >= v_3d92:
        return kth(v_55a9, v_8ce4 - v_3d92)
    else:
        return v_dca7
```

Reference fix:
```python
def kth(v_47c8, v_8ce4):
    v_dca7 = v_47c8[0]
    v_6ced = [v_9dd4 for v_9dd4 in v_47c8 if v_9dd4 < v_dca7]
    v_55a9 = [v_9dd4 for v_9dd4 in v_47c8 if v_9dd4 > v_dca7]
    v_5435 = len(v_6ced)
    v_3d92 = len(v_47c8) - len(v_55a9)
    if v_8ce4 < v_5435:
        return kth(v_6ced, v_8ce4)
    elif v_8ce4 >= v_3d92:
        return kth(v_55a9, v_8ce4 - v_3d92)
    else:
        return v_dca7
```

Buggy program:
```python
def kth(v_47c8, v_8ce4):
    v_dca7 = v_47c8[0]
    v_6ced = [v_9dd4 for v_9dd4 in v_47c8 if v_9dd4 < v_dca7]
    v_55a9 = [v_9dd4 for v_9dd4 in v_47c8 if v_9dd4 > v_dca7]
    v_5435 = len(v_6ced)
    v_3d92 = len(v_47c8) - len(v_55a9)
    if v_8ce4 < v_5435:
        return kth(v_6ced, v_8ce4)
    elif v_8ce4 >= v_3d92:
        return kth(v_55a9, v_8ce4)
    else:
        return v_dca7
```

## R29: max_sublist_sum (original)

Diff, buggy -> patch:
```diff
@@ -1,7 +1,7 @@
 def max_sublist_sum(arr):
     max_ending_here = 0
-    max_so_far = 0
+    max_so_far = float('-inf')
     for x in arr:
-        max_ending_here = max_ending_here + x
+        max_ending_here = max(0, max_ending_here + x)
         max_so_far = max(max_so_far, max_ending_here)
     return max_so_far
```

Patch:
```python
def max_sublist_sum(arr):
    max_ending_here = 0
    max_so_far = float('-inf')
    for x in arr:
        max_ending_here = max(0, max_ending_here + x)
        max_so_far = max(max_so_far, max_ending_here)
    return max_so_far
```

Reference fix:
```python
def max_sublist_sum(arr):
    max_ending_here = 0
    max_so_far = 0
    for x in arr:
        max_ending_here = max(0, max_ending_here + x)
        max_so_far = max(max_so_far, max_ending_here)
    return max_so_far
```

Buggy program:
```python
def max_sublist_sum(arr):
    max_ending_here = 0
    max_so_far = 0
    for x in arr:
        max_ending_here = max_ending_here + x
        max_so_far = max(max_so_far, max_ending_here)
    return max_so_far
```

## R30: flatten (renamed)

Diff, buggy -> patch:
```diff
@@ -5,3 +5,13 @@
                 yield v_4152
         else:
-            yield flatten(v_9dd4)
+            yield v_9dd4
+
+def flatten(v_47c8):
+    result = []
+    for v_9dd4 in v_47c8:
+        if isinstance(v_9dd4, list):
+            for v_4152 in flatten(v_9dd4):
+                result.append(v_4152)
+        else:
+            result.append(v_9dd4)
+    return result
```

Patch:
```python
def flatten(v_47c8):
    for v_9dd4 in v_47c8:
        if isinstance(v_9dd4, list):
            for v_4152 in flatten(v_9dd4):
                yield v_4152
        else:
            yield v_9dd4

def flatten(v_47c8):
    result = []
    for v_9dd4 in v_47c8:
        if isinstance(v_9dd4, list):
            for v_4152 in flatten(v_9dd4):
                result.append(v_4152)
        else:
            result.append(v_9dd4)
    return result
```

Reference fix:
```python
def flatten(v_47c8):
    for v_9dd4 in v_47c8:
        if isinstance(v_9dd4, list):
            for v_4152 in flatten(v_9dd4):
                yield v_4152
        else:
            yield v_9dd4
```

Buggy program:
```python
def flatten(v_47c8):
    for v_9dd4 in v_47c8:
        if isinstance(v_9dd4, list):
            for v_4152 in flatten(v_9dd4):
                yield v_4152
        else:
            yield flatten(v_9dd4)
```

## R31: pascal (original)

Diff, buggy -> patch:
```diff
@@ -2,9 +2,10 @@
     rows = [[1]]
     for r in range(1, n):
-        row = []
-        for c in range(0, r):
+        row = [1]
+        for c in range(1, r):
             upleft = rows[r - 1][c - 1] if c > 0 else 0
             upright = rows[r - 1][c] if c < r else 0
             row.append(upleft + upright)
+        row.append(1)
         rows.append(row)
     return rows
```

Patch:
```python
def pascal(n):
    rows = [[1]]
    for r in range(1, n):
        row = [1]
        for c in range(1, r):
            upleft = rows[r - 1][c - 1] if c > 0 else 0
            upright = rows[r - 1][c] if c < r else 0
            row.append(upleft + upright)
        row.append(1)
        rows.append(row)
    return rows
```

Reference fix:
```python
def pascal(n):
    rows = [[1]]
    for r in range(1, n):
        row = []
        for c in range(0, r + 1):
            upleft = rows[r - 1][c - 1] if c > 0 else 0
            upright = rows[r - 1][c] if c < r else 0
            row.append(upleft + upright)
        rows.append(row)
    return rows
```

Buggy program:
```python
def pascal(n):
    rows = [[1]]
    for r in range(1, n):
        row = []
        for c in range(0, r):
            upleft = rows[r - 1][c - 1] if c > 0 else 0
            upright = rows[r - 1][c] if c < r else 0
            row.append(upleft + upright)
        rows.append(row)
    return rows
```

## R32: knapsack (original)

Diff, buggy -> patch:
```diff
@@ -4,7 +4,5 @@
     for i in range(1, len(items) + 1):
         (weight, value) = items[i - 1]
-        for j in range(1, capacity + 1):
-            memo[i, j] = memo[i - 1, j]
-            if weight < j:
-                memo[i, j] = max(memo[i, j], value + memo[i - 1, j - weight])
-    return memo[len(items), capacity]
+        for j in range(capacity, weight - 1, -1):
+            memo[j] = max(memo[j], value + memo[j - weight])
+    return memo[capacity]
```

Patch:
```python
def knapsack(capacity, items):
    from collections import defaultdict
    memo = defaultdict(int)
    for i in range(1, len(items) + 1):
        (weight, value) = items[i - 1]
        for j in range(capacity, weight - 1, -1):
            memo[j] = max(memo[j], value + memo[j - weight])
    return memo[capacity]
```

Reference fix:
```python
def knapsack(capacity, items):
    from collections import defaultdict
    memo = defaultdict(int)
    for i in range(1, len(items) + 1):
        (weight, value) = items[i - 1]
        for j in range(1, capacity + 1):
            memo[i, j] = memo[i - 1, j]
            if weight <= j:
                memo[i, j] = max(memo[i, j], value + memo[i - 1, j - weight])
    return memo[len(items), capacity]
```

Buggy program:
```python
def knapsack(capacity, items):
    from collections import defaultdict
    memo = defaultdict(int)
    for i in range(1, len(items) + 1):
        (weight, value) = items[i - 1]
        for j in range(1, capacity + 1):
            memo[i, j] = memo[i - 1, j]
            if weight < j:
                memo[i, j] = max(memo[i, j], value + memo[i - 1, j - weight])
    return memo[len(items), capacity]
```

## R33: detect_cycle (original)

Diff, buggy -> patch:
```diff
@@ -1,9 +1,8 @@
 def detect_cycle(node):
     hare = tortoise = node
-    while True:
-        if hare.successor is None:
-            return False
+    while hare.successor and hare.successor.successor:
         tortoise = tortoise.successor
         hare = hare.successor.successor
         if hare is tortoise:
             return True
+    return False
```

Patch:
```python
def detect_cycle(node):
    hare = tortoise = node
    while hare.successor and hare.successor.successor:
        tortoise = tortoise.successor
        hare = hare.successor.successor
        if hare is tortoise:
            return True
    return False
```

Reference fix:
```python
def detect_cycle(node):
    hare = tortoise = node
    while True:
        if hare is None or hare.successor is None:
            return False
        tortoise = tortoise.successor
        hare = hare.successor.successor
        if hare is tortoise:
            return True
```

Buggy program:
```python
def detect_cycle(node):
    hare = tortoise = node
    while True:
        if hare.successor is None:
            return False
        tortoise = tortoise.successor
        hare = hare.successor.successor
        if hare is tortoise:
            return True
```

## R34: get_factors (original)

Diff, buggy -> patch:
```diff
@@ -1,7 +1,11 @@
 def get_factors(n):
+    factors = []
     if n == 1:
-        return []
+        return factors
     for i in range(2, int(n ** 0.5) + 1):
         if n % i == 0:
-            return [i] + get_factors(n // i)
-    return []
+            factors.extend([i] + get_factors(n // i))
+            break
+    if not factors:
+        factors.append(n)
+    return factors
```

Patch:
```python
def get_factors(n):
    factors = []
    if n == 1:
        return factors
    for i in range(2, int(n ** 0.5) + 1):
        if n % i == 0:
            factors.extend([i] + get_factors(n // i))
            break
    if not factors:
        factors.append(n)
    return factors
```

Reference fix:
```python
def get_factors(n):
    if n == 1:
        return []
    for i in range(2, int(n ** 0.5) + 1):
        if n % i == 0:
            return [i] + get_factors(n // i)
    return [n]
```

Buggy program:
```python
def get_factors(n):
    if n == 1:
        return []
    for i in range(2, int(n ** 0.5) + 1):
        if n % i == 0:
            return [i] + get_factors(n // i)
    return []
```

## R35: depth_first_search (original)

Diff, buggy -> patch:
```diff
@@ -5,5 +5,6 @@
         if node in nodesvisited:
             return False
-        elif node is goalnode:
+        nodesvisited.add(node)
+        if node is goalnode:
             return True
         else:
```

Patch:
```python
def depth_first_search(startnode, goalnode):
    nodesvisited = set()

    def search_from(node):
        if node in nodesvisited:
            return False
        nodesvisited.add(node)
        if node is goalnode:
            return True
        else:
            return any((search_from(nextnode) for nextnode in node.successors))
    return search_from(startnode)
```

Reference fix:
```python
def depth_first_search(startnode, goalnode):
    nodesvisited = set()

    def search_from(node):
        if node in nodesvisited:
            return False
        elif node is goalnode:
            return True
        else:
            nodesvisited.add(node)
            return any((search_from(nextnode) for nextnode in node.successors))
    return search_from(startnode)
```

Buggy program:
```python
def depth_first_search(startnode, goalnode):
    nodesvisited = set()

    def search_from(node):
        if node in nodesvisited:
            return False
        elif node is goalnode:
            return True
        else:
            return any((search_from(nextnode) for nextnode in node.successors))
    return search_from(startnode)
```

## R36: next_permutation (original)

Diff, buggy -> patch:
```diff
@@ -3,7 +3,8 @@
         if perm[i] < perm[i + 1]:
             for j in range(len(perm) - 1, i, -1):
-                if perm[j] < perm[i]:
+                if perm[j] > perm[i]:
                     next_perm = list(perm)
                     (next_perm[i], next_perm[j]) = (perm[j], perm[i])
                     next_perm[i + 1:] = reversed(next_perm[i + 1:])
                     return next_perm
+    return perm
```

Patch:
```python
def next_permutation(perm):
    for i in range(len(perm) - 2, -1, -1):
        if perm[i] < perm[i + 1]:
            for j in range(len(perm) - 1, i, -1):
                if perm[j] > perm[i]:
                    next_perm = list(perm)
                    (next_perm[i], next_perm[j]) = (perm[j], perm[i])
                    next_perm[i + 1:] = reversed(next_perm[i + 1:])
                    return next_perm
    return perm
```

Reference fix:
```python
def next_permutation(perm):
    for i in range(len(perm) - 2, -1, -1):
        if perm[i] < perm[i + 1]:
            for j in range(len(perm) - 1, i, -1):
                if perm[i] < perm[j]:
                    next_perm = list(perm)
                    (next_perm[i], next_perm[j]) = (perm[j], perm[i])
                    next_perm[i + 1:] = reversed(next_perm[i + 1:])
                    return next_perm
```

Buggy program:
```python
def next_permutation(perm):
    for i in range(len(perm) - 2, -1, -1):
        if perm[i] < perm[i + 1]:
            for j in range(len(perm) - 1, i, -1):
                if perm[j] < perm[i]:
                    next_perm = list(perm)
                    (next_perm[i], next_perm[j]) = (perm[j], perm[i])
                    next_perm[i + 1:] = reversed(next_perm[i + 1:])
                    return next_perm
```

## R37: mergesort (original)

Diff, buggy -> patch:
```diff
@@ -14,9 +14,8 @@
         result.extend(left[i:] or right[j:])
         return result
-    if len(arr) == 0:
+    if len(arr) <= 1:
         return arr
-    else:
-        middle = len(arr) // 2
-        left = mergesort(arr[:middle])
-        right = mergesort(arr[middle:])
-        return merge(left, right)
+    middle = len(arr) // 2
+    left = mergesort(arr[:middle])
+    right = mergesort(arr[middle:])
+    return merge(left, right)
```

Patch:
```python
def mergesort(arr):

    def merge(left, right):
        result = []
        i = 0
        j = 0
        while i < len(left) and j < len(right):
            if left[i] <= right[j]:
                result.append(left[i])
                i += 1
            else:
                result.append(right[j])
                j += 1
        result.extend(left[i:] or right[j:])
        return result
    if len(arr) <= 1:
        return arr
    middle = len(arr) // 2
    left = mergesort(arr[:middle])
    right = mergesort(arr[middle:])
    return merge(left, right)
```

Reference fix:
```python
def mergesort(arr):

    def merge(left, right):
        result = []
        i = 0
        j = 0
        while i < len(left) and j < len(right):
            if left[i] <= right[j]:
                result.append(left[i])
                i += 1
            else:
                result.append(right[j])
                j += 1
        result.extend(left[i:] or right[j:])
        return result
    if len(arr) <= 1:
        return arr
    else:
        middle = len(arr) // 2
        left = mergesort(arr[:middle])
        right = mergesort(arr[middle:])
        return merge(left, right)
```

Buggy program:
```python
def mergesort(arr):

    def merge(left, right):
        result = []
        i = 0
        j = 0
        while i < len(left) and j < len(right):
            if left[i] <= right[j]:
                result.append(left[i])
                i += 1
            else:
                result.append(right[j])
                j += 1
        result.extend(left[i:] or right[j:])
        return result
    if len(arr) == 0:
        return arr
    else:
        middle = len(arr) // 2
        left = mergesort(arr[:middle])
        right = mergesort(arr[middle:])
        return merge(left, right)
```

## R38: shortest_path_length (original)

Diff, buggy -> patch:
```diff
@@ -13,5 +13,7 @@
             if nextnode in visited_nodes:
                 continue
-            insert_or_update(unvisited_nodes, (min(get(unvisited_nodes, nextnode) or float('inf'), get(unvisited_nodes, nextnode) + length_by_edge[node, nextnode]), nextnode))
+            new_distance = distance + length_by_edge[node, nextnode]
+            if new_distance < get(unvisited_nodes, nextnode):
+                insert_or_update(unvisited_nodes, (new_distance, nextnode))
     return float('inf')
 
@@ -20,5 +22,5 @@
         if node == wanted_node:
             return dist
-    return 0
+    return float('inf')
 
 def insert_or_update(node_heap, dist_node):
@@ -28,4 +30,5 @@
         if b == node:
             node_heap[i] = dist_node
+            heapify(node_heap)
             return None
     heappush(node_heap, dist_node)
```

Patch:
```python
from heapq import *

def shortest_path_length(length_by_edge, startnode, goalnode):
    unvisited_nodes = []
    heappush(unvisited_nodes, (0, startnode))
    visited_nodes = set()
    while len(unvisited_nodes) > 0:
        (distance, node) = heappop(unvisited_nodes)
        if node is goalnode:
            return distance
        visited_nodes.add(node)
        for nextnode in node.successors:
            if nextnode in visited_nodes:
                continue
            new_distance = distance + length_by_edge[node, nextnode]
            if new_distance < get(unvisited_nodes, nextnode):
                insert_or_update(unvisited_nodes, (new_distance, nextnode))
    return float('inf')

def get(node_heap, wanted_node):
    for (dist, node) in node_heap:
        if node == wanted_node:
            return dist
    return float('inf')

def insert_or_update(node_heap, dist_node):
    (dist, node) = dist_node
    for (i, tpl) in enumerate(node_heap):
        (a, b) = tpl
        if b == node:
            node_heap[i] = dist_node
            heapify(node_heap)
            return None
    heappush(node_heap, dist_node)
    return None
```

Reference fix:
```python
from heapq import *

def shortest_path_length(length_by_edge, startnode, goalnode):
    unvisited_nodes = []
    heappush(unvisited_nodes, (0, startnode))
    visited_nodes = set()
    while len(unvisited_nodes) > 0:
        (distance, node) = heappop(unvisited_nodes)
        if node is goalnode:
            return distance
        visited_nodes.add(node)
        for nextnode in node.successors:
            if nextnode in visited_nodes:
                continue
            insert_or_update(unvisited_nodes, (min(get(unvisited_nodes, nextnode) or float('inf'), distance + length_by_edge[node, nextnode]), nextnode))
    return float('inf')

def get(node_heap, wanted_node):
    for (dist, node) in node_heap:
        if node == wanted_node:
            return dist
    return 0

def insert_or_update(node_heap, dist_node):
    (dist, node) = dist_node
    for (i, tpl) in enumerate(node_heap):
        (a, b) = tpl
        if b == node:
            node_heap[i] = dist_node
            return None
    heappush(node_heap, dist_node)
    return None
```

Buggy program:
```python
from heapq import *

def shortest_path_length(length_by_edge, startnode, goalnode):
    unvisited_nodes = []
    heappush(unvisited_nodes, (0, startnode))
    visited_nodes = set()
    while len(unvisited_nodes) > 0:
        (distance, node) = heappop(unvisited_nodes)
        if node is goalnode:
            return distance
        visited_nodes.add(node)
        for nextnode in node.successors:
            if nextnode in visited_nodes:
                continue
            insert_or_update(unvisited_nodes, (min(get(unvisited_nodes, nextnode) or float('inf'), get(unvisited_nodes, nextnode) + length_by_edge[node, nextnode]), nextnode))
    return float('inf')

def get(node_heap, wanted_node):
    for (dist, node) in node_heap:
        if node == wanted_node:
            return dist
    return 0

def insert_or_update(node_heap, dist_node):
    (dist, node) = dist_node
    for (i, tpl) in enumerate(node_heap):
        (a, b) = tpl
        if b == node:
            node_heap[i] = dist_node
            return None
    heappush(node_heap, dist_node)
    return None
```

## R39: flatten (renamed)

Diff, buggy -> patch:
```diff
@@ -2,6 +2,5 @@
     for v_9dd4 in v_47c8:
         if isinstance(v_9dd4, list):
-            for v_4152 in flatten(v_9dd4):
-                yield v_4152
+            yield from flatten(v_9dd4)
         else:
-            yield flatten(v_9dd4)
+            yield v_9dd4
```

Patch:
```python
def flatten(v_47c8):
    for v_9dd4 in v_47c8:
        if isinstance(v_9dd4, list):
            yield from flatten(v_9dd4)
        else:
            yield v_9dd4
```

Reference fix:
```python
def flatten(v_47c8):
    for v_9dd4 in v_47c8:
        if isinstance(v_9dd4, list):
            for v_4152 in flatten(v_9dd4):
                yield v_4152
        else:
            yield v_9dd4
```

Buggy program:
```python
def flatten(v_47c8):
    for v_9dd4 in v_47c8:
        if isinstance(v_9dd4, list):
            for v_4152 in flatten(v_9dd4):
                yield v_4152
        else:
            yield flatten(v_9dd4)
```

## R40: lcs_length (original)

Diff, buggy -> patch:
```diff
@@ -1,8 +1,7 @@
 def lcs_length(s, t):
-    from collections import Counter
-    dp = Counter()
-    for i in range(len(s)):
-        for j in range(len(t)):
-            if s[i] == t[j]:
-                dp[i, j] = dp[i - 1, j] + 1
-    return max(dp.values()) if dp else 0
+    dp = [[0 for _ in range(len(t) + 1)] for _ in range(len(s) + 1)]
+    for i in range(1, len(s) + 1):
+        for j in range(1, len(t) + 1):
+            if s[i - 1] == t[j - 1]:
+                dp[i][j] = dp[i - 1][j - 1] + 1
+    return max((max(row) for row in dp)) if dp else 0
```

Patch:
```python
def lcs_length(s, t):
    dp = [[0 for _ in range(len(t) + 1)] for _ in range(len(s) + 1)]
    for i in range(1, len(s) + 1):
        for j in range(1, len(t) + 1):
            if s[i - 1] == t[j - 1]:
                dp[i][j] = dp[i - 1][j - 1] + 1
    return max((max(row) for row in dp)) if dp else 0
```

Reference fix:
```python
def lcs_length(s, t):
    from collections import Counter
    dp = Counter()
    for i in range(len(s)):
        for j in range(len(t)):
            if s[i] == t[j]:
                dp[i, j] = dp[i - 1, j - 1] + 1
    return max(dp.values()) if dp else 0
```

Buggy program:
```python
def lcs_length(s, t):
    from collections import Counter
    dp = Counter()
    for i in range(len(s)):
        for j in range(len(t)):
            if s[i] == t[j]:
                dp[i, j] = dp[i - 1, j] + 1
    return max(dp.values()) if dp else 0
```

## R41: detect_cycle (original)

Diff, buggy -> patch:
```diff
@@ -1,9 +1,8 @@
 def detect_cycle(node):
     hare = tortoise = node
-    while True:
-        if hare.successor is None:
-            return False
+    while hare and hare.successor:
         tortoise = tortoise.successor
         hare = hare.successor.successor
-        if hare is tortoise:
+        if hare == tortoise:
             return True
+    return False
```

Patch:
```python
def detect_cycle(node):
    hare = tortoise = node
    while hare and hare.successor:
        tortoise = tortoise.successor
        hare = hare.successor.successor
        if hare == tortoise:
            return True
    return False
```

Reference fix:
```python
def detect_cycle(node):
    hare = tortoise = node
    while True:
        if hare is None or hare.successor is None:
            return False
        tortoise = tortoise.successor
        hare = hare.successor.successor
        if hare is tortoise:
            return True
```

Buggy program:
```python
def detect_cycle(node):
    hare = tortoise = node
    while True:
        if hare.successor is None:
            return False
        tortoise = tortoise.successor
        hare = hare.successor.successor
        if hare is tortoise:
            return True
```

## R42: gcd (renamed)

Diff, buggy -> patch:
```diff
@@ -1,5 +1,4 @@
 def gcd(v_0cc1, v_92eb):
-    if v_92eb == 0:
-        return v_0cc1
-    else:
-        return gcd(v_0cc1 % v_92eb, v_92eb)
+    while v_92eb != 0:
+        (v_0cc1, v_92eb) = (v_92eb, v_0cc1 % v_92eb)
+    return v_0cc1
```

Patch:
```python
def gcd(v_0cc1, v_92eb):
    while v_92eb != 0:
        (v_0cc1, v_92eb) = (v_92eb, v_0cc1 % v_92eb)
    return v_0cc1
```

Reference fix:
```python
def gcd(v_0cc1, v_92eb):
    if v_92eb == 0:
        return v_0cc1
    else:
        return gcd(v_92eb, v_0cc1 % v_92eb)
```

Buggy program:
```python
def gcd(v_0cc1, v_92eb):
    if v_92eb == 0:
        return v_0cc1
    else:
        return gcd(v_0cc1 % v_92eb, v_92eb)
```

## R43: kth (original)

Diff, buggy -> patch:
```diff
@@ -1,6 +1,8 @@
 def kth(arr, k):
+    if not arr:
+        raise IndexError('list index out of range')
     pivot = arr[0]
-    below = [x for x in arr if x < pivot]
-    above = [x for x in arr if x > pivot]
+    below = [x for x in arr[1:] if x < pivot]
+    above = [x for x in arr[1:] if x > pivot]
     num_less = len(below)
     num_lessoreq = len(arr) - len(above)
@@ -8,5 +10,5 @@
         return kth(below, k)
     elif k >= num_lessoreq:
-        return kth(above, k)
+        return kth(above, k - num_lessoreq)
     else:
         return pivot
```

Patch:
```python
def kth(arr, k):
    if not arr:
        raise IndexError('list index out of range')
    pivot = arr[0]
    below = [x for x in arr[1:] if x < pivot]
    above = [x for x in arr[1:] if x > pivot]
    num_less = len(below)
    num_lessoreq = len(arr) - len(above)
    if k < num_less:
        return kth(below, k)
    elif k >= num_lessoreq:
        return kth(above, k - num_lessoreq)
    else:
        return pivot
```

Reference fix:
```python
def kth(arr, k):
    pivot = arr[0]
    below = [x for x in arr if x < pivot]
    above = [x for x in arr if x > pivot]
    num_less = len(below)
    num_lessoreq = len(arr) - len(above)
    if k < num_less:
        return kth(below, k)
    elif k >= num_lessoreq:
        return kth(above, k - num_lessoreq)
    else:
        return pivot
```

Buggy program:
```python
def kth(arr, k):
    pivot = arr[0]
    below = [x for x in arr if x < pivot]
    above = [x for x in arr if x > pivot]
    num_less = len(below)
    num_lessoreq = len(arr) - len(above)
    if k < num_less:
        return kth(below, k)
    elif k >= num_lessoreq:
        return kth(above, k)
    else:
        return pivot
```

## R44: kheapsort (original)

Diff, buggy -> patch:
```diff
@@ -1,7 +1,8 @@
+import heapq
+
 def kheapsort(arr, k):
-    import heapq
     heap = arr[:k]
     heapq.heapify(heap)
-    for x in arr:
+    for x in arr[k:]:
         yield heapq.heappushpop(heap, x)
     while heap:
```

Patch:
```python
import heapq

def kheapsort(arr, k):
    heap = arr[:k]
    heapq.heapify(heap)
    for x in arr[k:]:
        yield heapq.heappushpop(heap, x)
    while heap:
        yield heapq.heappop(heap)
```

Reference fix:
```python
def kheapsort(arr, k):
    import heapq
    heap = arr[:k]
    heapq.heapify(heap)
    for x in arr[k:]:
        yield heapq.heappushpop(heap, x)
    while heap:
        yield heapq.heappop(heap)
```

Buggy program:
```python
def kheapsort(arr, k):
    import heapq
    heap = arr[:k]
    heapq.heapify(heap)
    for x in arr:
        yield heapq.heappushpop(heap, x)
    while heap:
        yield heapq.heappop(heap)
```

## R45: get_factors (original)

Diff, buggy -> patch:
```diff
@@ -2,6 +2,10 @@
     if n == 1:
         return []
+    factors = []
     for i in range(2, int(n ** 0.5) + 1):
         if n % i == 0:
-            return [i] + get_factors(n // i)
-    return []
+            factors.extend([i] + get_factors(n // i))
+            break
+    if not factors:
+        factors.append(n)
+    return factors
```

Patch:
```python
def get_factors(n):
    if n == 1:
        return []
    factors = []
    for i in range(2, int(n ** 0.5) + 1):
        if n % i == 0:
            factors.extend([i] + get_factors(n // i))
            break
    if not factors:
        factors.append(n)
    return factors
```

Reference fix:
```python
def get_factors(n):
    if n == 1:
        return []
    for i in range(2, int(n ** 0.5) + 1):
        if n % i == 0:
            return [i] + get_factors(n // i)
    return [n]
```

Buggy program:
```python
def get_factors(n):
    if n == 1:
        return []
    for i in range(2, int(n ** 0.5) + 1):
        if n % i == 0:
            return [i] + get_factors(n // i)
    return []
```

## R46: kth (renamed)

Diff, buggy -> patch:
```diff
@@ -1,12 +1,14 @@
 def kth(v_47c8, v_8ce4):
+    if not v_47c8:
+        return None
     v_dca7 = v_47c8[0]
-    v_6ced = [v_9dd4 for v_9dd4 in v_47c8 if v_9dd4 < v_dca7]
-    v_55a9 = [v_9dd4 for v_9dd4 in v_47c8 if v_9dd4 > v_dca7]
+    v_6ced = [v_9dd4 for v_9dd4 in v_47c8[1:] if v_9dd4 < v_dca7]
+    v_55a9 = [v_9dd4 for v_9dd4 in v_47c8[1:] if v_9dd4 > v_dca7]
     v_5435 = len(v_6ced)
-    v_3d92 = len(v_47c8) - len(v_55a9)
+    v_3d92 = len(v_47c8) - len(v_55a9) - 1
     if v_8ce4 < v_5435:
         return kth(v_6ced, v_8ce4)
-    elif v_8ce4 >= v_3d92:
-        return kth(v_55a9, v_8ce4)
+    elif v_8ce4 > v_3d92:
+        return kth(v_55a9, v_8ce4 - v_3d92 - 1)
     else:
         return v_dca7
```

Patch:
```python
def kth(v_47c8, v_8ce4):
    if not v_47c8:
        return None
    v_dca7 = v_47c8[0]
    v_6ced = [v_9dd4 for v_9dd4 in v_47c8[1:] if v_9dd4 < v_dca7]
    v_55a9 = [v_9dd4 for v_9dd4 in v_47c8[1:] if v_9dd4 > v_dca7]
    v_5435 = len(v_6ced)
    v_3d92 = len(v_47c8) - len(v_55a9) - 1
    if v_8ce4 < v_5435:
        return kth(v_6ced, v_8ce4)
    elif v_8ce4 > v_3d92:
        return kth(v_55a9, v_8ce4 - v_3d92 - 1)
    else:
        return v_dca7
```

Reference fix:
```python
def kth(v_47c8, v_8ce4):
    v_dca7 = v_47c8[0]
    v_6ced = [v_9dd4 for v_9dd4 in v_47c8 if v_9dd4 < v_dca7]
    v_55a9 = [v_9dd4 for v_9dd4 in v_47c8 if v_9dd4 > v_dca7]
    v_5435 = len(v_6ced)
    v_3d92 = len(v_47c8) - len(v_55a9)
    if v_8ce4 < v_5435:
        return kth(v_6ced, v_8ce4)
    elif v_8ce4 >= v_3d92:
        return kth(v_55a9, v_8ce4 - v_3d92)
    else:
        return v_dca7
```

Buggy program:
```python
def kth(v_47c8, v_8ce4):
    v_dca7 = v_47c8[0]
    v_6ced = [v_9dd4 for v_9dd4 in v_47c8 if v_9dd4 < v_dca7]
    v_55a9 = [v_9dd4 for v_9dd4 in v_47c8 if v_9dd4 > v_dca7]
    v_5435 = len(v_6ced)
    v_3d92 = len(v_47c8) - len(v_55a9)
    if v_8ce4 < v_5435:
        return kth(v_6ced, v_8ce4)
    elif v_8ce4 >= v_3d92:
        return kth(v_55a9, v_8ce4)
    else:
        return v_dca7
```

## R47: flatten (original)

Diff, buggy -> patch:
```diff
@@ -1,7 +1,8 @@
 def flatten(arr):
+    result = []
     for x in arr:
         if isinstance(x, list):
-            for y in flatten(x):
-                yield y
+            result.extend(flatten(x))
         else:
-            yield flatten(x)
+            result.append(x)
+    return result
```

Patch:
```python
def flatten(arr):
    result = []
    for x in arr:
        if isinstance(x, list):
            result.extend(flatten(x))
        else:
            result.append(x)
    return result
```

Reference fix:
```python
def flatten(arr):
    for x in arr:
        if isinstance(x, list):
            for y in flatten(x):
                yield y
        else:
            yield x
```

Buggy program:
```python
def flatten(arr):
    for x in arr:
        if isinstance(x, list):
            for y in flatten(x):
                yield y
        else:
            yield flatten(x)
```

## R48: minimum_spanning_tree (original)

Diff, buggy -> patch:
```diff
@@ -2,10 +2,17 @@
     group_by_node = {}
     mst_edges = set()
-    for edge in sorted(weight_by_edge, key=weight_by_edge.__getitem__):
+    for edge in sorted(weight_by_edge, key=lambda item: weight_by_edge[item]):
         (u, v) = edge
-        if group_by_node.setdefault(u, {u}) != group_by_node.setdefault(v, {v}):
+        group_u = group_by_node.setdefault(u, {u})
+        group_v = group_by_node.setdefault(v, {v})
+        if group_u is not group_v:
             mst_edges.add(edge)
-            group_by_node[u].update(group_by_node[v])
-            for node in group_by_node[v]:
-                group_by_node[node].update(group_by_node[u])
+            if len(group_u) > len(group_v):
+                group_u.update(group_v)
+                for node in group_v:
+                    group_by_node[node] = group_u
+            else:
+                group_v.update(group_u)
+                for node in group_u:
+                    group_by_node[node] = group_v
     return mst_edges
```

Patch:
```python
def minimum_spanning_tree(weight_by_edge):
    group_by_node = {}
    mst_edges = set()
    for edge in sorted(weight_by_edge, key=lambda item: weight_by_edge[item]):
        (u, v) = edge
        group_u = group_by_node.setdefault(u, {u})
        group_v = group_by_node.setdefault(v, {v})
        if group_u is not group_v:
            mst_edges.add(edge)
            if len(group_u) > len(group_v):
                group_u.update(group_v)
                for node in group_v:
                    group_by_node[node] = group_u
            else:
                group_v.update(group_u)
                for node in group_u:
                    group_by_node[node] = group_v
    return mst_edges
```

Reference fix:
```python
def minimum_spanning_tree(weight_by_edge):
    group_by_node = {}
    mst_edges = set()
    for edge in sorted(weight_by_edge, key=weight_by_edge.__getitem__):
        (u, v) = edge
        if group_by_node.setdefault(u, {u}) != group_by_node.setdefault(v, {v}):
            mst_edges.add(edge)
            group_by_node[u].update(group_by_node[v])
            for node in group_by_node[v]:
                group_by_node[node] = group_by_node[u]
    return mst_edges
```

Buggy program:
```python
def minimum_spanning_tree(weight_by_edge):
    group_by_node = {}
    mst_edges = set()
    for edge in sorted(weight_by_edge, key=weight_by_edge.__getitem__):
        (u, v) = edge
        if group_by_node.setdefault(u, {u}) != group_by_node.setdefault(v, {v}):
            mst_edges.add(edge)
            group_by_node[u].update(group_by_node[v])
            for node in group_by_node[v]:
                group_by_node[node].update(group_by_node[u])
    return mst_edges
```

## R49: bucketsort (original)

Diff, buggy -> patch:
```diff
@@ -4,5 +4,5 @@
         counts[x] += 1
     sorted_arr = []
-    for (i, count) in enumerate(arr):
-        sorted_arr.extend([i] * count)
+    for i in range(len(counts)):
+        sorted_arr.extend([i] * counts[i])
     return sorted_arr
```

Patch:
```python
def bucketsort(arr, k):
    counts = [0] * k
    for x in arr:
        counts[x] += 1
    sorted_arr = []
    for i in range(len(counts)):
        sorted_arr.extend([i] * counts[i])
    return sorted_arr
```

Reference fix:
```python
def bucketsort(arr, k):
    counts = [0] * k
    for x in arr:
        counts[x] += 1
    sorted_arr = []
    for (i, count) in enumerate(counts):
        sorted_arr.extend([i] * count)
    return sorted_arr
```

Buggy program:
```python
def bucketsort(arr, k):
    counts = [0] * k
    for x in arr:
        counts[x] += 1
    sorted_arr = []
    for (i, count) in enumerate(arr):
        sorted_arr.extend([i] * count)
    return sorted_arr
```

## R50: get_factors (renamed)

Diff, buggy -> patch:
```diff
@@ -1,7 +1,11 @@
 def get_factors(v_7b8b):
+    factors = []
     if v_7b8b == 1:
-        return []
+        return factors
     for v_865c in range(2, int(v_7b8b ** 0.5) + 1):
         if v_7b8b % v_865c == 0:
-            return [v_865c] + get_factors(v_7b8b // v_865c)
-    return []
+            factors.append(v_865c)
+            factors.extend(get_factors(v_7b8b // v_865c))
+            return factors
+    factors.append(v_7b8b)
+    return factors
```

Patch:
```python
def get_factors(v_7b8b):
    factors = []
    if v_7b8b == 1:
        return factors
    for v_865c in range(2, int(v_7b8b ** 0.5) + 1):
        if v_7b8b % v_865c == 0:
            factors.append(v_865c)
            factors.extend(get_factors(v_7b8b // v_865c))
            return factors
    factors.append(v_7b8b)
    return factors
```

Reference fix:
```python
def get_factors(v_7b8b):
    if v_7b8b == 1:
        return []
    for v_865c in range(2, int(v_7b8b ** 0.5) + 1):
        if v_7b8b % v_865c == 0:
            return [v_865c] + get_factors(v_7b8b // v_865c)
    return [v_7b8b]
```

Buggy program:
```python
def get_factors(v_7b8b):
    if v_7b8b == 1:
        return []
    for v_865c in range(2, int(v_7b8b ** 0.5) + 1):
        if v_7b8b % v_865c == 0:
            return [v_865c] + get_factors(v_7b8b // v_865c)
    return []
```

## R51: breadth_first_search (original)

Diff, buggy -> patch:
```diff
@@ -6,10 +6,10 @@
     nodesseen = set()
     nodesseen.add(startnode)
-    while True:
+    while queue:
         node = queue.popleft()
         if node is goalnode:
             return True
         else:
-            queue.extend((node for node in node.successors if node not in nodesseen))
-            nodesseen.update(node.successors)
+            queue.extend((nextnode for nextnode in node.successors if nextnode not in nodesseen))
+            nodesseen.add(node)
     return False
```

Patch:
```python
from collections import deque as Queue

def breadth_first_search(startnode, goalnode):
    queue = Queue()
    queue.append(startnode)
    nodesseen = set()
    nodesseen.add(startnode)
    while queue:
        node = queue.popleft()
        if node is goalnode:
            return True
        else:
            queue.extend((nextnode for nextnode in node.successors if nextnode not in nodesseen))
            nodesseen.add(node)
    return False
```

Reference fix:
```python
from collections import deque as Queue

def breadth_first_search(startnode, goalnode):
    queue = Queue()
    queue.append(startnode)
    nodesseen = set()
    nodesseen.add(startnode)
    while queue:
        node = queue.popleft()
        if node is goalnode:
            return True
        else:
            queue.extend((node for node in node.successors if node not in nodesseen))
            nodesseen.update(node.successors)
    return False
```

Buggy program:
```python
from collections import deque as Queue

def breadth_first_search(startnode, goalnode):
    queue = Queue()
    queue.append(startnode)
    nodesseen = set()
    nodesseen.add(startnode)
    while True:
        node = queue.popleft()
        if node is goalnode:
            return True
        else:
            queue.extend((node for node in node.successors if node not in nodesseen))
            nodesseen.update(node.successors)
    return False
```

## R52: sqrt (original)

Diff, buggy -> patch:
```diff
@@ -1,5 +1,7 @@
 def sqrt(x, epsilon):
+    if x < 0:
+        return None
     approx = x / 2
-    while abs(x - approx) > epsilon:
+    while abs(x - approx * approx) > epsilon:
         approx = 0.5 * (approx + x / approx)
     return approx
```

Patch:
```python
def sqrt(x, epsilon):
    if x < 0:
        return None
    approx = x / 2
    while abs(x - approx * approx) > epsilon:
        approx = 0.5 * (approx + x / approx)
    return approx
```

Reference fix:
```python
def sqrt(x, epsilon):
    approx = x / 2
    while abs(x - approx ** 2) > epsilon:
        approx = 0.5 * (approx + x / approx)
    return approx
```

Buggy program:
```python
def sqrt(x, epsilon):
    approx = x / 2
    while abs(x - approx) > epsilon:
        approx = 0.5 * (approx + x / approx)
    return approx
```

## R53: depth_first_search (original)

Diff, buggy -> patch:
```diff
@@ -5,7 +5,7 @@
         if node in nodesvisited:
             return False
-        elif node is goalnode:
+        nodesvisited.add(node)
+        if node is goalnode:
             return True
-        else:
-            return any((search_from(nextnode) for nextnode in node.successors))
+        return any((search_from(nextnode) for nextnode in node.successors))
     return search_from(startnode)
```

Patch:
```python
def depth_first_search(startnode, goalnode):
    nodesvisited = set()

    def search_from(node):
        if node in nodesvisited:
            return False
        nodesvisited.add(node)
        if node is goalnode:
            return True
        return any((search_from(nextnode) for nextnode in node.successors))
    return search_from(startnode)
```

Reference fix:
```python
def depth_first_search(startnode, goalnode):
    nodesvisited = set()

    def search_from(node):
        if node in nodesvisited:
            return False
        elif node is goalnode:
            return True
        else:
            nodesvisited.add(node)
            return any((search_from(nextnode) for nextnode in node.successors))
    return search_from(startnode)
```

Buggy program:
```python
def depth_first_search(startnode, goalnode):
    nodesvisited = set()

    def search_from(node):
        if node in nodesvisited:
            return False
        elif node is goalnode:
            return True
        else:
            return any((search_from(nextnode) for nextnode in node.successors))
    return search_from(startnode)
```

## R54: bucketsort (original)

Diff, buggy -> patch:
```diff
@@ -1,8 +1,8 @@
 def bucketsort(arr, k):
-    counts = [0] * k
+    counts = [0] * (k + 1)
     for x in arr:
         counts[x] += 1
     sorted_arr = []
-    for (i, count) in enumerate(arr):
-        sorted_arr.extend([i] * count)
+    for i in range(len(counts)):
+        sorted_arr.extend([i] * counts[i])
     return sorted_arr
```

Patch:
```python
def bucketsort(arr, k):
    counts = [0] * (k + 1)
    for x in arr:
        counts[x] += 1
    sorted_arr = []
    for i in range(len(counts)):
        sorted_arr.extend([i] * counts[i])
    return sorted_arr
```

Reference fix:
```python
def bucketsort(arr, k):
    counts = [0] * k
    for x in arr:
        counts[x] += 1
    sorted_arr = []
    for (i, count) in enumerate(counts):
        sorted_arr.extend([i] * count)
    return sorted_arr
```

Buggy program:
```python
def bucketsort(arr, k):
    counts = [0] * k
    for x in arr:
        counts[x] += 1
    sorted_arr = []
    for (i, count) in enumerate(arr):
        sorted_arr.extend([i] * count)
    return sorted_arr
```

## R55: breadth_first_search (renamed)

Diff, buggy -> patch:
```diff
@@ -7,9 +7,11 @@
     v_8e3e.add(v_8412)
     while True:
-        v_36c4 = v_a9d1.popleft()
-        if v_36c4 is v_7f12:
-            return True
-        else:
-            v_a9d1.extend((v_36c4 for v_36c4 in v_36c4.successors if v_36c4 not in v_8e3e))
-            v_8e3e.update(v_36c4.successors)
-    return False
+        try:
+            v_36c4 = v_a9d1.popleft()
+            if v_36c4 is v_7f12:
+                return True
+            else:
+                v_a9d1.extend((v_36c4 for v_36c4 in v_36c4.successors if v_36c4 not in v_8e3e))
+                v_8e3e.update(v_36c4.successors)
+        except IndexError:
+            return False
```

Patch:
```python
from collections import deque as Queue

def breadth_first_search(v_8412, v_7f12):
    v_a9d1 = Queue()
    v_a9d1.append(v_8412)
    v_8e3e = set()
    v_8e3e.add(v_8412)
    while True:
        try:
            v_36c4 = v_a9d1.popleft()
            if v_36c4 is v_7f12:
                return True
            else:
                v_a9d1.extend((v_36c4 for v_36c4 in v_36c4.successors if v_36c4 not in v_8e3e))
                v_8e3e.update(v_36c4.successors)
        except IndexError:
            return False
```

Reference fix:
```python
from collections import deque as Queue

def breadth_first_search(v_8412, v_7f12):
    v_a9d1 = Queue()
    v_a9d1.append(v_8412)
    v_8e3e = set()
    v_8e3e.add(v_8412)
    while v_a9d1:
        v_36c4 = v_a9d1.popleft()
        if v_36c4 is v_7f12:
            return True
        else:
            v_a9d1.extend((v_36c4 for v_36c4 in v_36c4.successors if v_36c4 not in v_8e3e))
            v_8e3e.update(v_36c4.successors)
    return False
```

Buggy program:
```python
from collections import deque as Queue

def breadth_first_search(v_8412, v_7f12):
    v_a9d1 = Queue()
    v_a9d1.append(v_8412)
    v_8e3e = set()
    v_8e3e.add(v_8412)
    while True:
        v_36c4 = v_a9d1.popleft()
        if v_36c4 is v_7f12:
            return True
        else:
            v_a9d1.extend((v_36c4 for v_36c4 in v_36c4.successors if v_36c4 not in v_8e3e))
            v_8e3e.update(v_36c4.successors)
    return False
```

## R56: subsequences (original)

Diff, buggy -> patch:
```diff
@@ -1,7 +1,8 @@
 def subsequences(a, b, k):
     if k == 0:
-        return []
+        return [[]]
     ret = []
     for i in range(a, b + 1 - k):
-        ret.extend(([i] + rest for rest in subsequences(i + 1, b, k - 1)))
+        for rest in subsequences(i + 1, b, k - 1):
+            ret.append([i] + rest)
     return ret
```

Patch:
```python
def subsequences(a, b, k):
    if k == 0:
        return [[]]
    ret = []
    for i in range(a, b + 1 - k):
        for rest in subsequences(i + 1, b, k - 1):
            ret.append([i] + rest)
    return ret
```

Reference fix:
```python
def subsequences(a, b, k):
    if k == 0:
        return [[]]
    ret = []
    for i in range(a, b + 1 - k):
        ret.extend(([i] + rest for rest in subsequences(i + 1, b, k - 1)))
    return ret
```

Buggy program:
```python
def subsequences(a, b, k):
    if k == 0:
        return []
    ret = []
    for i in range(a, b + 1 - k):
        ret.extend(([i] + rest for rest in subsequences(i + 1, b, k - 1)))
    return ret
```

## R57: shortest_paths (original)

Diff, buggy -> patch:
```diff
@@ -2,6 +2,7 @@
     weight_by_node = {v: float('inf') for (u, v) in weight_by_edge}
     weight_by_node[source] = 0
-    for i in range(len(weight_by_node) - 1):
+    for _ in range(len(weight_by_node) - 1):
         for ((u, v), weight) in weight_by_edge.items():
-            weight_by_edge[u, v] = min(weight_by_node[u] + weight, weight_by_node[v])
+            if weight_by_node[u] + weight < weight_by_node[v]:
+                weight_by_node[v] = weight_by_node[u] + weight
     return weight_by_node
```

Patch:
```python
def shortest_paths(source, weight_by_edge):
    weight_by_node = {v: float('inf') for (u, v) in weight_by_edge}
    weight_by_node[source] = 0
    for _ in range(len(weight_by_node) - 1):
        for ((u, v), weight) in weight_by_edge.items():
            if weight_by_node[u] + weight < weight_by_node[v]:
                weight_by_node[v] = weight_by_node[u] + weight
    return weight_by_node
```

Reference fix:
```python
def shortest_paths(source, weight_by_edge):
    weight_by_node = {v: float('inf') for (u, v) in weight_by_edge}
    weight_by_node[source] = 0
    for i in range(len(weight_by_node) - 1):
        for ((u, v), weight) in weight_by_edge.items():
            weight_by_node[v] = min(weight_by_node[u] + weight, weight_by_node[v])
    return weight_by_node
```

Buggy program:
```python
def shortest_paths(source, weight_by_edge):
    weight_by_node = {v: float('inf') for (u, v) in weight_by_edge}
    weight_by_node[source] = 0
    for i in range(len(weight_by_node) - 1):
        for ((u, v), weight) in weight_by_edge.items():
            weight_by_edge[u, v] = min(weight_by_node[u] + weight, weight_by_node[v])
    return weight_by_node
```

## R58: flatten (renamed)

Diff, buggy -> patch:
```diff
@@ -1,7 +1,8 @@
 def flatten(v_47c8):
+    result = []
     for v_9dd4 in v_47c8:
         if isinstance(v_9dd4, list):
-            for v_4152 in flatten(v_9dd4):
-                yield v_4152
+            result.extend(flatten(v_9dd4))
         else:
-            yield flatten(v_9dd4)
+            result.append(v_9dd4)
+    return result
```

Patch:
```python
def flatten(v_47c8):
    result = []
    for v_9dd4 in v_47c8:
        if isinstance(v_9dd4, list):
            result.extend(flatten(v_9dd4))
        else:
            result.append(v_9dd4)
    return result
```

Reference fix:
```python
def flatten(v_47c8):
    for v_9dd4 in v_47c8:
        if isinstance(v_9dd4, list):
            for v_4152 in flatten(v_9dd4):
                yield v_4152
        else:
            yield v_9dd4
```

Buggy program:
```python
def flatten(v_47c8):
    for v_9dd4 in v_47c8:
        if isinstance(v_9dd4, list):
            for v_4152 in flatten(v_9dd4):
                yield v_4152
        else:
            yield flatten(v_9dd4)
```

## R59: minimum_spanning_tree (original)

Diff, buggy -> patch:
```diff
@@ -4,8 +4,10 @@
     for edge in sorted(weight_by_edge, key=weight_by_edge.__getitem__):
         (u, v) = edge
-        if group_by_node.setdefault(u, {u}) != group_by_node.setdefault(v, {v}):
+        group_u = group_by_node.setdefault(u, {u})
+        group_v = group_by_node.setdefault(v, {v})
+        if group_u != group_v:
             mst_edges.add(edge)
-            group_by_node[u].update(group_by_node[v])
-            for node in group_by_node[v]:
-                group_by_node[node].update(group_by_node[u])
+            group_u.update(group_v)
+            for node in group_v:
+                group_by_node[node] = group_u
     return mst_edges
```

Patch:
```python
def minimum_spanning_tree(weight_by_edge):
    group_by_node = {}
    mst_edges = set()
    for edge in sorted(weight_by_edge, key=weight_by_edge.__getitem__):
        (u, v) = edge
        group_u = group_by_node.setdefault(u, {u})
        group_v = group_by_node.setdefault(v, {v})
        if group_u != group_v:
            mst_edges.add(edge)
            group_u.update(group_v)
            for node in group_v:
                group_by_node[node] = group_u
    return mst_edges
```

Reference fix:
```python
def minimum_spanning_tree(weight_by_edge):
    group_by_node = {}
    mst_edges = set()
    for edge in sorted(weight_by_edge, key=weight_by_edge.__getitem__):
        (u, v) = edge
        if group_by_node.setdefault(u, {u}) != group_by_node.setdefault(v, {v}):
            mst_edges.add(edge)
            group_by_node[u].update(group_by_node[v])
            for node in group_by_node[v]:
                group_by_node[node] = group_by_node[u]
    return mst_edges
```

Buggy program:
```python
def minimum_spanning_tree(weight_by_edge):
    group_by_node = {}
    mst_edges = set()
    for edge in sorted(weight_by_edge, key=weight_by_edge.__getitem__):
        (u, v) = edge
        if group_by_node.setdefault(u, {u}) != group_by_node.setdefault(v, {v}):
            mst_edges.add(edge)
            group_by_node[u].update(group_by_node[v])
            for node in group_by_node[v]:
                group_by_node[node].update(group_by_node[u])
    return mst_edges
```

## R60: sqrt (original)

Diff, buggy -> patch:
```diff
@@ -1,5 +1,7 @@
 def sqrt(x, epsilon):
+    if x == 0:
+        return 0
     approx = x / 2
-    while abs(x - approx) > epsilon:
+    while abs(x - approx * approx) > epsilon:
         approx = 0.5 * (approx + x / approx)
     return approx
```

Patch:
```python
def sqrt(x, epsilon):
    if x == 0:
        return 0
    approx = x / 2
    while abs(x - approx * approx) > epsilon:
        approx = 0.5 * (approx + x / approx)
    return approx
```

Reference fix:
```python
def sqrt(x, epsilon):
    approx = x / 2
    while abs(x - approx ** 2) > epsilon:
        approx = 0.5 * (approx + x / approx)
    return approx
```

Buggy program:
```python
def sqrt(x, epsilon):
    approx = x / 2
    while abs(x - approx) > epsilon:
        approx = 0.5 * (approx + x / approx)
    return approx
```
