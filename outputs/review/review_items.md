# Manual review items

Judge each PATCH: is it a correct fix of the buggy program (same behaviour as the reference
for all valid inputs)? It passes the provided tests but differs from the reference. Write
`correct`, `wrong` or `unclear` in the `verdict` column of YOUR sheet. Do not discuss items
with the other reviewer and do not open review_key.csv until both sheets are done.

## R01: get_factors (renamed)

Diff, buggy -> patch:
```diff
@@ -5,3 +5,21 @@
         if v_7b8b % v_865c == 0:
             return [v_865c] + get_factors(v_7b8b // v_865c)
-    return []
+    return [v_7b8b]
+
+def subsequences(a, b, k):
+    if k == 0:
+        return [[]]
+    ret = []
+    for i in range(a, b + 1 - k):
+        ret.extend(([i] + rest for rest in subsequences(i + 1, b, k - 1)))
+    return ret
+
+def main():
+    assert subsequences(1, 1, 0) == []
+    assert subsequences(1, 1, 1) == [[1]]
+    assert subsequences(1, 10, 1) == [[1]]
+    assert subsequences(1, 10, 2) == [[1], [1, 2], [1, 3], [1, 4], [1, 5], [1, 6], [1, 7], [1, 8], [1, 9], [1, 10]]
+    assert subsequences(1, 10, 3) == [[1], [1, 2], [1, 3], [1, 4], [1, 5], [1, 6], [1, 7], [1, 8], [1, 9], [1, 10], [2], [2, 3], [2, 4], [2, 5], [2, 6], [2, 7], [2, 8], [2, 9], [2, 10], [3], [3, 4], [3, 5], [3, 6], [3, 7], [3, 8], [3, 9], [3, 10], [4], [4, 5], [4, 6], [4, 7], [4, 8], [4, 9], [4, 10], [5], [5, 6], [5, 7], [5, 8], [5, 9], [5, 10], [6], [6, 7], [6, 8], [6, 9], [6, 10], [7], [7, 8], [7, 9], [7, 10], [8], [8, 9], [8, 10], [9], [9, 10], [10]]
+    print('All tests passed!')
+if __name__ == '__main__':
+    main()
```

Patch:
```python
def get_factors(v_7b8b):
    if v_7b8b == 1:
        return []
    for v_865c in range(2, int(v_7b8b ** 0.5) + 1):
        if v_7b8b % v_865c == 0:
            return [v_865c] + get_factors(v_7b8b // v_865c)
    return [v_7b8b]

def subsequences(a, b, k):
    if k == 0:
        return [[]]
    ret = []
    for i in range(a, b + 1 - k):
        ret.extend(([i] + rest for rest in subsequences(i + 1, b, k - 1)))
    return ret

def main():
    assert subsequences(1, 1, 0) == []
    assert subsequences(1, 1, 1) == [[1]]
    assert subsequences(1, 10, 1) == [[1]]
    assert subsequences(1, 10, 2) == [[1], [1, 2], [1, 3], [1, 4], [1, 5], [1, 6], [1, 7], [1, 8], [1, 9], [1, 10]]
    assert subsequences(1, 10, 3) == [[1], [1, 2], [1, 3], [1, 4], [1, 5], [1, 6], [1, 7], [1, 8], [1, 9], [1, 10], [2], [2, 3], [2, 4], [2, 5], [2, 6], [2, 7], [2, 8], [2, 9], [2, 10], [3], [3, 4], [3, 5], [3, 6], [3, 7], [3, 8], [3, 9], [3, 10], [4], [4, 5], [4, 6], [4, 7], [4, 8], [4, 9], [4, 10], [5], [5, 6], [5, 7], [5, 8], [5, 9], [5, 10], [6], [6, 7], [6, 8], [6, 9], [6, 10], [7], [7, 8], [7, 9], [7, 10], [8], [8, 9], [8, 10], [9], [9, 10], [10]]
    print('All tests passed!')
if __name__ == '__main__':
    main()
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

## R02: kth (renamed)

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

## R03: subsequences (original)

Diff, buggy -> patch:
```diff
@@ -1,7 +1,8 @@
 def subsequences(a, b, k):
     if k == 0:
-        return []
+        return [[]]
     ret = []
     for i in range(a, b + 1 - k):
         ret.extend(([i] + rest for rest in subsequences(i + 1, b, k - 1)))
     return ret
+print(subsequences(1, 4, 2))
```

Patch:
```python
def subsequences(a, b, k):
    if k == 0:
        return [[]]
    ret = []
    for i in range(a, b + 1 - k):
        ret.extend(([i] + rest for rest in subsequences(i + 1, b, k - 1)))
    return ret
print(subsequences(1, 4, 2))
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

## R04: mergesort (original)

Diff, buggy -> patch:
```diff
@@ -16,4 +16,6 @@
     if len(arr) == 0:
         return arr
+    elif len(arr) == 1:
+        return arr
     else:
         middle = len(arr) // 2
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
    if len(arr) == 0:
        return arr
    elif len(arr) == 1:
        return arr
    else:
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

## R05: quicksort (renamed)

Diff, buggy -> patch:
```diff
@@ -3,5 +3,5 @@
         return []
     v_dca7 = v_47c8[0]
