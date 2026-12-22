"""Make the voice read cleanly.

The script keeps digits (so the number checker can prove every number), and this module rewrites
the text ONLY for the voice, after the check:
  Arabic : numbers become Egyptian-Arabic words ("51,440" -> "واحد وخمسين ألف وربعمية وأربعين"),
           prices become pounds + piasters, billions become "عشرة مليار وتلتمية مليون",
           English names/tickers become Arabic letter names, tricky words get vowel marks.
  English: tickers are spelled (E G X 30), "Co./SAE/Mln/bln/EGP 12.80 / Share" are expanded,
           "95.00" -> "95", dates read naturally.
"""
import re

# ---------------------------------------------------------------- Arabic numbers (Egyptian)
ONES = ["صفر", "واحد", "اتنين", "تلاتة", "أربعة", "خمسة", "ستة", "سبعة", "تمانية", "تسعة", "عشرة",
        "حداشر", "اتناشر", "تلتاشر", "أربعتاشر", "خمستاشر", "ستاشر", "سبعتاشر", "تمنتاشر", "تسعتاشر"]
TENS = {2: "عشرين", 3: "تلاتين", 4: "أربعين", 5: "خمسين", 6: "ستين", 7: "سبعين", 8: "تمانين", 9: "تسعين"}
HUND = {1: "مية", 2: "ميتين", 3: "تلتمية", 4: "ربعمية", 5: "خمسمية", 6: "ستمية", 7: "سبعمية", 8: "تمنمية", 9: "تسعمية"}
THOUS_SMALL = {3: "تلات تلاف", 4: "أربع تلاف", 5: "خمس تلاف", 6: "ست تلاف", 7: "سبع تلاف",
               8: "تمن تلاف", 9: "تسع تلاف", 10: "عشر تلاف"}


def _u1000(n):
    h, r = divmod(n, 100)
    parts = []
    if h:
        parts.append(HUND[h])
    if r:
        if r < 20:
            parts.append(ONES[r])
        else:
            t, u = divmod(r, 10)
            parts.append(f"{ONES[u]} و{TENS[t]}" if u else TENS[t])
    return " و".join(parts)


def _group(n, one, two, word):
    if n == 1:
        return one
    if n == 2:
        return two
    return f"{_u1000(n) if n < 1000 else ar_int(n)} {word}"


def ar_int(n, top=None):
    """integer -> Egyptian Arabic words. top=k keeps only the k largest non-zero groups."""
    n = int(n)
    if n == 0:
        return ONES[0]
    if n < 0:
        return "سالب " + ar_int(-n, top)
    if 2000 <= n <= 2099 and top is None:            # years: ألفين ستة وعشرين
        r = n - 2000
        return "ألفين" + (" " + _u1000(r) if r else "")
    groups = []
    for size, one, two, word in ((10 ** 12, "تريليون", "اتنين تريليون", "تريليون"),
                                 (10 ** 9, "مليار", "اتنين مليار", "مليار"),
                                 (10 ** 6, "مليون", "اتنين مليون", "مليون")):
        q, n = divmod(n, size)
        if q:
            groups.append(_group(q, one, two, word))
    q, n = divmod(n, 1000)
    if q:
        groups.append("ألف" if q == 1 else "ألفين" if q == 2 else THOUS_SMALL.get(q) or f"{_u1000(q)} ألف")
    if n:
        groups.append(_u1000(n))
    if top:
        groups = groups[:top]
    return " و".join(groups)


def ar_decimal(s):
    """'1.44' -> واحد فاصل أربعة وأربعين ; '2.05' -> اتنين فاصل صفر خمسة ; '13.10' -> تلتاشر فاصل عشرة"""
    s = s.replace(",", "")
    if "." not in s:
        return ar_int(int(s))
    a, b = s.split(".")
    b = b.rstrip("0") if len(b) > 2 else b
    if not b or int(b) == 0:
        return ar_int(int(a or 0))
    if b.startswith("0"):
        frac = " ".join(ONES[int(c)] for c in b)
    else:
        b2 = b if len(b) == 2 else b + "0" if len(b) == 1 else b[:2]
        frac = ar_int(int(b2))
    return f"{ar_int(int(a or 0))} فاصل {frac}"


