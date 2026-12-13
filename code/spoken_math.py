"""How a formula is said out loud, and how the TTS is kept away from raw notation.

A TTS model reads the characters it is given. Handed ``δ_k(y)`` it guesses: the
Greek letter may be spelled as an English letter, the underscore may be read as
"下划线" or skipped, and ``f(x-y)`` may come out as "f x 减 y" with the parentheses
gone. The viewer hears a different formula from the one on screen.

Two things fix that, and both live here so every lesson gets them.

1. ``spoken(text)`` rewrites notation into how a teacher says it in Chinese:
   ``δ_k`` → ``δ k`` (subscript spoken as "下标 k"), ``ε`` → ``伊普西龙``,
   ``f(x)`` → ``f 括号 x 括号``. It runs on the way into the TTS and on nothing
   else: captions, the SRT and the review workbench keep the notation.

2. ``speech_check`` reports notation the rewrite does not know, so a new symbol
   cannot slip through unspoken. The gate fails the build; the fix is a rule here.

A lesson may override a reading with ``"spoken": {"δ_k": "德尔塔 k"}``. Per-lesson
readings win over the defaults.
"""
from __future__ import annotations

import re

# Read in order; the first match wins. Longer keys first so ``x̃`` is handled
# before ``x`` and ``\\leq`` before ``\\l``.
GREEK = {
    "α": "阿尔法", "β": "贝塔", "γ": "伽马", "δ": "德尔塔", "ε": "伊普西龙",
    "ϵ": "伊普西龙", "ζ": "泽塔", "η": "伊塔", "θ": "西塔", "ι": "约塔",
    "κ": "卡帕", "λ": "拉姆达", "μ": "缪", "ν": "纽", "ξ": "克西", "π": "派",
    "ρ": "柔", "σ": "西格玛", "τ": "陶", "υ": "宇普西龙", "φ": "斐",
    "ϕ": "斐", "χ": "希", "ψ": "普西", "ω": "欧米伽",
    "Γ": "大写伽马", "Δ": "大写德尔塔", "Θ": "大写西塔", "Λ": "大写拉姆达",
    "Σ": "大写西格马", "Φ": "大写斐", "Ψ": "大写普西", "Ω": "大写欧米伽",
}

# Symbols a Chinese lecturer names in words rather than reads as a character.
SYMBOL = {
    # An arrow between spaces is a map ("ℝⁿ 映到 ℂ"); "趋于" belongs to a limit,
    # which a lesson writes out or overrides.
    "∞": "无穷", "→": "映到", "⟶": "趋于", "↦": "映到", "≤": "小于等于",
    "⩽": "小于等于", "≥": "大于等于", "⩾": "大于等于", "≠": "不等于",
    "≈": "约等于", "⊂": "包含于", "⊆": "包含于", "∈": "属于", "∉": "不属于",
    "∪": "并", "∩": "交", "∅": "空集", "∘": "复合", "∗": "卷积", "×": "乘以",
    "·": "乘以", "±": "正负", "′": "导数", "⁻": "负", "∫": "积分",
    "∑": "求和", "∏": "连乘", "∂": "偏导", "∇": "纳布拉", "…": "省略号",
    "⋯": "省略号", "‖": "范数", "∧": "且", "∨": "或", "¬": "非", "⇒": "推出",
    "⇔": "等价于", "∀": "任意", "∃": "存在", "∼": "等价于", "≃": "近似等于",
    "≡": "恒等于", "⊕": "直和", "⊗": "张量积",
}