-    v_e788 = quicksort([v_9dd4 for v_9dd4 in v_47c8[1:] if v_9dd4 < v_dca7])
+    v_e788 = quicksort([v_9dd4 for v_9dd4 in v_47c8[1:] if v_9dd4 <= v_dca7])
     v_7b8d = quicksort([v_9dd4 for v_9dd4 in v_47c8[1:] if v_9dd4 > v_dca7])
     return v_e788 + [v_dca7] + v_7b8d
```

Patch:
```python
def quicksort(v_47c8):
    if not v_47c8:
        return []
    v_dca7 = v_47c8[0]
    v_e788 = quicksort([v_9dd4 for v_9dd4 in v_47c8[1:] if v_9dd4 <= v_dca7])
    v_7b8d = quicksort([v_9dd4 for v_9dd4 in v_47c8[1:] if v_9dd4 > v_dca7])
    return v_e788 + [v_dca7] + v_7b8d
```

Reference fix:
```python
def quicksort(v_47c8):
    if not v_47c8:
        return []
    v_dca7 = v_47c8[0]
    v_e788 = quicksort([v_9dd4 for v_9dd4 in v_47c8[1:] if v_9dd4 < v_dca7])
    v_7b8d = quicksort([v_9dd4 for v_9dd4 in v_47c8[1:] if v_9dd4 >= v_dca7])
    return v_e788 + [v_dca7] + v_7b8d
```

Buggy program:
```python
def quicksort(v_47c8):
    if not v_47c8:
        return []
    v_dca7 = v_47c8[0]
    v_e788 = quicksort([v_9dd4 for v_9dd4 in v_47c8[1:] if v_9dd4 < v_dca7])
    v_7b8d = quicksort([v_9dd4 for v_9dd4 in v_47c8[1:] if v_9dd4 > v_dca7])
    return v_e788 + [v_dca7] + v_7b8d
```

## R06: levenshtein (original)

Diff, buggy -> patch:
```diff
@@ -1,7 +1,7 @@
 def levenshtein(source, target):
     if source == '' or target == '':
-        return len(source) or len(target)
+        return max(len(source), len(target))
     elif source[0] == target[0]:
-        return 1 + levenshtein(source[1:], target[1:])
+        return levenshtein(source[1:], target[1:])
     else:
         return 1 + min(levenshtein(source, target[1:]), levenshtein(source[1:], target[1:]), levenshtein(source[1:], target))
```

Patch:
```python
def levenshtein(source, target):
    if source == '' or target == '':
        return max(len(source), len(target))
    elif source[0] == target[0]:
        return levenshtein(source[1:], target[1:])
    else:
        return 1 + min(levenshtein(source, target[1:]), levenshtein(source[1:], target[1:]), levenshtein(source[1:], target))
```

Reference fix:
```python
def levenshtein(source, target):
    if source == '' or target == '':
        return len(source) or len(target)
    elif source[0] == target[0]:
        return levenshtein(source[1:], target[1:])
    else:
        return 1 + min(levenshtein(source, target[1:]), levenshtein(source[1:], target[1:]), levenshtein(source[1:], target))
```

Buggy program:
```python
def levenshtein(source, target):
    if source == '' or target == '':
        return len(source) or len(target)
    elif source[0] == target[0]:
        return 1 + levenshtein(source[1:], target[1:])
    else:
        return 1 + min(levenshtein(source, target[1:]), levenshtein(source[1:], target[1:]), levenshtein(source[1:], target))
```

## R07: max_sublist_sum (renamed)

Diff, buggy -> patch:
```diff
@@ -3,5 +3,5 @@
     v_9d3b = 0
     for v_9dd4 in v_47c8:
-        v_f775 = v_f775 + v_9dd4
+        v_f775 = max(v_f775, 0) + v_9dd4
         v_9d3b = max(v_9d3b, v_f775)
     return v_9d3b
```

Patch:
```python
def max_sublist_sum(v_47c8):
    v_f775 = 0
    v_9d3b = 0
    for v_9dd4 in v_47c8:
        v_f775 = max(v_f775, 0) + v_9dd4
        v_9d3b = max(v_9d3b, v_f775)
    return v_9d3b
```

Reference fix:
```python
def max_sublist_sum(v_47c8):
    v_f775 = 0
    v_9d3b = 0
    for v_9dd4 in v_47c8:
        v_f775 = max(0, v_f775 + v_9dd4)
        v_9d3b = max(v_9d3b, v_f775)
    return v_9d3b
```

Buggy program:
```python
def max_sublist_sum(v_47c8):
    v_f775 = 0
    v_9d3b = 0
    for v_9dd4 in v_47c8:
        v_f775 = v_f775 + v_9dd4
        v_9d3b = max(v_9d3b, v_f775)
    return v_9d3b
```

## R08: lcs_length (original)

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

## R09: minimum_spanning_tree (original)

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

## R10: next_permutation (original)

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

## R11: reverse_linked_list (original)

Diff, buggy -> patch:
```diff
@@ -1,2 +1,8 @@
+class Node:
+
+    def __init__(self, data):
+        self.data = data
+        self.successor = None
+
 def reverse_linked_list(node):
     prevnode = None
@@ -4,4 +10,5 @@
         nextnode = node.successor
         node.successor = prevnode