LETTERS_AR = {"A": "إيه", "B": "بي", "C": "سي", "D": "دي", "E": "إي", "F": "إف", "G": "جي", "H": "إتش",
              "I": "آي", "J": "جيه", "K": "كيه", "L": "إل", "M": "إم", "N": "إن", "O": "أو", "P": "بي",
              "Q": "كيو", "R": "آر", "S": "إس", "T": "تي", "U": "يو", "V": "في", "W": "دبليو", "X": "إكس",
              "Y": "واي", "Z": "زد"}


def ar_letters(word):
    return " ".join(LETTERS_AR.get(c, "") for c in word.upper() if c.isalpha())


# vowel marks / spellings the Egyptian voice gets wrong without help
AR_FIX = [
    # ElevenLabs Egyptian voices (20 Dec 2026): plain Egyptian spelling reads best; vowel marks made it worse
    ("الثلاثاء", "التلات"), ("الأربعاء", "الأربع"), ("الأحد", "الحد"), ("الاثنين", "الاتنين"),
    ("النهاردة", "النهارده"), ("إيجي إكس", "إي جي إكس"), ("ثلاثين", "تلاتين"),
    ("بـ", "ب"), ("EGX30", "إي جي إكس 30"), ("EGX70", "إي جي إكس 70"), ("الشورت سيلينج", "البيع على المكشوف"),
]

NUM = r"\d[\d,]*(?:\.\d+)?"


ARABIC_NUMBER_WORDS = True   # 20 Dec 2026: ElevenLabs reads Egyptian number words cleanly; digits came out wrong. Was: 2 Dec 2026: with Hamed, Mr Samra picked "the voice reads the digits itself" (sample C)


TASHKEEL_RE = re.compile("[\u064B-\u0652]")


def arabic(text):
    t = TASHKEEL_RE.sub("", text).replace("−", "-").replace("%", " في المية").replace("\u066a", " في المية")
    t = t.translate(str.maketrans("٠١٢٣٤٥٦٧٨٩٫٬", "0123456789.,"))
    t = re.sub(r"\b([A-Za-z])/([A-Za-z])\b", r"\1\2", t)   # P/E -> PE
    t = re.sub(r"\b(\d{1,2}):(\d{2})\b", _ar_time, t)   # 2:30 -> اتنين ونص, never "اتنين:تلاتين"
    if not ARABIC_NUMBER_WORDS:
        return _arabic_words_only(t)
    for a, b in AR_FIX:
        t = t.replace(a, b)
    # big money: 10.31 مليار -> عشرة مليار وتلتمية وعشرة مليون
    def big(m):
        v = float(m.group(1).replace(",", ""))
        mult = {"مليار": 1e9, "تريليون": 1e12, "مليون": 1e6}[m.group(2)]
        n = int(round(v * mult / (mult / 100))) * int(mult / 100)   # keep 2 decimals of precision
        return ar_int(n, top=2)
    t = re.sub(rf"({NUM})\s*(مليار|تريليون|مليون)", big, t)
    t = re.sub(r"(?<![\w])مليون مليون", "مليون", t)
    # prices: 9.83 جنيه -> تسعة جنيه وتلاتة وتمانين قرش
    def price(m):
        a, b = m.group(1).replace(",", "").split(".")
        pounds = ar_int(int(a)) + " جنيه" if int(a) else ""
        pia = int(b[:2].ljust(2, "0"))
        if not pia:
            return pounds or "صفر جنيه"
        return (pounds + " و" if pounds else "") + ar_int(pia) + " قرش"
    t = re.sub(r"(\d[\d,]*\.\d\d)(\s*و\s*)(?=\d[\d,]*\.\d\d\s*جنيه)", r"\1 جنيه\2", t)   # "بين 54.08 و54.22 جنيه"
    t = re.sub(r"(\d[\d,]*\.\d\d)\s*جنيه", price, t)
    # dollars per ounce etc: round to whole number when speaking
    t = re.sub(rf"({NUM})\s*دولار", lambda m: ar_int(round(float(m.group(1).replace(',', '')))) + " دولار", t)
    t = re.sub(NUM, lambda m: ar_decimal(m.group(0)), t)
    t = t.replace("واحد مليون", "مليون").replace("واحد مليار", "مليار")
    t = re.sub(r"(^|\s)واحد جنيه", r"\1جنيه", t)
    t = t.replace("عشرة سنين", "عشر سنين")
    # Latin words left in Arabic speech: tickers -> Arabic letter names; dotted domains dropped
    t = re.sub(r"\b[\w.-]+\.(com|net|org|eg)\b", "", t)
    t = re.sub(r"\b[A-Z]{2,6}\b", lambda m: ar_letters(m.group(0)), t)
    for a, b in AR_FIX:
        t = t.replace(a, b)
    return _ar_clean(re.sub(r"\s{2,}", " ", t).strip())