# LaTeX commands that reach speech when a lesson quotes notation with backslashes.
LATEX = {
    "frac": "分之", "dfrac": "分之", "tfrac": "分之", "perp": "垂直于",
    "parallel": "平行于", "sim": "等价于", "propto": "正比于", "sqcap": "交",
    "varepsilon": "伊普西龙", "epsilon": "伊普西龙", "delta": "德尔塔", "eta": "伊塔",
    "gamma": "伽马", "lambda": "拉姆达", "mu": "缪", "nu": "纽", "phi": "斐",
    "varphi": "斐", "psi": "普西", "omega": "欧米伽", "sigma": "西格马", "theta": "西塔",
    "alpha": "阿尔法", "beta": "贝塔", "rho": "柔", "tau": "陶", "xi": "克西",
    "zeta": "泽塔", "kappa": "卡帕", "chi": "希", "pi": "派",
    "infty": "无穷", "leq": "小于等于", "le": "小于等于", "geq": "大于等于",
    "ge": "大于等于", "neq": "不等于", "ne": "不等于", "approx": "约等于",
    "subset": "包含于", "subseteq": "包含于", "in": "属于", "notin": "不属于",
    "cup": "并", "cap": "交", "emptyset": "空集", "circ": "复合", "ast": "卷积",
    "star": "卷积", "times": "乘以", "cdot": "乘以", "pm": "正负",
    "int": "积分", "sum": "求和", "prod": "连乘", "partial": "偏导",
    "nabla": "纳布拉", "ldots": "省略号", "cdots": "省略号", "forall": "任意",
    "exists": "存在", "to": "趋于", "rightarrow": "趋于", "longrightarrow": "趋于",
    "mapsto": "映到", "implies": "推出", "iff": "等价于", "sim": "等价于",
    "cong": "全等", "equiv": "恒等于", "oplus": "直和", "otimes": "张量积",
    "mathbb": "", "mathbf": "", "mathrm": "", "mathcal": "", "mathfrak": "",
    "operatorname": "", "text": "", "left": "", "right": "", "bigl": "", "bigr": "",
    "Bigl": "", "Bigr": "", "big": "", "Big": "", "quad": "，", "qquad": "，",
    "displaystyle": "", "limits": "", "nolimits": "", "sup": "上确界",
    "inf": "下确界", "max": "最大值", "min": "最小值", "lim": "极限",
    "log": "对数", "ln": "自然对数", "exp": "指数", "sin": "正弦", "cos": "余弦",
    "tan": "正切", "det": "行列式", "dim": "维数", "ker": "核", "arg": "辐角",
    "setminus": "去掉", "complement": "补集", "overline": "", "underline": "",
    "hat": "", "tilde": "", "bar": "", "vec": "", "dot": "", "ddot": "",
}

LATEX_SCRIPT = {"^{": ("的 ", " 次方"), "_{": ("下标 ", "")}

DIGIT = {"⁰": "零", "¹": "一", "²": "平方", "³": "立方", "⁴": "四次方", "⁵": "五次方",
         "⁶": "六次方", "⁷": "七次方", "⁸": "八次方", "⁹": "九次方"}

# ``R^n`` / ``ℝⁿ``: the space a function lives on.
# Whole-phrase readings, matched before the character rules.
PHRASE = {
    "ℝⁿ": "R n", "ℝ^n": "R n", "ℝ^{n}": "R n", "R^n": "R n", "R^{n}": "R n",
    "ℂⁿ": "C n", "ℂ^n": "C n", "ℕⁿ": "N n", "ℝ^d": "R d", "ℝ^{d}": "R d",
    "C^∞": "C 无穷", "C^{∞}": "C 无穷", "C∞": "C 无穷", "C^{\\infty}": "C 无穷",
    "C^k": "C k", "C^0": "C 零", "C_c^∞": "C c 无穷", "L^p": "L p", "L^2": "L 二",
    "ℓ^p": "小 L p", "𝓓": "测试函数空间", "𝒮": "速降函数空间",
}
SPACE = {"ℝⁿ": "R n", "ℝ^n": "R n", "ℝ": "R", "ℂⁿ": "C n", "ℂ": "C", "ℕ": "N",
         "ℤ": "Z", "ℚ": "Q", "ᵏ": " k", "ⁿ": " n", "ⁱ": " i", "ʲ": " j"}