+        prevnode = node
         node = nextnode
     return prevnode
```

Patch:
```python
class Node:

    def __init__(self, data):
        self.data = data
        self.successor = None

def reverse_linked_list(node):
    prevnode = None
    while node:
        nextnode = node.successor
        node.successor = prevnode
        prevnode = node
        node = nextnode
    return prevnode
```

Reference fix:
```python
def reverse_linked_list(node):
    prevnode = None
    while node:
        nextnode = node.successor
        node.successor = prevnode
        prevnode = node
        node = nextnode
    return prevnode
```

Buggy program:
```python
def reverse_linked_list(node):
    prevnode = None
    while node:
        nextnode = node.successor
        node.successor = prevnode
        node = nextnode
    return prevnode
```

## R12: subsequences (original)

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

## R13: to_base (renamed)

Diff, buggy -> patch:
```diff
@@ -7,4 +7,59 @@
         v_865c = v_0fc3 % v_92eb
         v_0fc3 = v_0fc3 // v_92eb
-        v_b4a8 = v_b4a8 + v_cafc[v_865c]
+        v_b4a8 = v_cafc[v_865c] + v_b4a8
     return v_b4a8
+
+def mergesort(arr):
+
+    def merge(left, right):
+        result = []
+        i = 0
+        j = 0
+        while i < len(left) and j < len(right):
+            if left[i] <= right[j]:
+                result.append(left[i])
+                i += 1
+            else:
+                result.append(right[j])
+                j += 1
+        result.extend(left[i:] or right[j:])
+        return result
+    if len(arr) <= 1:
+        return arr
+    else:
+        middle = len(arr) // 2
+        left = mergesort(arr[:middle])
+        right = mergesort(arr[middle:])
+        return merge(left, right)
+
+def to_base(v_0fc3, v_92eb):
+    v_b4a8 = ''
+    v_cafc = string.digits + string.ascii_uppercase
+    while v_0fc3 > 0:
+        v_865c = v_0fc3 % v_92eb
+        v_0fc3 = v_0fc3 // v_92eb
+        v_b4a8 = v_cafc[v_865c] + v_b4a8
+    return v_b4a8
+
+def mergesort(arr):
+
+    def merge(left, right):
+        result = []
+        i = 0
+        j = 0
+        while i < len(left) and j < len(right):
+            if left[i] <= right[j]:
+                result.append(left[i])
+                i += 1
+            else:
+                result.append(right[j])
+                j += 1
+        result.extend(left[i:] or right[j:])
+        return result
+    if len(arr) <= 1:
+        return arr
+    else:
+        middle = len(arr) // 2
+        left = mergesort(arr[:middle])
+        right = mergesort(arr[middle:])
+        return merge(left, right)
```

Patch:
```python
import string

def to_base(v_0fc3, v_92eb):
    v_b4a8 = ''
    v_cafc = string.digits + string.ascii_uppercase
    while v_0fc3 > 0:
        v_865c = v_0fc3 % v_92eb
        v_0fc3 = v_0fc3 // v_92eb
        v_b4a8 = v_cafc[v_865c] + v_b4a8
    return v_b4a8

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

def to_base(v_0fc3, v_92eb):
    v_b4a8 = ''
    v_cafc = string.digits + string.ascii_uppercase
    while v_0fc3 > 0:
        v_865c = v_0fc3 % v_92eb
        v_0fc3 = v_0fc3 // v_92eb
        v_b4a8 = v_cafc[v_865c] + v_b4a8
    return v_b4a8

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

Reference fix:
```python
import string

def to_base(v_0fc3, v_92eb):
    v_b4a8 = ''
    v_cafc = string.digits + string.ascii_uppercase
    while v_0fc3 > 0:
        v_865c = v_0fc3 % v_92eb
        v_0fc3 = v_0fc3 // v_92eb
        v_b4a8 = v_cafc[v_865c] + v_b4a8
    return v_b4a8
```

Buggy program:
```python
import string

def to_base(v_0fc3, v_92eb):
    v_b4a8 = ''
    v_cafc = string.digits + string.ascii_uppercase
    while v_0fc3 > 0:
        v_865c = v_0fc3 % v_92eb
        v_0fc3 = v_0fc3 // v_92eb
        v_b4a8 = v_b4a8 + v_cafc[v_865c]
    return v_b4a8
```

## R14: reverse_linked_list (original)

Diff, buggy -> patch:
```diff
@@ -1,2 +1,8 @@
+class Node:
+
+    def __init__(self, data, successor=None):
+        self.data = data
+        self.successor = successor
+
 def reverse_linked_list(node):
     prevnode = None
@@ -4,4 +10,5 @@
         nextnode = node.successor
         node.successor = prevnode
+        prevnode = node
         node = nextnode
     return prevnode
```

Patch:
```python
class Node:

    def __init__(self, data, successor=None):
        self.data = data
        self.successor = successor

def reverse_linked_list(node):
    prevnode = None
    while node:
        nextnode = node.successor
        node.successor = prevnode
        prevnode = node
        node = nextnode
    return prevnode
```

Reference fix:
```python
def reverse_linked_list(node):
    prevnode = None
    while node:
        nextnode = node.successor
        node.successor = prevnode
        prevnode = node
        node = nextnode
    return prevnode
```