def _ar_time(m):
    h, mi = int(m.group(1)), int(m.group(2))
    h = ar_int(h)
    if mi == 0:
        return h
    if mi == 30:
        return h + " ونص"
    if mi == 15:
        return h + " وربع"
    return f"{h} و{ar_int(mi)} دقيقة"


def _ar_clean(t):
    """last pass so Mawardy never meets a symbol: slashes, leftover digits and Latin words become Arabic words"""
    t = re.sub(r"\s*/\s*", " على ", t)
    t = re.sub(r"\d+(?:\.\d+)?", lambda m: ar_decimal(m.group(0)), t)
    t = re.sub(r"[A-Za-z]+", lambda m: ar_letters(m.group(0).upper()) if len(m.group(0)) <= 6 else "", t)
    t = re.sub(r"(\S):(\S)", r"\1 \2", t)
    return re.sub(r"\s{2,}", " ", t).strip()


def _arabic_words_only(t):
    """digits stay as digits (the voice reads them); only names, tickers and tricky words are fixed"""
    t = re.sub(r"\b[\w.-]+\.(com|net|org|eg)\b", "", t)
    t = re.sub(r"\b[A-Z]{2,6}\b", lambda m: ar_letters(m.group(0)), t)
    for a, b in AR_FIX:
        t = t.replace(a, b)
    return re.sub(r"\s{2,}", " ", t).strip()


# ---------------------------------------------------------------- English
KEEP_WORDS = {"EGX", "EGP", "USD", "EUR", "IPO", "CBE", "IMF", "GDP", "CEO", "FM", "AI", "US", "UK", "UAE"}
EN_SUBS = [
    (r"\s*-\s?CIRA Education\b", ""), (r"Samad Misr-EGYFERT", "Samad Misr"), (r"Bank-Egypt\b", "Bank Egypt"),
    (r"\bP/E\b", "P E"), (r"\$(" + NUM + r")\s?m\b", r"\1 million dollars"), (r"\$(" + NUM + r")\s?(bn|b)\b", r"\1 billion dollars"),
    (r"\$(" + NUM + r")", r"\1 dollars"), (r"’", "'"),
    (r"\s+-\s+EGX\.?$", ""), (r"\s+-\s+EGX(?=[.;])", ""),
    (r"\bEGX\s?(30|70|100)\b", r"E G X \1"), (r"\bEGX\b", "E G X"),
    (r"\bEGP\s?(" + NUM + r")\s*(?:/|per)\s*[Ss]hare\b", r"\1 pounds per share"),
    (r"\bEGP\s?(" + NUM + r")\s*(bn|bln|billion)\b", r"\1 billion pounds"),
    (r"\bEGP\s?(" + NUM + r")\s*(mn|mln|million)\b", r"\1 million pounds"),
    (r"\bEGP\s?(" + NUM + r")\s*(tn|TN|trillion)\b", r"\1 trillion pounds"),
    (r"\bEGP\s?(" + NUM + r")", r"\1 pounds"),
    (r"(" + NUM + r")\s*(TN|tn)\b", r"\1 trillion"), (r"(" + NUM + r")\s*(bln|bn)\b", r"\1 billion"),
    (r"(" + NUM + r")\s*(mln|mn|Mln)\b", r"\1 million"),
    (r"\bMln\b", "million"), (r"\bbln\b", "billion"),
    (r"\bS\.?A\.?E\.?\b", ""), (r"\bCo\.(?=[\s,]|$)", ""), (r"\bInc\.?\b", ""),
    (r"\bUSD\b", "US dollar"), (r"\bEUR\b", "euro"), (r"\bCBE\b", "Central Bank of Egypt"),
    (r"\bIPO\b", "I P O"), (r"\bIMF\b", "I M F"), (r"\bEGP\b", "pounds"), (r"\bFM\b", "Foreign Minister"),
    (r"&", " and "), (r"\s/\s", " per "),
    (r"(\d)\.00\b", r"\1"),
    (r"−", "minus "),
]
MONTHS = "January February March April May June July August September October November December".split()


