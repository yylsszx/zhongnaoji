#!/usr/bin/env python3
"""众脑纪造型补丁器：从 main 原版 index.html 出发，整段替换造型函数并做若干行内替换。

用法: python3 zn_patch.py <原版index.html> <补丁目录> <输出index.html>
每次都从原版重新生成，可反复迭代；任何一处替换目标找不到或出现多次都会报错退出。
函数范围用花括号配通确定（跳过字符串、模板字面量、注释），不依赖"下一个 function"之类的启发式。
"""
import sys, pathlib

src, pdir, out = sys.argv[1], pathlib.Path(sys.argv[2]), sys.argv[3]
text = pathlib.Path(src).read_text(encoding="utf-8")

def func_end(text, start):
    """从 `function name(` 起找到函数体的匹配右花括号下标（含）。"""
    i = text.index("{", start)
    depth, n = 0, len(text)
    while i < n:
        c = text[i]
        if c in "'\"":
            j = i + 1
            while text[j] != c:
                j += 2 if text[j] == "\\" else 1
            i = j + 1
        elif c == "`":
            i += 1
            while text[i] != "`":
                if text[i] == "\\":
                    i += 2
                elif text[i] == "$" and text[i + 1] == "{":   # 模板插值按嵌套括号跳过
                    d = 1; i += 2
                    while d:
                        d += (text[i] == "{") - (text[i] == "}"); i += 1
                else:
                    i += 1
            i += 1
        elif text.startswith("//", i):
            i = text.index("\n", i)
        elif text.startswith("/*", i):
            i = text.index("*/", i) + 2
        elif c == "{":
            depth += 1; i += 1
        elif c == "}":
            depth -= 1; i += 1
            if depth == 0:
                return i
        else:
            i += 1
    sys.exit("花括号未闭合")

def replace_function(name, code):
    global text
    key = f"\nfunction {name}("
    if text.count(key) != 1:
        sys.exit(f"[function {name}] 期望 1 处，找到 {text.count(key)} 处")
    start = text.index(key) + 1
    end = func_end(text, start)
    rest = text[end:text.index("\n", end)]
    if rest.strip():
        sys.exit(f"[function {name}] 函数右括号之后同一行还有代码: {rest[:60]!r}")
    old_lines = text[start:end].count("\n") + 1
    new = code.strip("\n")
    text = text[:start] + new + text[end:]
    print(f"  {name}: 原 {old_lines} 行 -> {new.count(chr(10)) + 1} 行")

def sub(old, new, label):
    global text
    n = text.count(old)
    if n != 1:
        sys.exit(f"[{label}] 期望 1 处，找到 {n} 处")
    text = text.replace(old, new)

# ---- 整函数替换 ----
for fn in ["ship", "beast", "house", "tree", "landmark", "town"]:
    f = pdir / f"{fn}.js"
    if f.exists():
        replace_function(fn, f.read_text(encoding="utf-8"))

# ---- 行内替换：新增物种 + 渲染调用 ----
S = [
 ("['鱼',[0]],['鸟',[1,2,4,5]]];",
  "['鱼',[0]],['鸟',[1,2,4,5]],['兔',[1,2,4]],['野猪',[1,2]]];", "SP 物种表"),
 ("const k=rnd()*W*H|0,sp=rnd()*6|0;", "const k=rnd()*W*H|0,sp=rnd()*SP.length|0;", "spawnFauna 随机物种"),
 ("const prey=fauna.find(q=>q.sp<2&&q.n>1&&Math.abs(q.x-a.x)<4&&Math.abs(q.y-a.y)<4)", "const prey=fauna.find(q=>(q.sp<2||q.sp===6)&&q.n>1&&Math.abs(q.x-a.x)<6&&Math.abs(q.y-a.y)<6)", "wild 兔子可被捕食+搜索半径4→6"),
 ("else a.n+=a.n*(1-a.n/12)*.1;", "else a.n+=a.n*(1-a.n/12)*(a.sp===6?.16:.1);", "wild 兔子繁殖更快"),
 ("if(prey){prey.n-=.5;a.n+=.2}else a.n-=.06}", "if(prey){prey.n-=.5;a.n+=.32}else a.n-=.04}", "wild 捕食收益/挨饿损耗"),
 ("if(c){const take=a.n*.04;a.n-=take;c.game=(c.game||0)+take*(hunter?1:4);", "if(c){const take=a.n*(hunter?.01:.04);a.n-=take;c.game=(c.game||0)+take*(hunter?1:4);", "wild 捕食者在领土上损耗降低"),
 ("if(a.n>10&&fauna.length<340&&rnd()<.1){a.n/=2;fauna.push({...a})}", "if(a.n>10&&fauna.length<352&&rnd()<.1){a.n/=2;fauna.push({...a})}", "wild 繁殖上限放宽"),
 ("fauna=fauna.filter(a=>a.n>=1);if(fauna.length<140)spawnFauna(160)}", "fauna=fauna.filter(a=>a.n>=1);if(fauna.length<140)spawnFauna(160);if(fauna.filter(a=>a.sp===2||a.sp===3).length<10&&t%6===0)for(let i=0;i<20;i++){const k=rnd()*W*H|0,sp=rnd()<.6?2:3;if(!own[k]&&SP[sp][1].includes(land[k])){fauna.push({x:k%W,y:k/W|0,sp,n:5+rnd()*4});break}}}", "wild 捕食者稀少时补充"),
 ("const ok=[0,1,2,3,4,5].filter(i=>SP[i][1].includes(land[k]));",
  "const ok=Array.from({length:SP.length},(_,i)=>i).filter(i=>SP[i][1].includes(land[k]));", "devClick 放生物种范围"),
 # 陆地商队：圆角矩形 -> 马车
 ("g.fillStyle=col;g.strokeStyle='#0d1826';g.beginPath();g.roundRect(X-q,Y-q*.7,q*2,q*1.4,2);g.fill();g.stroke()}",
  "if(z<4.5){g.fillStyle=col;g.strokeStyle=\"#0d1826\";g.beginPath();g.roundRect(X-q,Y-q*.7,q*2,q*1.4,2);g.fill();g.stroke()}else cart(g,X,Y+q*.3,Math.min(7,z*.9),hsl(civ(v.c)),v.to.x>=v.x?1:-1,now,col)}", "陆地商队改马车"),
 # 海上载具按时代
 ("if(a.ship){ship(g,X,Y,z>=5?z*3:r*1.5,hsl(c));", "if(a.ship){ship(g,X,Y,z>=5?z*3:r*1.5,hsl(c),Math.min(3,(civ(a.c).tech[3]/3|0)));", "军队船只时代"),
 ("if(!cell(v)){ship(g,X,Y,q*1.6,col);continue}", "if(!cell(v)){ship(g,X,Y,q*1.6,col,1);continue}", "商队船只"),
 ("z*(z>=5?.66:1),now,a.x+i*1.7)", "z*(z>=5?.5:1),now,a.x+i*1.7)", "动物缩放系数"),
]
for old, new, label in S:
    sub(old, new, label)

cart = pdir / "cart.js"
if cart.exists():
    key = "\nfunction haul(){"
    if text.count(key) != 1:
        sys.exit("[cart 插入点] 未找到唯一位置")
    text = text.replace(key, "\n" + cart.read_text(encoding="utf-8").strip("\n") + key)

pathlib.Path(out).write_text(text, encoding="utf-8")
print(f"patched -> {out}: {text.count(chr(10)) + 1} lines, {len(text.encode('utf-8'))} bytes")