Buggy program:
```python
def reverse_linked_list(node):
    prevnode = None
    while node:
        nextnode = node.successor
        node.successor = prevnode
        node = nextnode
    return prevnode
```

## R15: find_first_in_sorted (renamed)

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

## R16: reverse_linked_list (original)

Diff, buggy -> patch:
```diff
@@ -1,7 +1,9 @@
 def reverse_linked_list(node):
     prevnode = None
-    while node:
-        nextnode = node.successor
-        node.successor = prevnode
-        node = nextnode
+    current_node = node
+    while current_node:
+        next_node = current_node.successor
+        current_node.successor = prevnode
+        prevnode = current_node
+        current_node = next_node
     return prevnode
```

Patch:
```python
def reverse_linked_list(node):
    prevnode = None
    current_node = node
    while current_node:
        next_node = current_node.successor
        current_node.successor = prevnode
        prevnode = current_node
        current_node = next_node
    return prevnode
```

Reference fix:
```python
def reverse_linked_list(node):
    prevnode = None
    while node:
        nextnode = node.successor
        node.successor = prevnode
        prevnode = node
        node = nextnode
    return prevnode
```

Buggy program:
```python
def reverse_linked_list(node):
    prevnode = None
    while node:
        nextnode = node.successor
        node.successor = prevnode
        node = nextnode
    return prevnode
```

## R17: rpn_eval (original)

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

## R18: detect_cycle (renamed)

Diff, buggy -> patch:
```diff
@@ -1,5 +1,5 @@
 def detect_cycle(v_36c4):
     v_a288 = v_c603 = v_36c4
-    while True:
+    while v_a288 and v_a288.successor:
         if v_a288.successor is None:
             return False
@@ -8,2 +8,3 @@
         if v_a288 is v_c603:
             return True
+    return False
```

Patch:
```python
def detect_cycle(v_36c4):
    v_a288 = v_c603 = v_36c4
    while v_a288 and v_a288.successor:
        if v_a288.successor is None:
            return False
        v_c603 = v_c603.successor
        v_a288 = v_a288.successor.successor
        if v_a288 is v_c603:
            return True
    return False
```

Reference fix:
```python
def detect_cycle(v_36c4):
    v_a288 = v_c603 = v_36c4
    while True:
        if v_a288 is None or v_a288.successor is None:
            return False
        v_c603 = v_c603.successor
        v_a288 = v_a288.successor.successor
        if v_a288 is v_c603:
            return True
```

Buggy program:
```python
def detect_cycle(v_36c4):
    v_a288 = v_c603 = v_36c4
    while True:
        if v_a288.successor is None:
            return False
        v_c603 = v_c603.successor
        v_a288 = v_a288.successor.successor
        if v_a288 is v_c603:
            return True
```

## R19: get_factors (original)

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

## R20: breadth_first_search (renamed)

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

## R21: lcs_length (original)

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
+    dp = [[0] * (len(t) + 1) for _ in range(len(s) + 1)]
+    for i in range(1, len(s) + 1):
+        for j in range(1, len(t) + 1):
+            if s[i - 1] == t[j - 1]:
+                dp[i][j] = dp[i - 1][j - 1] + 1
+    return max((max(row) for row in dp)) if any((any(row) for row in dp)) else 0
```

Patch:
```python
def lcs_length(s, t):
    dp = [[0] * (len(t) + 1) for _ in range(len(s) + 1)]
    for i in range(1, len(s) + 1):
        for j in range(1, len(t) + 1):
            if s[i - 1] == t[j - 1]:
                dp[i][j] = dp[i - 1][j - 1] + 1
    return max((max(row) for row in dp)) if any((any(row) for row in dp)) else 0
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

## R22: to_base (renamed)

Diff, buggy -> patch:
```diff
@@ -7,4 +7,15 @@
         v_865c = v_0fc3 % v_92eb
         v_0fc3 = v_0fc3 // v_92eb
-        v_b4a8 = v_b4a8 + v_cafc[v_865c]
+        v_b4a8 = v_cafc[v_865c] + v_b4a8
     return v_b4a8
+
+def subsequences(a, b, k):
+    if k == 0:
+        return [[]]
+    ret = []
+    for i in range(a, b + 1 - k):
+        ret.extend(([i] + rest for rest in subsequences(i + 1, b, k - 1)))
+    return ret
+print(to_base(15, 16))
+print(to_base(10, 2))
+print(subsequences(1, 10, 2))
```

Patch:
```python
import string

def to_base(v_0fc3, v_92eb):
    v_b4a8 = ''
    v_cafc = string.digits + string.ascii_uppercase
    while v_0fc3 > 0:
        v_865c = v_0fc3 % v_92eb
        v_0fc3 = v_0fc3 // v_92eb
        v_b4a8 = v_cafc[v_865c] + v_b4a8
    return v_b4a8

def subsequences(a, b, k):
    if k == 0:
        return [[]]
    ret = []
    for i in range(a, b + 1 - k):
        ret.extend(([i] + rest for rest in subsequences(i + 1, b, k - 1)))
    return ret
print(to_base(15, 16))
print(to_base(10, 2))
print(subsequences(1, 10, 2))
```

