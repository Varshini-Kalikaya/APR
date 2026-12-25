# One full prompt per cell: `gcd`, original variant
Generated from outputs/v2/tasks_v2.jsonl. The system message ("You are a helpful coding assistant.") and the chat template are added at generation time.

## B_C0  (`gcd|original|B_C0|buggy`, 76 tokens; example from: -, example edit size: -)

````text
You are fixing a bug in a Python program.
Program to fix:
def gcd(a, b):
    if b == 0:
        return a
    else:
        return gcd(a % b, b)

Failing test summary:
E   RecursionError: maximum recursion depth exceeded in comparison

Return the complete corrected program in a single ```python block. No explanation.
````

## B_C1  (`gcd|original|B_C1|buggy`, 254 tokens; example from: longest_common_subsequence, example edit size: 1)

````text
You are fixing a bug in a Python program.
Here is an example of a bug fix from another program:
--- buggy ---
def longest_common_subsequence(a, b):
    if not a or not b:
        return ''
    elif a[0] == b[0]:
        return a[0] + longest_common_subsequence(a[1:], b)
    else:
        return max(longest_common_subsequence(a, b[1:]), longest_common_subsequence(a[1:], b), key=len)
--- fixed ---
def longest_common_subsequence(a, b):
    if not a or not b:
        return ''
    elif a[0] == b[0]:
        return a[0] + longest_common_subsequence(a[1:], b[1:])
    else:
        return max(longest_common_subsequence(a, b[1:]), longest_common_subsequence(a[1:], b), key=len)
Program to fix:
def gcd(a, b):
    if b == 0:
        return a
    else:
        return gcd(a % b, b)

Failing test summary:
E   RecursionError: maximum recursion depth exceeded in comparison

Return the complete corrected program in a single ```python block. No explanation.
````

## B_C3  (`gcd|original|B_C3|buggy`, 227 tokens; example from: subsequences, example edit size: 1)

````text
You are fixing a bug in a Python program.
Here is an example of a bug fix from another program:
--- buggy ---
def subsequences(a, b, k):
    if k == 0:
        return []
    ret = []
    for i in range(a, b + 1 - k):
        ret.extend(([i] + rest for rest in subsequences(i + 1, b, k - 1)))
    return ret
--- fixed ---
def subsequences(a, b, k):
    if k == 0:
        return [[]]
    ret = []
    for i in range(a, b + 1 - k):
        ret.extend(([i] + rest for rest in subsequences(i + 1, b, k - 1)))
    return ret
Program to fix:
def gcd(a, b):
    if b == 0:
        return a
    else:
        return gcd(a % b, b)

Failing test summary:
E   RecursionError: maximum recursion depth exceeded in comparison

Return the complete corrected program in a single ```python block. No explanation.
````

## B_NT  (`gcd|original|B_NT|buggy`, 227 tokens; example from: -, example edit size: -)

````text
You are fixing a bug in a Python program.
Here is some text:
--- text ---
Wind dries the soil and the leaves of plants. A hedge or a fence on the side of the prevailing wind can shelter a garden and help plants grow more evenly. A hedge filters the wind and slows it, while a solid wall can create swirling gusts on the sheltered side. Tall plants such as runner beans, sunflowers and dahlias need stakes or canes in windy places. Young trees are often tied to a short stake for their first two or three years, until their roots are firmly anchored. Sunlight is the energy source for every green plant. Leaves capture light and use it to turn water and carbon dioxide into sugars, releasing oxygen as they do so. Most vegetables need at least six
Program to fix:
def gcd(a, b):
    if b == 0:
        return a
    else:
        return gcd(a % b, b)

Failing test summary:
E   RecursionError: maximum recursion depth exceeded in comparison

Return the complete corrected program in a single ```python block. No explanation.
````

## B_KEEP  (`gcd|original|B_KEEP|buggy`, 86 tokens; example from: -, example edit size: -)

````text
You are fixing a bug in a Python program.
Program to fix:
def gcd(a, b):
    if b == 0:
        return a
    else:
        return gcd(a % b, b)

Failing test summary:
E   RecursionError: maximum recursion depth exceeded in comparison

Keep as much of the original code as possible.
Return the complete corrected program in a single ```python block. No explanation.
````

## S_ZERO  (`gcd|original|S_ZERO|buggy`, 228 tokens; example from: subsequences, example edit size: 0)

````text
You are fixing a bug in a Python program.
Here is an example of a bug fix from another program:
--- buggy ---
def subsequences(a, b, k):
    if k == 0:
        return [[]]
    ret = []
    for i in range(a, b + 1 - k):
        ret.extend(([i] + rest for rest in subsequences(i + 1, b, k - 1)))
    return ret
--- fixed ---
def subsequences(a, b, k):
    if k == 0:
        return [[]]
    ret = []
    for i in range(a, b + 1 - k):
        ret.extend(([i] + rest for rest in subsequences(i + 1, b, k - 1)))
    return ret
Program to fix:
def gcd(a, b):
    if b == 0:
        return a
    else:
        return gcd(a % b, b)

Failing test summary:
E   RecursionError: maximum recursion depth exceeded in comparison

Return the complete corrected program in a single ```python block. No explanation.
````

## S_ONE  (`gcd|original|S_ONE|buggy`, 227 tokens; example from: subsequences, example edit size: 1)