def _ordinal(n):
    n = int(n)
    return f"{n}{'th' if 11 <= n % 100 <= 13 else {1: 'st', 2: 'nd', 3: 'rd'}.get(n % 10, 'th')}"


def english(text):
    t = text
    # "Tuesday 1 December 2026" -> "Tuesday, December 1st, 2026"
    t = re.sub(r"\b(Sunday|Monday|Tuesday|Wednesday|Thursday|Friday|Saturday) (\d{1,2}) (" + "|".join(MONTHS) + r")( \d{4})?",
               lambda m: f"{m.group(1)}, {m.group(3)} {_ordinal(m.group(2))}" + (f",{m.group(4)}" if m.group(4) else ""), t)
    for a, b in EN_SUBS:
        t = re.sub(a, b, t)
    # stray tickers (HDBK) -> spelled letters
    t = re.sub(r"\b[A-Z]{3,6}\b", lambda m: m.group(0) if m.group(0) in KEEP_WORDS else " ".join(m.group(0)), t)
    t = re.sub(r"\s+([,.;])", r"\1", t)
    return re.sub(r"\s{2,}", " ", t).strip()


def for_voice(text, lang):
    if lang == "ar":   # 22 Dec 2026: a ticker in brackets inside an Arabic headline, e.g. (EGREF), is not read out
        text = re.sub(r"\s*[(（]\s*[A-Z]{2,6}\s*[)）]", "", text)
        return arabic(text)
    return english(text)


if __name__ == "__main__":
    for s in ["المؤشر ارتفع بنسبة 0.56 في المية وقفل عند 51,440 نقطة، و122 سهم ارتفعوا",
              "شارم دريمز، طالع 13.10 في المية عند 95.00 جنيه. كابو عند 8.21 جنيه. 0.52 جنيه",
              "حوالي 10.31 مليار جنيه. حوالي 4.04 تريليون جنيه، كسبت 17.39 مليار. 1 مليون جنيه",
              "أونصة الدهب بـ3,604.58 دولار. عيار 21 بـ5,725 جنيه. الثلاثاء 1 ديسمبر 2026. HDBK اتحرك",
              "إيجي إكس 30 و إيجي إكس 70 وأعلى مستوى في 52 أسبوع. 2.05 و 1.14 و 22.94 و 288 و 1,000 و 3,000 و 11,000"]:
        print(arabic(s))
    for s in ["Welcome to EGX Stocks Today, Tuesday 1 December 2026. The EGX30 rose 0.56 percent to 51,440 points.",
              "Sharm Dreams Co., up 13.10 percent at 95.00 pounds. United Bank SAE, down. HDBK moved minus 2.25 percent.",
              "Egypt Education Platform Completes Offering Of 750 Mln Shares At EGP 12.80 / Share - EGX.",
              "Misr Life raises EGP 9.6 bln in IPO. Market cap surpasses EGP 4.1TN. Heibco for Commercial & Trade."]:
        print(english(s))


AR_RISK = re.compile(r"[A-Za-z0-9/%\u066a-\u066c\u0660-\u0669]|\S:\S")


def ar_check(texts):
    """Mawardy must say every word right (Mr Samra, 21 Dec 2026). for_voice already turns digits, times, slashes,
    percent signs and Latin letters into Arabic words; this lists anything still left so the log shows it.
    It never stops a run."""
    out = []
    for t in texts:
        v = for_voice(t, "ar")
        for m in AR_RISK.finditer(v):
            out.append(f"{m.group(0)!r} in: {v[max(0, m.start() - 30): m.end() + 20]}")
    return out