Reference fix:
```python
import string

def to_base(v_0fc3, v_92eb):
    v_b4a8 = ''
    v_cafc = string.digits + string.ascii_uppercase
    while v_0fc3 > 0:
        v_865c = v_0fc3 % v_92eb
        v_0fc3 = v_0fc3 // v_92eb
        v_b4a8 = v_cafc[v_865c] + v_b4a8
    return v_b4a8
```

Buggy program:
```python
import string

def to_base(v_0fc3, v_92eb):
    v_b4a8 = ''
    v_cafc = string.digits + string.ascii_uppercase
    while v_0fc3 > 0:
        v_865c = v_0fc3 % v_92eb
        v_0fc3 = v_0fc3 // v_92eb
        v_b4a8 = v_b4a8 + v_cafc[v_865c]
    return v_b4a8
```

## R23: flatten (original)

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

## R24: breadth_first_search (original)

Diff, buggy -> patch:
```diff
@@ -1,10 +1,10 @@
-from collections import deque as Queue
+from collections import deque
 
 def breadth_first_search(startnode, goalnode):
-    queue = Queue()
+    queue = deque()
     queue.append(startnode)
     nodesseen = set()
     nodesseen.add(startnode)
-    while True:
+    while queue:
         node = queue.popleft()
         if node is goalnode:
```

Patch:
```python
from collections import deque

def breadth_first_search(startnode, goalnode):
    queue = deque()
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

## R25: minimum_spanning_tree (original)

Diff, buggy -> patch:
```diff
@@ -4,8 +4,15 @@
     for edge in sorted(weight_by_edge, key=weight_by_edge.__getitem__):
         (u, v) = edge
-        if group_by_node.setdefault(u, {u}) != group_by_node.setdefault(v, {v}):
+        group_u = group_by_node.setdefault(u, {u})
+        group_v = group_by_node.setdefault(v, {v})
+        if group_u is not group_v:
             mst_edges.add(edge)
-            group_by_node[u].update(group_by_node[v])
-            for node in group_by_node[v]:
-                group_by_node[node].update(group_by_node[u])
+            if len(group_u) < len(group_v):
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
    for edge in sorted(weight_by_edge, key=weight_by_edge.__getitem__):
        (u, v) = edge
        group_u = group_by_node.setdefault(u, {u})
        group_v = group_by_node.setdefault(v, {v})
        if group_u is not group_v:
            mst_edges.add(edge)
            if len(group_u) < len(group_v):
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

## R26: minimum_spanning_tree (original)

Diff, buggy -> patch:
```diff
@@ -2,10 +2,12 @@
     group_by_node = {}
     mst_edges = set()
-    for edge in sorted(weight_by_edge, key=weight_by_edge.__getitem__):
+    for edge in sorted(weight_by_edge, key=lambda x: weight_by_edge[x]):
         (u, v) = edge
-        if group_by_node.setdefault(u, {u}) != group_by_node.setdefault(v, {v}):
+        group_u = group_by_node.setdefault(u, {u})
+        group_v = group_by_node.setdefault(v, {v})
+        if group_u is not group_v:
             mst_edges.add(edge)
-            group_by_node[u].update(group_by_node[v])
-            for node in group_by_node[v]:
-                group_by_node[node].update(group_by_node[u])
+            for node in group_v:
+                group_by_node[node] = group_u
+                group_u.update(group_v)
     return mst_edges
```

Patch:
```python
def minimum_spanning_tree(weight_by_edge):
    group_by_node = {}
    mst_edges = set()
    for edge in sorted(weight_by_edge, key=lambda x: weight_by_edge[x]):
        (u, v) = edge
        group_u = group_by_node.setdefault(u, {u})
        group_v = group_by_node.setdefault(v, {v})
        if group_u is not group_v:
            mst_edges.add(edge)
            for node in group_v:
                group_by_node[node] = group_u
                group_u.update(group_v)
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

## R27: find_in_sorted (renamed)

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

## R29: knapsack (renamed)

Diff, buggy -> patch:
```diff
@@ -4,7 +4,7 @@
     for v_865c in range(1, len(v_691d) + 1):
         (v_7eda, v_2063) = v_691d[v_865c - 1]
-        for v_363b in range(1, v_7bd1 + 1):
+        for v_363b in range(v_7bd1, -1, -1):
             v_d504[v_865c, v_363b] = v_d504[v_865c - 1, v_363b]
-            if v_7eda < v_363b:
+            if v_7eda <= v_363b:
                 v_d504[v_865c, v_363b] = max(v_d504[v_865c, v_363b], v_2063 + v_d504[v_865c - 1, v_363b - v_7eda])
     return v_d504[len(v_691d), v_7bd1]
```

Patch:
```python
def knapsack(v_7bd1, v_691d):
    from collections import defaultdict
    v_d504 = defaultdict(int)
    for v_865c in range(1, len(v_691d) + 1):
        (v_7eda, v_2063) = v_691d[v_865c - 1]
        for v_363b in range(v_7bd1, -1, -1):
            v_d504[v_865c, v_363b] = v_d504[v_865c - 1, v_363b]
            if v_7eda <= v_363b:
                v_d504[v_865c, v_363b] = max(v_d504[v_865c, v_363b], v_2063 + v_d504[v_865c - 1, v_363b - v_7eda])
    return v_d504[len(v_691d), v_7bd1]
