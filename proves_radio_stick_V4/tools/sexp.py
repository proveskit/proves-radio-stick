"""Minimal KiCad s-expression reader/writer shared by the V4 tools."""
import re

TOK = re.compile(r'\(|\)|"(?:[^"\\]|\\.)*"|[^\s()]+')


def parse(s):
    st = [[]]
    for m in TOK.finditer(s):
        t = m.group()
        if t == '(':
            st.append([])
        elif t == ')':
            x = st.pop(); st[-1].append(x)
        else:
            st[-1].append(t)
    return st[0][0]


def dump(x, ind=0):
    head = [e for e in x if not isinstance(e, list)]
    kids = [e for e in x if isinstance(e, list)]
    s = '\t' * ind + '(' + ' '.join(head)
    if not kids:
        return s + ')'
    return s + '\n' + '\n'.join(dump(k, ind + 1) for k in kids) + '\n' + '\t' * ind + ')'


def find(x, key): return [e for e in x if isinstance(e, list) and e and e[0] == key]
def get(x, key):
    r = find(x, key); return r[0] if r else None
def unq(s): return s[1:-1] if s.startswith('"') else s
def q(s): return '"' + s + '"'
