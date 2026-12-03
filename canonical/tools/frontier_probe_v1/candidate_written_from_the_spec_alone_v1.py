"""Candidate A: a typical frontier-model style solution, written from the spec alone."""
import re

def flatten_dict(d, parent=""):
    out = {}
    for k, v in d.items():
        key = f"{parent}.{k}" if parent else str(k)
        if isinstance(v, dict):
            out.update(flatten_dict(v, key))
        else:
            out[key] = v
    return out

def deep_merge(a, b):
    out = dict(a)
    for k, v in b.items():
        if k in out and isinstance(out[k], dict) and isinstance(v, dict):
            out[k] = deep_merge(out[k], v)
        else:
            out[k] = v
    return out

def moving_average(xs, n):
    xs = list(xs)
    for i in range(len(xs)):
        window = xs[max(0, i - n + 1): i + 1]
        yield sum(window) / len(window)

class LRUCache:
    def __init__(self, cap):
        self.cap = cap
        self.d = {}
        self.order = []
    def put(self, k, v):
        if k in self.d:
            self.order.remove(k)
        self.d[k] = v
        self.order.append(k)
        while len(self.d) > self.cap:
            old = self.order.pop(0)
            del self.d[old]
    def get(self, k):
        if k not in self.d:
            return None
        self.order.remove(k)
        self.order.append(k)
        return self.d[k]

def roman(n):
    if not 0 < n < 4000:
        raise ValueError(n)
    table = [(1000,"M"),(900,"CM"),(500,"D"),(400,"CD"),(100,"C"),(90,"XC"),
             (50,"L"),(40,"XL"),(10,"X"),(9,"IX"),(5,"V"),(4,"IV"),(1,"I")]
    out = ""
    for v, s in table:
        while n >= v:
            out += s
            n -= v
    return out

def levenshtein(a, b):
    prev = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        cur = [i]
        for j, cb in enumerate(b, 1):
            cur.append(min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (ca != cb)))
        prev = cur
    return prev[-1]

def chunked(iterable, n):
    if n < 1:
        raise ValueError("n must be at least 1")
    buf = []
    for item in iterable:
        buf.append(item)
        if len(buf) == n:
            yield buf
            buf = []
    if buf:
        yield buf

def balanced(s):
    pairs = {")": "(", "]": "[", "}": "{"}
    stack = []
    for ch in s:
        if ch in "([{":
            stack.append(ch)
        elif ch in pairs:
            if not stack or stack.pop() != pairs[ch]:
                return False
    return not stack

def group_by(items, key):
    out = {}
    for item in items:
        out.setdefault(key(item), []).append(item)
    return out

def tokenize_words(s):
    return [w.lower() for w in re.split(r"[^A-Za-z]+", s) if w]

def stable_unique(xs):
    seen = set()
    out = []
    for x in xs:
        if x not in seen:
            seen.add(x)
            out.append(x)
    return out

def look_and_say(n):
    s = "1"
    for _ in range(n - 1):
        out = []
        i = 0
        while i < len(s):
            j = i
            while j < len(s) and s[j] == s[i]:
                j += 1
            out.append(str(j - i) + s[i])
            i = j
        s = "".join(out)
    return s