```

Reference fix:
```python
def knapsack(v_7bd1, v_691d):
    from collections import defaultdict
    v_d504 = defaultdict(int)
    for v_865c in range(1, len(v_691d) + 1):
        (v_7eda, v_2063) = v_691d[v_865c - 1]
        for v_363b in range(1, v_7bd1 + 1):
            v_d504[v_865c, v_363b] = v_d504[v_865c - 1, v_363b]
            if v_7eda <= v_363b:
                v_d504[v_865c, v_363b] = max(v_d504[v_865c, v_363b], v_2063 + v_d504[v_865c - 1, v_363b - v_7eda])
    return v_d504[len(v_691d), v_7bd1]
```

Buggy program:
```python
def knapsack(v_7bd1, v_691d):
    from collections import defaultdict
    v_d504 = defaultdict(int)
    for v_865c in range(1, len(v_691d) + 1):
        (v_7eda, v_2063) = v_691d[v_865c - 1]
        for v_363b in range(1, v_7bd1 + 1):
            v_d504[v_865c, v_363b] = v_d504[v_865c - 1, v_363b]
            if v_7eda < v_363b:
                v_d504[v_865c, v_363b] = max(v_d504[v_865c, v_363b], v_2063 + v_d504[v_865c - 1, v_363b - v_7eda])
    return v_d504[len(v_691d), v_7bd1]
```

## R30: max_sublist_sum (original)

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

## R33: get_factors (original)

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

## R34: depth_first_search (original)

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

## R35: next_permutation (original)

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
+    return None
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
    return None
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

## R37: breadth_first_search (renamed)

Diff, buggy -> patch:
```diff
@@ -7,5 +7,8 @@
     v_8e3e.add(v_8412)
     while True:
-        v_36c4 = v_a9d1.popleft()
+        try:
+            v_36c4 = v_a9d1.popleft()
+        except IndexError:
+            return False
         if v_36c4 is v_7f12:
             return True
@@ -13,3 +16,2 @@
             v_a9d1.extend((v_36c4 for v_36c4 in v_36c4.successors if v_36c4 not in v_8e3e))
             v_8e3e.update(v_36c4.successors)
-    return False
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
        except IndexError:
            return False
        if v_36c4 is v_7f12:
            return True
        else:
            v_a9d1.extend((v_36c4 for v_36c4 in v_36c4.successors if v_36c4 not in v_8e3e))
            v_8e3e.update(v_36c4.successors)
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

## R38: reverse_linked_list (renamed)

Diff, buggy -> patch:
```diff
@@ -1,2 +1,8 @@
+class Node:
+
+    def __init__(self, value, successor=None):
+        self.value = value
+        self.successor = successor
+
 def reverse_linked_list(v_36c4):
     v_da60 = None
@@ -4,4 +10,5 @@
         v_8bf8 = v_36c4.successor
         v_36c4.successor = v_da60
+        v_da60 = v_36c4
         v_36c4 = v_8bf8
     return v_da60
```

Patch:
```python
class Node:

    def __init__(self, value, successor=None):
        self.value = value
        self.successor = successor

def reverse_linked_list(v_36c4):
    v_da60 = None
    while v_36c4:
        v_8bf8 = v_36c4.successor
        v_36c4.successor = v_da60
        v_da60 = v_36c4
        v_36c4 = v_8bf8
    return v_da60
```

Reference fix:
```python
def reverse_linked_list(v_36c4):
    v_da60 = None
    while v_36c4:
        v_8bf8 = v_36c4.successor
        v_36c4.successor = v_da60
        v_da60 = v_36c4
        v_36c4 = v_8bf8
    return v_da60
```

Buggy program:
```python
def reverse_linked_list(v_36c4):
    v_da60 = None
    while v_36c4:
        v_8bf8 = v_36c4.successor
        v_36c4.successor = v_da60
        v_36c4 = v_8bf8
    return v_da60
```

## R39: gcd (renamed)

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

## R40: levenshtein (original)

Diff, buggy -> patch:
```diff
@@ -3,5 +3,5 @@
         return len(source) or len(target)
     elif source[0] == target[0]:
-        return 1 + levenshtein(source[1:], target[1:])
+        return levenshtein(source[1:], target[1:])
     else:
-        return 1 + min(levenshtein(source, target[1:]), levenshtein(source[1:], target[1:]), levenshtein(source[1:], target))
+        return 1 + min(levenshtein(source, target[1:]), levenshtein(source[1:], target[1:]), levenshtein(source[1:], target), key=lambda x: x)
```

Patch:
```python
def levenshtein(source, target):
    if source == '' or target == '':
        return len(source) or len(target)
    elif source[0] == target[0]:
        return levenshtein(source[1:], target[1:])
    else:
        return 1 + min(levenshtein(source, target[1:]), levenshtein(source[1:], target[1:]), levenshtein(source[1:], target), key=lambda x: x)
```

Reference fix:
```python
def levenshtein(source, target):
    if source == '' or target == '':
        return len(source) or len(target)
    elif source[0] == target[0]:
        return levenshtein(source[1:], target[1:])
    else:
        return 1 + min(levenshtein(source, target[1:]), levenshtein(source[1:], target[1:]), levenshtein(source[1:], target))
```