UPPER = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"
LOWER = "abcdefghijklmnopqrstuvwxyz"

# Notation the rewrite does not recognise. If any of these survive ``spoken()``,
# the TTS is about to guess, and the build stops with the shot that caused it.
UNHANDLED = re.compile(r"[\\_^{}^*∑∏∫∂∇≤≥≠≈⊂⊆∈∪∩∀∃‖]|(?<![A-Za-z])[δνηε](?![A-Za-z])")


def _read_script(text: str, pos: int):
    """Read a ``{...}`` group that starts at ``pos``; return (content, end)."""
    depth, index = 0, pos
    while index < len(text):
        if text[index] == "{":
            depth += 1
        elif text[index] == "}":
            depth -= 1
            if depth == 0:
                return text[pos + 1:index], index + 1
        index += 1
    return text[pos + 1:], len(text)


def _read_script(text: str, pos: int):
    """Read a ``{...}`` group that starts at ``pos``; return (content, end)."""
    depth, index = 0, pos
    while index < len(text):
        if text[index] == "{":
            depth += 1
        elif text[index] == "}":
            depth -= 1
            if depth == 0:
                return text[pos + 1:index], index + 1
        index += 1
    return text[pos + 1:], len(text)


def _plain_math(text: str) -> str:
    """Rewrite LaTeX commands and the operator characters into words.

    Order matters. Commands go first (``\\geq`` is one token, ``>`` is not in it);
    then ``^{..}``/``_{..}`` groups, innermost first; then the bare ``^``/``_``
    scripts. Greek letters are translated only after that, so ``δ_k`` is still
    two tokens (letter, script) when the script rule looks at it.
    """
    out = text
    index = 0
    while index < len(out):
        char = out[index]
        if char == "\\":
            match = re.match(r"\\([A-Za-z]+)", out[index:])
            if match:
                name = match.group(1)
                out = out[:index] + LATEX.get(name, " " + name + " ") + out[index + match.end():]
                continue
            out = out[:index] + " " + out[index + 2 if index + 1 < len(out) and out[index + 1] in ",;!? " else index + 1:]
        elif char in "^_" and index + 1 < len(out) and out[index + 1] == "{":
            content, end = _read_script(out, index + 1)
            head, tail = LATEX_SCRIPT[char + "{"]
            out = out[:index] + head + _plain_math(content) + tail + out[end:]
            index += len(head) + len(content) + len(tail)
        index += 1

    # Readings that are phrases rather than characters: ℂ/ℝⁿ as a space, C^∞ as
    # the smoothness class. These run before the generic script rules because the
    # generic rule cannot know that C^∞ is "C 无穷" and not "C 的无穷次方".
    for source, target in PHRASE.items():
        out = out.replace(source, target)

    # x^2 → x 的平方 ; x^n → x 的 n 次方 ; δ_k → δ 下标 k
    # The base is one letter, a Greek letter, a Greek word already translated
    # (德尔塔), or a closing bracket: B_{δ/2}(0)^c.
    BASE = r"(?:[A-Za-zα-ωΑ-Ωδνηϵ]|德尔塔|伊塔|伊普西龙|伽马|拉姆达|阿尔法|贝塔|西格马|欧米伽|斐|普西|柔|陶|\))"
    brace = re.compile(r"(" + BASE + r")(?:\^|\^)\{([^{}]*)\}")
    index = re.compile(r"(" + BASE + r")[\^_]([0-9A-Za-z∞])")

    def sup(match):
        base, script = match.group(1), match.group(2)
        if script == "2":
            return f"{base}的平方"
        if script == "3":
            return f"{base}的立方"
        return f"{base}的 {script} 次方"

    def sub(match):
        return f"{match.group(1)} 下标 {match.group(2)}"

    for _ in range(12):  # nested scripts, innermost group first
        replaced = brace.sub(lambda m: sup(m) if "^" in m.group(0)[:len(m.group(1)) + 2] else sub(m), out)
        if replaced == out:
            break
        out = replaced
    out = index.sub(lambda m: sup(m) if "^" in m.group(0)[len(m.group(1)):len(m.group(1)) + 1] else sub(m), out)

    # Operators and relations. A leading/trailing ``|`` is an absolute value bar.
    out = out.replace("−", " 减 ").replace("-", " 减 ")
    out = out.replace("+", " 加 ").replace("=", " 等于 ")
    out = out.replace("<", " 小于 ").replace(">", " 大于 ")
    out = out.replace("/", " 比上 ").replace("!", " 阶乘 ")
    out = out.replace("|", " 绝对值 ")
    return out