````text
You are fixing a bug in a Python program.
Here is an example of a bug fix from another program:
--- buggy ---
def subsequences(a, b, k):
    if k == 0:
        return []
    ret = []
    for i in range(a, b + 1 - k):
        ret.extend(([i] + rest for rest in subsequences(i + 1, b, k - 1)))
    return ret
--- fixed ---
def subsequences(a, b, k):
    if k == 0:
        return [[]]
    ret = []
    for i in range(a, b + 1 - k):
        ret.extend(([i] + rest for rest in subsequences(i + 1, b, k - 1)))
    return ret
Program to fix:
def gcd(a, b):
    if b == 0:
        return a
    else:
        return gcd(a % b, b)

Failing test summary:
E   RecursionError: maximum recursion depth exceeded in comparison

Return the complete corrected program in a single ```python block. No explanation.
````

## S_WIDE  (`gcd|original|S_WIDE|buggy`, 237 tokens; example from: subsequences, example edit size: 4)

````text
You are fixing a bug in a Python program.
Here is an example of a bug fix from another program:
--- buggy ---
def subsequences(a, b, k):
    if k == 0:
        return []
    ret = []
    for i in range(a, b + 1 - k):
        ret.extend(([i] + rest for rest in subsequences(i + 1, b, k - 1)))
    return ret
--- fixed ---
def subsequences(a, b, k):
    if k == 0:
        result = [[]]
        return result
    ret = []
    for i in range(a, b + 1 - k):
        ret.extend(([i] + rest for rest in subsequences(i + 1, b, k - 1)))
    result = ret
    return result
Program to fix:
def gcd(a, b):
    if b == 0:
        return a
    else:
        return gcd(a % b, b)

Failing test summary:
E   RecursionError: maximum recursion depth exceeded in comparison

Return the complete corrected program in a single ```python block. No explanation.
````

## S_STYLE  (`gcd|original|S_STYLE|buggy`, 247 tokens; example from: subsequences, example edit size: 1)

````text
You are fixing a bug in a Python program.
Here is an example of a bug fix from another program:
--- buggy ---
def subsequences(a, b, k):
    if k == 0:
        result = []
        return result
    ret = []
    for i in range(a, b + 1 - k):
        ret.extend(([i] + rest for rest in subsequences(i + 1, b, k - 1)))
    result = ret
    return result
--- fixed ---
def subsequences(a, b, k):
    if k == 0:
        result = [[]]
        return result
    ret = []
    for i in range(a, b + 1 - k):
        ret.extend(([i] + rest for rest in subsequences(i + 1, b, k - 1)))
    result = ret
    return result
Program to fix:
def gcd(a, b):
    if b == 0:
        return a
    else:
        return gcd(a % b, b)

Failing test summary:
E   RecursionError: maximum recursion depth exceeded in comparison

Return the complete corrected program in a single ```python block. No explanation.
````

## A_C0  (`gcd|original|A_C0|buggy`, 58 tokens; example from: -, example edit size: -)

````text
You are fixing a bug in a Python program.
Program to fix:
def gcd(a, b):
    if b == 0:
        return a
    else:
        return gcd(a % b, b)

Return the complete corrected program in a single ```python block. No explanation.
````

## A_C0_correct  (`gcd|original|A_C0|correct`, 58 tokens; example from: -, example edit size: -)

````text
You are fixing a bug in a Python program.
Program to fix:
def gcd(a, b):
    if b == 0:
        return a
    else:
        return gcd(b, a % b)

Return the complete corrected program in a single ```python block. No explanation.
````

## A_C3  (`gcd|original|A_C3|buggy`, 209 tokens; example from: subsequences, example edit size: 1)

````text
You are fixing a bug in a Python program.
Here is an example of a bug fix from another program:
--- buggy ---
def subsequences(a, b, k):
    if k == 0:
        return []
    ret = []
    for i in range(a, b + 1 - k):
        ret.extend(([i] + rest for rest in subsequences(i + 1, b, k - 1)))
    return ret
--- fixed ---
def subsequences(a, b, k):
    if k == 0:
        return [[]]
    ret = []
    for i in range(a, b + 1 - k):
        ret.extend(([i] + rest for rest in subsequences(i + 1, b, k - 1)))
    return ret
Program to fix:
def gcd(a, b):
    if b == 0:
        return a
    else:
        return gcd(a % b, b)

Return the complete corrected program in a single ```python block. No explanation.
````

## A_C3_correct  (`gcd|original|A_C3|correct`, 209 tokens; example from: subsequences, example edit size: 1)

````text
You are fixing a bug in a Python program.
Here is an example of a bug fix from another program:
--- buggy ---
def subsequences(a, b, k):
    if k == 0:
        return []
    ret = []
    for i in range(a, b + 1 - k):
        ret.extend(([i] + rest for rest in subsequences(i + 1, b, k - 1)))
    return ret
--- fixed ---
def subsequences(a, b, k):
    if k == 0:
        return [[]]
    ret = []
    for i in range(a, b + 1 - k):
        ret.extend(([i] + rest for rest in subsequences(i + 1, b, k - 1)))
    return ret
Program to fix:
def gcd(a, b):
    if b == 0:
        return a
    else:
        return gcd(b, a % b)

Return the complete corrected program in a single ```python block. No explanation.
````