Buggy program:
```python
def levenshtein(source, target):
    if source == '' or target == '':
        return len(source) or len(target)
    elif source[0] == target[0]:
        return 1 + levenshtein(source[1:], target[1:])
    else:
        return 1 + min(levenshtein(source, target[1:]), levenshtein(source[1:], target[1:]), levenshtein(source[1:], target))
```

## R41: max_sublist_sum (original)

Diff, buggy -> patch:
```diff
@@ -3,5 +3,5 @@
     max_so_far = 0
     for x in arr:
-        max_ending_here = max_ending_here + x
+        max_ending_here = max(max_ending_here + x, 0)
         max_so_far = max(max_so_far, max_ending_here)
     return max_so_far
```

Patch:
```python
def max_sublist_sum(arr):
    max_ending_here = 0
    max_so_far = 0
    for x in arr:
        max_ending_here = max(max_ending_here + x, 0)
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

## R42: lcs_length (original)

Diff, buggy -> patch:
```diff
@@ -1,8 +1,8 @@
 def lcs_length(s, t):
-    from collections import Counter
-    dp = Counter()
+    from collections import defaultdict
+    dp = defaultdict(int)
     for i in range(len(s)):
         for j in range(len(t)):
             if s[i] == t[j]:
-                dp[i, j] = dp[i - 1, j] + 1
+                dp[i, j] = dp[i - 1, j - 1] + 1
     return max(dp.values()) if dp else 0
```

Patch:
```python
def lcs_length(s, t):
    from collections import defaultdict
    dp = defaultdict(int)
    for i in range(len(s)):
        for j in range(len(t)):
            if s[i] == t[j]:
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

## R43: sqrt (original)

Diff, buggy -> patch:
```diff
@@ -1,5 +1,5 @@
 def sqrt(x, epsilon):
     approx = x / 2
-    while abs(x - approx) > epsilon:
+    while abs(x - approx * approx) > epsilon:
         approx = 0.5 * (approx + x / approx)
     return approx
```

Patch:
```python
def sqrt(x, epsilon):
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

## R46: bitcount (original)

Diff, buggy -> patch:
```diff
@@ -2,5 +2,5 @@
     count = 0
     while n:
-        n ^= n - 1
         count += 1
+        n &= n - 1
     return count
```

Patch:
```python
def bitcount(n):
    count = 0
    while n:
        count += 1
        n &= n - 1
    return count
```

Reference fix:
```python
def bitcount(n):
    count = 0
    while n:
        n &= n - 1
        count += 1
    return count
```

Buggy program:
```python
def bitcount(n):
    count = 0
    while n:
        n ^= n - 1
        count += 1
    return count
```

## R47: sieve (original)

Diff, buggy -> patch:
```diff
@@ -2,5 +2,13 @@
     primes = []
     for n in range(2, max + 1):
-        if any((n % p > 0 for p in primes)):
+        if all((n % p > 0 for p in primes)):
             primes.append(n)
     return primes
+
+def topological_ordering(nodes):
+    ordered_nodes = [node for node in nodes if not node.incoming_nodes]
+    for node in ordered_nodes:
+        for nextnode in node.outgoing_nodes:
+            if set(ordered_nodes).issuperset(nextnode.outgoing_nodes) and nextnode not in ordered_nodes:
+                ordered_nodes.append(nextnode)
+    return ordered_nodes
```

Patch:
```python
def sieve(max):
    primes = []
    for n in range(2, max + 1):
        if all((n % p > 0 for p in primes)):
            primes.append(n)
    return primes

def topological_ordering(nodes):
    ordered_nodes = [node for node in nodes if not node.incoming_nodes]
    for node in ordered_nodes:
        for nextnode in node.outgoing_nodes:
            if set(ordered_nodes).issuperset(nextnode.outgoing_nodes) and nextnode not in ordered_nodes:
                ordered_nodes.append(nextnode)
    return ordered_nodes
```

Reference fix:
```python
def sieve(max):
    primes = []
    for n in range(2, max + 1):
        if all((n % p > 0 for p in primes)):
            primes.append(n)
    return primes
```

Buggy program:
```python
def sieve(max):
    primes = []
    for n in range(2, max + 1):
        if any((n % p > 0 for p in primes)):
            primes.append(n)
    return primes
```

## R48: is_valid_parenthesization (renamed)

Diff, buggy -> patch:
```diff
@@ -8,3 +8,12 @@
             if v_12a0 < 0:
                 return False