def spoken(text: str, overrides: dict | None = None) -> str:
    """Rewrite notation in ``text`` into how it is said in a Chinese lecture."""
    if not text:
        return text
    out = text
    for source, target in sorted((overrides or {}).items(), key=lambda kv: -len(kv[0])):
        out = out.replace(source, target)

    # A year is written in Arabic numerals everywhere a reader sees it (script,
    # captions, boards) and read digit by digit: 1950年 → 一九五零年. Only a
    # four-digit number directly followed by 年 is a year, so 1950 in a formula
    # is left alone.
    digits = "零一二三四五六七八九"
    out = re.sub(r"(?<!\d)(?:1\d{3}|20\d{2})(?=年)",
                 lambda m: "".join(digits[int(d)] for d in m.group(0)), out)

    for source, target in SPACE.items():
        out = out.replace(source, target)
    for source, target in DIGIT.items():
        out = out.replace(source, target)

    out = _plain_math(out)

    for source, target in SYMBOL.items():
        out = out.replace(source, target)
    for source, target in GREEK.items():
        out = out.replace(source, target)
    out = out.replace("x̃", "x 拔")

    # Function calls: f(x) → f 括号 x 括号. The argument was already rewritten,
    # so f(x-y) reads "f 括号 x 减 y 括号".
    pattern = re.compile(r"([A-Za-z])\(([^()]*)\)")
    while True:
        replaced = pattern.sub(lambda m: f"{m.group(1)} 括号 {m.group(2)} 括号", out)
        if replaced == out:
            break
        out = replaced
    out = out.replace("(", " 括号 ").replace(")", " 括号 ")
    out = out.replace("{", " ").replace("}", " ")

    out = re.sub(r"\s+", " ", out).strip()
    # Chinese punctuation keeps its place; no space before it, a space after it.
    out = re.sub(r"\s+([，。：；、？！])", r"\1", out)
    out = re.sub(r"([，。：；、？！])(?=[^\s])", r"\1 ", out)
    # A Latin letter next to Chinese needs a space so the TTS treats it as a word.
    out = re.sub(r"(?<=[\u4e00-\u9fff])(?=[A-Za-z])|(?<=[A-Za-z])(?=[\u4e00-\u9fff])", " ", out)
    return out


# A LaTeX command the rewrite does not know. ``spoken`` leaves it as its bare name
# ("frac a b"), which the TTS then reads as an English word — the viewer hears a
# command that has nothing to do with the mathematics on screen.
UNKNOWN_COMMAND = re.compile(r"\b([A-Za-z]+)\b")


def unknown_commands(text: str, overrides: dict | None = None) -> list[str]:
    """Backslash commands in ``text`` that no reading table covers."""
    known = set(LATEX) | set(LATEX_SCRIPT)
    found = []
    for match in re.finditer(r"\\([A-Za-z]+)", text):
        name = match.group(1)
        if name not in known and not any(name in key for key in (overrides or {})):
            found.append("\\" + name)
    return sorted(set(found))


def speech_check(text: str, overrides: dict | None = None) -> list[str]:
    """Notation in ``text`` that ``spoken`` would pass to the TTS unread."""
    rewritten = spoken(text, overrides)
    found = {match.group(0) for match in UNHANDLED.finditer(rewritten)}
    found.update(unknown_commands(text, overrides))
    return sorted(found)