-    return True
+    return v_12a0 == 0
+
+def get_factors(n):
+    if n == 1:
+        return []
+    for i in range(2, int(n ** 0.5) + 1):
+        if n % i == 0:
+            return [i] + get_factors(n // i)
+    return [n]
+print(is_valid_parenthesization('(('))
```

Patch:
```python
def is_valid_parenthesization(v_9df6):
    v_12a0 = 0
    for v_8ddb in v_9df6:
        if v_8ddb == '(':
            v_12a0 += 1
        else:
            v_12a0 -= 1
            if v_12a0 < 0:
                return False
    return v_12a0 == 0

def get_factors(n):
    if n == 1:
        return []
    for i in range(2, int(n ** 0.5) + 1):
        if n % i == 0:
            return [i] + get_factors(n // i)
    return [n]
print(is_valid_parenthesization('(('))
```

Reference fix:
```python
def is_valid_parenthesization(v_9df6):
    v_12a0 = 0
    for v_8ddb in v_9df6:
        if v_8ddb == '(':
            v_12a0 += 1
        else:
            v_12a0 -= 1
            if v_12a0 < 0:
                return False
    return v_12a0 == 0
```

Buggy program:
```python
def is_valid_parenthesization(v_9df6):
    v_12a0 = 0
    for v_8ddb in v_9df6:
        if v_8ddb == '(':
            v_12a0 += 1
        else:
            v_12a0 -= 1
            if v_12a0 < 0:
                return False
    return True
```

## R49: minimum_spanning_tree (original)

Diff, buggy -> patch:
```diff
@@ -4,8 +4,10 @@
     for edge in sorted(weight_by_edge, key=weight_by_edge.__getitem__):
         (u, v) = edge
-        if group_by_node.setdefault(u, {u}) != group_by_node.setdefault(v, {v}):
+        u_set = group_by_node.setdefault(u, {u})
+        v_set = group_by_node.setdefault(v, {v})
+        if u_set is not v_set:
             mst_edges.add(edge)
-            group_by_node[u].update(group_by_node[v])
-            for node in group_by_node[v]:
-                group_by_node[node].update(group_by_node[u])
+            u_set.update(v_set)
+            for node in v_set:
+                group_by_node[node] = u_set
     return mst_edges
```

Patch:
```python
def minimum_spanning_tree(weight_by_edge):
    group_by_node = {}
    mst_edges = set()
    for edge in sorted(weight_by_edge, key=weight_by_edge.__getitem__):
        (u, v) = edge
        u_set = group_by_node.setdefault(u, {u})
        v_set = group_by_node.setdefault(v, {v})
        if u_set is not v_set:
            mst_edges.add(edge)
            u_set.update(v_set)
            for node in v_set:
                group_by_node[node] = u_set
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

## R50: next_palindrome (original)

Diff, buggy -> patch:
```diff
@@ -13,3 +13,7 @@
                 digit_list[low_mid] += 1
             return digit_list
-    return [1] + len(digit_list) * [0] + [1]
+    digit_list[0] = 1
+    for i in range(1, len(digit_list)):
+        digit_list[i] = 0
+    digit_list.append(1)
+    return digit_list
```

Patch:
```python
def next_palindrome(digit_list):
    high_mid = len(digit_list) // 2
    low_mid = (len(digit_list) - 1) // 2
    while high_mid < len(digit_list) and low_mid >= 0:
        if digit_list[high_mid] == 9:
            digit_list[high_mid] = 0
            digit_list[low_mid] = 0
            high_mid += 1
            low_mid -= 1
        else:
            digit_list[high_mid] += 1
            if low_mid != high_mid:
                digit_list[low_mid] += 1
            return digit_list
    digit_list[0] = 1
    for i in range(1, len(digit_list)):
        digit_list[i] = 0
    digit_list.append(1)
    return digit_list
```

Reference fix:
```python
def next_palindrome(digit_list):
    high_mid = len(digit_list) // 2
    low_mid = (len(digit_list) - 1) // 2
    while high_mid < len(digit_list) and low_mid >= 0:
        if digit_list[high_mid] == 9:
            digit_list[high_mid] = 0
            digit_list[low_mid] = 0
            high_mid += 1
            low_mid -= 1
        else:
            digit_list[high_mid] += 1
            if low_mid != high_mid:
                digit_list[low_mid] += 1
            return digit_list
    return [1] + (len(digit_list) - 1) * [0] + [1]
```

Buggy program:
```python
def next_palindrome(digit_list):
    high_mid = len(digit_list) // 2
    low_mid = (len(digit_list) - 1) // 2
    while high_mid < len(digit_list) and low_mid >= 0:
        if digit_list[high_mid] == 9:
            digit_list[high_mid] = 0
            digit_list[low_mid] = 0
            high_mid += 1
            low_mid -= 1
        else:
            digit_list[high_mid] += 1
            if low_mid != high_mid:
                digit_list[low_mid] += 1
            return digit_list
    return [1] + len(digit_list) * [0] + [1]
```

## R51: bucketsort (original)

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

## R52: breadth_first_search (original)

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

## R56: get_factors (renamed)

Diff, buggy -> patch:
```diff
@@ -1,7 +1,12 @@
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
+            break
+    else:
+        factors.append(v_7b8b)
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

## R57: subsequences (original)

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

## R58: minimum_spanning_tree (original)

Diff, buggy -> patch:
```diff
@@ -4,8 +4,15 @@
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
    for edge in sorted(weight_by_edge, key=weight_by_edge.__getitem__):
        (u, v) = edge
        group_u = group_by_node.setdefault(u, {u})
        group_v = group_by_node.setdefault(v, {v})
        if group_u != group_v:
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

## R59: depth_first_search (original)

Diff, buggy -> patch:
```diff
@@ -1,2 +1,4 @@
+from heapq import *
+
 def depth_first_search(startnode, goalnode):
     nodesvisited = set()
@@ -8,4 +10,5 @@
             return True
         else:
+            nodesvisited.add(node)
             return any((search_from(nextnode) for nextnode in node.successors))
     return search_from(startnode)
```

Patch:
```python
from heapq import *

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
