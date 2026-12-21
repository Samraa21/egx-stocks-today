"""60-second money lessons (Mr Samra, 21 Dec 2026): everyday money topics for Egyptians, one a trading day.

They replace the old lesson Short, which taught the same P/E lesson every day. The market lessons stay in the daily
review (lesson.py / extra.TOPICS); these are about people's own money: inflation, budgets, debt, savings.

Every topic has the same parts, in English and in Egyptian Arabic:
  title / sub      what the first picture says
  hook             the first spoken line after "60-second money lesson: <name>"
  what, why, care  one or two sentences each, with 2-3 on-screen points (big word, short line)
Teaching examples use round, made-up numbers and say so. Never advice: no "buy", "sell", "you should".
Topics rotate; none repeats until all have been used (state/money_used.json).
"""
import datetime as dt
import json
from pathlib import Path

USED = "money_used.json"


def M(key, name_en, name_ar, title_en, title_ar, sub_en, sub_ar, hook_en, hook_ar,
      what_en, what_ar, what_pen, what_par, why_en, why_ar, why_pen, why_par, care_en, care_ar, care_pen, care_par):
    return {"key": key, "en": name_en, "ar": name_ar, "title_en": title_en, "title_ar": title_ar,
            "sub_en": sub_en, "sub_ar": sub_ar, "hook_en": hook_en, "hook_ar": hook_ar,
            "parts": [("what", what_en, what_ar, what_pen, what_par),
                      ("why", why_en, why_ar, why_pen, why_par),
                      ("care", care_en, care_ar, care_pen, care_par)]}


TOPICS = [
    M("inflation", "inflation", "التضخم", "INFLATION", "التضخم", "why the same money gets you less", "ليه نفس الفلوس بتجيب حاجات أقل",
      "If prices feel higher every month, this is the word behind it.",
      "لو حاسس إن الأسعار بتزيد كل شهر، دي الكلمة اللي ورا الموضوع.",
      "Inflation is how fast prices rise over a year. If inflation is 20%, something that cost 100 pounds last year costs about 120 now.",
      "التضخم هو سرعة زيادة الأسعار خلال سنة. لو التضخم 20 في المية، الحاجة اللي كانت بـ100 جنيه السنة اللي فاتت بقت بحوالي 120 دلوقتي.",
      [("PRICES ↑", "measured over one year"), ("20% INFLATION", "100 pounds → about 120")],
      [("الأسعار بتزيد", "بنقيسها على سنة"), ("تضخم 20٪", "100 جنيه بقت حوالي 120")],
      "So money sitting still loses value. The 100 pounds in your drawer still says 100, but it gets you less every year.",
      "يعني الفلوس اللي قاعدة مكانها قيمتها بتقل. الـ100 جنيه اللي في الدرج لسه مكتوب عليها 100، بس بتجيب حاجات أقل كل سنة.",
      [("SAME NOTE", "still says 100"), ("LESS VALUE", "gets you less each year")],
      [("نفس الورقة", "لسه مكتوب عليها 100"), ("قيمة أقل", "بتجيب أقل كل سنة")],
      "Egypt's official inflation rate is published every month by CAPMAS and the Central Bank, so you can check the real number yourself.",
      "رقم التضخم الرسمي في مصر بيطلع كل شهر من الجهاز المركزي للتعبئة العامة والإحصاء والبنك المركزي، فتقدر تشوف الرقم الحقيقي بنفسك.",
      [("MONTHLY", "CAPMAS + Central Bank")], [("كل شهر", "الإحصاء + البنك المركزي")]),

    M("compound", "compound interest", "الفايدة المركبة", "COMPOUND INTEREST", "الفايدة المركبة", "interest that earns interest", "فايدة بتجيب فايدة",
      "Einstein probably never called it a wonder of the world, but it is powerful.",
      "يمكن محدش قال عليها معجزة بجد، بس هي فعلاً قوية جداً.",
      "Compound interest means you earn interest on your interest. Put 1,000 pounds at 10% a year: after year one you have 1,100, and year two pays 10% on 1,100, not on 1,000.",
      "الفايدة المركبة يعني بتاخد فايدة على الفايدة نفسها. لو حطيت 1,000 جنيه بفايدة 10 في المية في السنة، بعد سنة يبقوا 1,100، والسنة التانية الفايدة بتتحسب على الـ1,100 مش على الـ1,000.",
      [("YEAR 1", "1,000 → 1,100"), ("YEAR 2", "10% of 1,100 = 110")],
      [("السنة 1", "من 1,000 لـ 1,100"), ("السنة 2", "10٪ من 1,100 = 110")],
      "The longer you leave it, the faster it grows. At 10% a year, money roughly doubles in about 7 years.",
      "كل ما تسيبها مدة أطول، كل ما تكبر أسرع. بفايدة 10 في المية في السنة، الفلوس تقريباً بتتضاعف في حوالي 7 سنين.",
      [("TIME", "the real ingredient"), ("10% A YEAR", "doubles in ~7 years")],
      [("الوقت", "هو السر الحقيقي"), ("10٪ في السنة", "تتضاعف في ~7 سنين")],
      "It works against you too: debt that isn't paid off compounds the same way. Teaching example, round numbers.",
      "وبتشتغل ضدك كمان: الدين اللي مش بيتسدد بيكبر بنفس الطريقة. ده مثال للشرح بأرقام مدورة.",
      [("WORKS BOTH WAYS", "debt compounds too")], [("سلاح ذو حدين", "الدين كمان بيكبر")]),

    M("budget", "the 50/30/20 budget", "ميزانية 50/30/20", "THE 50/30/20 BUDGET", "ميزانية 50/30/20", "a simple way to split your salary", "طريقة بسيطة تقسم بيها مرتبك",
      "If your salary disappears before the month ends, this split is a good place to start.",
      "لو المرتب بيخلص قبل آخر الشهر، التقسيمة دي بداية كويسة.",
      "Split your income in three: about 50% for needs like rent, food and transport, 30% for wants, and 20% for saving or paying off debt.",
      "قسم دخلك لتلات أجزاء: حوالي 50 في المية للضروريات زي الإيجار والأكل والمواصلات، و30 في المية للحاجات اللي نفسك فيها، و20 في المية للتوفير أو سداد الديون.",
      [("50% NEEDS", "rent, food, transport"), ("30% WANTS", "outings, extras"), ("20% SAVE", "or pay off debt")],
      [("50٪ ضروريات", "إيجار، أكل، مواصلات"), ("30٪ رغبات", "خروجات، حاجات زيادة"), ("20٪ توفير", "أو سداد ديون")],
      "On a 10,000 pound salary, that's 5,000 for needs, 3,000 for wants and 2,000 put aside. The point is to decide before the money is spent.",
      "لو المرتب 10,000 جنيه، يبقى 5,000 للضروريات، و3,000 للرغبات، و2,000 على جنب. الفكرة إنك تقرر قبل ما الفلوس تتصرف.",
      [("10,000 SALARY", "5,000 · 3,000 · 2,000"), ("DECIDE FIRST", "before you spend")],
      [("مرتب 10,000", "5,000 · 3,000 · 2,000"), ("قرر الأول", "قبل ما تصرف")],
      "It's a starting point, not a rule: if rent alone takes half, adjust the numbers to your life.",
      "دي نقطة بداية مش قانون: لو الإيجار لوحده واخد النص، عدل الأرقام على حسب ظروفك.",
      [("ADJUST IT", "fit it to your life")], [("عدلها", "على حسب ظروفك")]),

    M("emergency", "the emergency fund", "فلوس الطوارئ", "EMERGENCY FUND", "فلوس الطوارئ", "money for the month nothing goes to plan", "فلوس للشهر اللي مفيش حاجة فيه ماشية صح",
      "A broken phone, a doctor's bill, a lost job. The question is where the money comes from.",
      "موبايل اتكسر، كشف دكتور، أو شغل راح. السؤال: الفلوس هتيجي منين؟",
      "An emergency fund is money kept aside only for surprises. A common guide is three to six months of your basic costs.",
      "فلوس الطوارئ هي فلوس متشالة على جنب للمفاجآت بس. القاعدة المشهورة إنها تكفي مصاريفك الأساسية من 3 لـ6 شهور.",
      [("ONLY FOR SURPRISES", "not for shopping"), ("3–6 MONTHS", "of basic costs")],
      [("للمفاجآت بس", "مش للخروجات"), ("3–6 شهور", "من المصاريف الأساسية")],
      "Without it, a surprise turns into debt or into selling something at a bad moment. With it, a bad month stays a bad month.",
      "من غيرها، أي مفاجأة بتتحول لدين، أو إنك تتخلى عن حاجة في وقت وحش. ومعاها، الشهر الوحش بيفضل مجرد شهر وحش.",
      [("NO FUND", "surprise → debt"), ("WITH A FUND", "a bad month stays small")],
      [("من غيرها", "مفاجأة = دين"), ("معاها", "الشهر الوحش بيعدي")],
      "Keep it somewhere easy to reach and separate from your daily account, so you don't spend it by accident.",
      "خليها في مكان سهل توصله، ومنفصل عن حسابك اليومي، عشان متصرفهاش من غير ما تاخد بالك.",
      [("EASY TO REACH", "but separate")], [("سهل توصلها", "بس منفصلة")]),

    M("real_return", "real return", "العائد الحقيقي", "REAL RETURN", "العائد الحقيقي", "what your interest earns after inflation", "فايدتك بتكسب كام بعد التضخم",
      "A 20% interest rate sounds great. Whether it really is depends on one other number.",
      "فايدة 20 في المية شكلها حلو. بس هل هي حلوة بجد؟ ده بيعتمد على رقم تاني.",
      "The real return is your interest rate minus inflation. 20% interest with 25% inflation means your money buys about 5% less after a year, even though the number grew.",
      "العائد الحقيقي هو الفايدة ناقص التضخم. فايدة 20 في المية والتضخم 25 في المية، يعني فلوسك بتجيب حوالي 5 في المية أقل بعد سنة، رغم إن الرقم كبر.",
      [("REAL = RATE − INFLATION", "the number that matters"), ("20% − 25%", "about −5%")],
      [("الحقيقي = الفايدة − التضخم", "ده الرقم المهم"), ("20٪ − 25٪", "حوالي −5٪")],
      "And with 20% interest and 12% inflation, you're about 8% ahead. Same interest rate, very different result.",
      "ولو الفايدة 20 في المية والتضخم 12 في المية، تبقى كسبان حوالي 8 في المية. نفس الفايدة، ونتيجة مختلفة خالص.",
      [("20% − 12%", "about +8%"), ("SAME RATE", "different result")],
      [("20٪ − 12٪", "حوالي +8٪"), ("نفس الفايدة", "نتيجة مختلفة")],
      "These are round teaching numbers. Always compare any return with the latest inflation figure.",
      "دي أرقام مدورة للشرح. دايماً قارن أي عائد بآخر رقم للتضخم.",
      [("COMPARE", "with the latest inflation")], [("قارن", "بآخر رقم للتضخم")]),

    M("installments", "the real cost of installments", "التكلفة الحقيقية للتقسيط", "INSTALLMENTS", "التقسيط", "what you really pay", "إنت بتدفع كام في الآخر",
      "Zero down, small monthly payments. Here's how to check what it really costs.",
      "من غير مقدم وقسط صغير كل شهر. تعالى نشوف إزاي تعرف هيكلفك كام بجد.",
      "Multiply the monthly payment by the number of months and add any down payment. A 20,000 pound phone at 2,100 a month for 12 months costs 25,200 in total.",
      "اضرب القسط الشهري في عدد الشهور وزود المقدم لو فيه. موبايل بـ20,000 جنيه، وقسطه 2,100 لمدة 12 شهر، يبقى تمنه الحقيقي 25,200.",
      [("MONTHLY × MONTHS", "+ down payment"), ("2,100 × 12", "= 25,200")],
      [("القسط × الشهور", "+ المقدم"), ("2,100 × 12", "= 25,200")],
      "That's 5,200 pounds more than the cash price, about 26% extra in one year. The small monthly number hides the big total.",
      "يعني 5,200 جنيه زيادة عن سعر الكاش، حوالي 26 في المية زيادة في سنة. القسط الصغير بيخبي الرقم الكبير.",
      [("+5,200", "over the cash price"), ("≈ 26%", "extra in one year")],
      [("+5,200", "زيادة عن الكاش"), ("≈ 26٪", "زيادة في سنة")],
      "Teaching example with round numbers. Check the total and any fees before you sign.",
      "ده مثال للشرح بأرقام مدورة. شوف الإجمالي وأي مصاريف إدارية قبل ما تمضي.",
      [("CHECK THE TOTAL", "and the fees")], [("شوف الإجمالي", "والمصاريف")]),

    M("credit_card", "the minimum payment trap", "فخ الحد الأدنى للسداد", "MINIMUM PAYMENT", "الحد الأدنى", "why the card balance never seems to shrink", "ليه رصيد الكارت مش بيخلص",
      "Your credit card lets you pay a small minimum each month. That convenience has a price.",
      "كارت الائتمان بيسمحلك تدفع مبلغ صغير كل شهر. والراحة دي ليها تمن.",
      "When you pay only the minimum, the rest of the balance keeps getting interest. Card interest in Egypt is often well above 20% a year.",
      "لما تدفع الحد الأدنى بس، باقي الرصيد بيفضل عليه فايدة. وفايدة الكروت في مصر كتير بتكون أعلى من 20 في المية في السنة.",
      [("MINIMUM ONLY", "the rest keeps growing"), ("CARD INTEREST", "often 20%+ a year")],
      [("الحد الأدنى بس", "والباقي بيكبر"), ("فايدة الكارت", "كتير 20٪+ في السنة")],
      "So a balance you could clear in months can take years, and you can end up paying far more than you spent.",
      "فالرصيد اللي ممكن يخلص في كام شهر ممكن ياخد سنين، وممكن في الآخر تدفع أكتر بكتير من اللي صرفته.",
      [("MONTHS → YEARS", "to clear the balance"), ("PAY MORE", "than you spent")],
      [("من شهور لسنين", "لحد ما يخلص"), ("تدفع أكتر", "من اللي صرفته")],
      "Your bank's statement shows the exact rate and fees. Paying the full balance each month avoids the interest.",
      "كشف الحساب من البنك فيه النسبة والمصاريف بالظبط. ولو سددت الرصيد كله كل شهر، مفيش فايدة.",
      [("READ THE STATEMENT", "rate and fees")], [("اقرا كشف الحساب", "النسبة والمصاريف")]),

    M("salary", "why your salary runs out", "ليه المرتب بيخلص", "WHERE DID IT GO?", "المرتب راح فين؟", "the small costs that add up", "المصاريف الصغيرة اللي بتتجمع",
      "Payday feels great. Day twenty, not so much. Here's where the money usually goes.",
      "يوم القبض حلو. يوم 20 في الشهر، مش أوي. تعالى نشوف الفلوس بتروح فين عادةً.",
      "Fixed costs like rent and bills are easy to see. The leak is usually small daily spending: a 50 pound coffee or delivery fee five days a week is about 1,000 pounds a month.",
      "المصاريف الثابتة زي الإيجار والفواتير سهل تشوفها. التسريب الحقيقي غالباً في المصاريف الصغيرة كل يوم: قهوة أو توصيل بـ50 جنيه خمس أيام في الأسبوع، يبقوا حوالي 1,000 جنيه في الشهر.",
      [("FIXED COSTS", "easy to see"), ("50 × 5 DAYS", "≈ 1,000 a month")],
      [("مصاريف ثابتة", "سهل تشوفها"), ("50 × 5 أيام", "≈ 1,000 في الشهر")],
      "Write down everything you spend for one month. Most people are surprised by one category.",
      "اكتب كل حاجة بتصرفها لمدة شهر. أغلب الناس بيتفاجئوا بحاجة واحدة على الأقل.",
      [("TRACK 1 MONTH", "every pound"), ("FIND THE LEAK", "usually one category")],
      [("سجل شهر", "كل جنيه"), ("دور على التسريب", "غالباً حاجة واحدة")],
      "The goal isn't zero fun. It's knowing where the money goes, so you choose it.",
      "الهدف مش إنك تبطل تستمتع. الهدف إنك تعرف الفلوس بتروح فين، عشان تبقى إنت اللي بتختار.",
      [("YOUR CHOICE", "not a surprise")], [("إنت اللي بتختار", "مش مفاجأة")]),

    M("diversify", "diversification", "التنويع", "DIVERSIFICATION", "التنويع", "don't keep all your eggs in one basket", "متحطش البيض كله في سلة واحدة",
      "Every investor hears this saying. Here's what it actually means.",
      "أي حد بيستثمر سمع المثل ده. تعالى نشوف معناه بجد.",
      "Diversification means spreading money across different things, so one bad result doesn't sink everything. Different companies, sectors, or types of savings.",
      "التنويع يعني إنك توزع فلوسك على حاجات مختلفة، عشان نتيجة وحشة واحدة متغرقش كل حاجة. شركات مختلفة، أو قطاعات مختلفة، أو أنواع ادخار مختلفة.",
      [("SPREAD IT", "across different things"), ("ONE BAD RESULT", "doesn't sink it all")],
      [("وزّع", "على حاجات مختلفة"), ("نتيجة وحشة", "متغرقش كل حاجة")],
      "If one stock is half of your savings and it drops 40%, you lose 20% of everything. Spread over ten, the same drop costs about 4%.",
      "لو سهم واحد هو نص فلوسك ونزل 40 في المية، إنت خسرت 20 في المية من كل حاجة. ولو موزع على عشرة، نفس النزول يكلفك حوالي 4 في المية.",
      [("1 OF 2", "−40% → −20% overall"), ("1 OF 10", "−40% → −4% overall")],
      [("1 من 2", "−40٪ = −20٪ من الكل"), ("1 من 10", "−40٪ = −4٪ من الكل")],
      "It lowers the damage from one mistake. It doesn't remove risk. Teaching example, round numbers.",
      "التنويع بيقلل ضرر الغلطة الواحدة، بس مش بيلغي المخاطرة. ده مثال للشرح بأرقام مدورة.",
      [("LESS DAMAGE", "not zero risk")], [("ضرر أقل", "مش صفر مخاطرة")]),

    M("rule72", "the rule of 72", "قاعدة الـ72", "THE RULE OF 72", "قاعدة الـ72", "how fast money doubles, in your head", "الفلوس بتتضاعف إمتى، من غير آلة حاسبة",
      "Want to know how long it takes for money to double? You only need one division.",
      "عايز تعرف الفلوس بتتضاعف في قد إيه؟ محتاج عملية قسمة واحدة بس.",
      "Divide 72 by the yearly rate. At 12% a year, 72 divided by 12 is 6, so money roughly doubles in 6 years.",
      "اقسم 72 على النسبة السنوية. لو 12 في المية في السنة، 72 على 12 يبقى 6، يعني الفلوس تقريباً بتتضاعف في 6 سنين.",
      [("72 ÷ RATE", "= years to double"), ("72 ÷ 12", "= about 6 years")],
      [("72 ÷ النسبة", "= سنين التضاعف"), ("72 ÷ 12", "= حوالي 6 سنين")],
      "It works for prices too. With 24% inflation, 72 divided by 24 is 3: prices double in about 3 years.",
      "وبتنفع مع الأسعار كمان. لو التضخم 24 في المية، 72 على 24 يبقى 3: الأسعار بتتضاعف في حوالي 3 سنين.",
      [("INFLATION 24%", "prices ×2 in ~3 years"), ("BOTH WAYS", "growth and prices")],
      [("تضخم 24٪", "الأسعار ×2 في ~3 سنين"), ("في الاتجاهين", "الفلوس والأسعار")],
      "It's a quick estimate, most accurate for rates between about 6 and 20%.",
      "دي تقديرات سريعة، وبتبقى أدق لما النسبة تكون تقريباً بين 6 و20 في المية.",
      [("QUICK ESTIMATE", "not exact")], [("تقدير سريع", "مش رقم مظبوط")]),

    M("gold_dollar", "what gold and the dollar do to your savings", "الدهب والدولار ومدخراتك", "GOLD, DOLLAR, POUND", "دهب، دولار، جنيه", "what each one is exposed to", "كل واحد فيهم بيتأثر بإيه",
      "People in Egypt ask this all the time. Here's how each one moves, without any advice.",
      "السؤال ده الناس في مصر بتسأله على طول. تعالى نشوف كل واحد بيتحرك إزاي، من غير أي توصية.",
      "Savings in pounds lose value when prices rise or the pound weakens. Gold in Egypt follows the world gold price and the dollar rate, so it rises when the pound falls, but it can also drop.",
      "المدخرات بالجنيه قيمتها بتقل لما الأسعار تزيد أو الجنيه يضعف. والدهب في مصر بيمشي ورا سعر الدهب العالمي وسعر الدولار، فبيطلع لما الجنيه ينزل، بس ممكن كمان ينزل.",
      [("POUND SAVINGS", "hit by inflation"), ("GOLD", "world price × dollar rate")],
      [("ادخار بالجنيه", "بيتأثر بالتضخم"), ("الدهب", "السعر العالمي × الدولار")],
      "Gold jewellery also has workmanship costs you don't get back, while bank savings in pounds earn interest. Each has a different risk.",
      "والدهب المشغول فيه مصنعية مش بترجع، أما الادخار بالجنيه في البنك فبياخد فايدة. كل واحد ليه مخاطرة مختلفة.",
      [("WORKMANSHIP", "a cost you don't get back"), ("INTEREST", "pound savings earn it")],
      [("المصنعية", "تكلفة مش بترجع"), ("الفايدة", "الجنيه بياخدها")],
      "No single choice is right for everyone. Know what each one depends on before you decide.",
      "مفيش اختيار واحد صح للكل. اعرف كل واحد بيعتمد على إيه قبل ما تقرر.",
      [("NO ONE ANSWER", "know the risks")], [("مفيش إجابة واحدة", "اعرف المخاطر")]),
]
BY_KEY = {t["key"]: t for t in TOPICS}
ORDER = [t["key"] for t in TOPICS]


def pick(state_dir: Path):
    """today's money lesson: the next one not used recently (saved, so every build machine gets the same one)"""
    f = Path(state_dir) / USED
    used = json.loads(f.read_text()) if f.exists() else []
    left = [k for k in ORDER if k not in used[-(len(ORDER) - 1):]] or ORDER
    k = left[0]
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(json.dumps((used + [k])[-60:]))
    return k


def for_day(D):
    """the topic in data.json, or (older data files) one picked from the session date"""
    k = D.get("money")
    if k in BY_KEY:
        return BY_KEY[k]
    d = dt.date.fromisoformat(D["session_date"])
    return TOPICS[d.toordinal() % len(TOPICS)]


def first_sentences(s, n):
    import re
    parts = re.findall(r".+?(?:[.!?؟](?=\s|$)|$)", s.strip())
    return " ".join(p.strip() for p in parts[:n] if p.strip())


# Arabic on-screen words for the market lessons in extra.TOPICS (their points are written in English only), so the
# Arabic lesson Short shows Arabic on screen. Same order as extra.TOPICS[key]["points" / "why_points" / "careful_points"].
MARKET_AR = {
    "pe": ("مكرر الربحية", "السعر فيه كام سنة من الربح؟",
           [("السعر", "سعر السهم في البورصة"), ("ربح السهم", "ربح السهم في سنة"), ("المكرر", "السعر ÷ ربح السهم")],
           [("مكرر عالي", "السوق متوقع نمو"), ("مكرر واطي", "توقعات أقل أو سعر أرخص"), ("قارن", "في نفس القطاع")],
           [("أرباح فاتت", "بيبص لورا"), ("القطاعات مختلفة", "قارن الحاجة بمثيلتها"), ("رقم واحد", "مش القصة كلها")]),
    "egx30": ("يعني إيه EGX30؟", "الرقم اللي الكل بيقوله، ببساطة",
              [("30 شركة", "كبيرة ومتداولة"), ("بالأوزان", "الأكبر وزنها أكبر"), ("بيتراجع", "القايمة بتتحدث")],
              [("رقم واحد", "اتجاه الأسهم الكبيرة"), ("مقياس", "الصناديق بتقارن بيه")],
              [("الكبار بس", "الصغيرة ممكن تختلف"), ("شوف الاتساع", "كام طلع وكام نزل")]),
    "market_cap": ("القيمة السوقية", "السوق بيقيس حجم الشركة إزاي",
                   [("المعادلة", "السعر × عدد الأسهم"), ("بتتغير كل يوم", "مع سعر السهم")],
                   [("الحجم", "قارن الشركات"), ("وزن في المؤشر", "الأكبر تأثيره أكبر")],
                   [("مش كاش", "دي قيمة سوقية"), ("بتتحرك", "ورا السعر")]),
    "dividend_yield": ("عائد التوزيعات", "الكاش اللي الشركة بتوزعه، كنسبة",
                       [("التوزيعات", "كاش للمساهمين"), ("العائد", "التوزيع ÷ السعر"), ("تاريخ الاستحقاق", "لازم تكون مالك قبله")],
                       [("دخل", "كاش مش بس حركة سعر"), ("قارن", "بالبدائل التانية")],
                       [("فات مش مضمون", "التوزيع ممكن يقل"), ("عائد عالي", "شوف السعر نزل ليه")]),
    "percent_points": ("النقاط ولا النسبة؟", "ليه 500 نقطة مش دايماً يوم كبير",
                       [("النقاط", "التغير في المستوى"), ("النسبة", "التغير ÷ المستوى اللي قبله")],
                       [("قارن الأيام", "بالنسبة"), ("قارن الأسواق", "بالنسبة")],
                       [("نقاط كتير", "مش دايماً حركة كبيرة")]),
    "value_traded": ("قيمة التداول", "السوق كان زحمة قد إيه؟",
                     [("الكمية", "عدد الأسهم"), ("القيمة", "الفلوس اللي اتداولت")],
                     [("قيمة عالية", "فلوس كتير ورا الحركة"), ("تداول ضعيف", "الحركة أسهل")],
                     [("فلترنا", "مليون جنيه على الأقل")]),
    "week52": ("مدى 52 أسبوع", "السعر فين من مداه في السنة؟",
               [("الأعلى", "أعلى سعر في سنة"), ("الأقل", "أقل سعر في سنة")],
               [("الصورة كاملة", "نظرة على السنة")],
               [("الماضي بس", "مش توقع")]),
    "egp_rate": ("سعر الجنيه", "الرسمي ولا سعر السوق",
                 [("الرسمي", "من البنك المركزي"), ("سعر السوق", "بين المؤسسات")],
                 [("الأسعار", "الاستيراد بيغلى"), ("المستثمر الأجنبي", "بيحسب بالدولار")],
                 [("بالدولار", "شوف الاتنين")]),
    "gold_karats": ("عيارات الدهب", "24 و21 و18: الفرق إيه؟",
                    [("عيار 24", "حوالي 99.9٪ دهب"), ("عيار 21", "87.5٪ دهب"), ("عيار 18", "75٪ دهب")],
                    [("السعر العالمي", "بالدولار للأونصة"), ("الجنيه", "بيحوله لسعر محلي")],
                    [("المصنعية", "بتتضاف فوق السعر")]),
    "breadth": ("اتساع السوق", "كام سهم طلع بجد؟",
                [("طالع", "أسهم طلعت"), ("نازل", "أسهم نزلت"), ("ثابت", "متغيرتش")],
                [("واسع", "أغلب الأسهم متفقة"), ("ضيق", "كام سهم بيقودوا")],
                [("عدد بس", "الحجم مش محسوب")]),
    "equal_weight": ("متساوي الأوزان", "EGX70 وEGX100 ببساطة",
                     [("بالتساوي", "كل شركة ليها نفس الوزن"), ("EGX70 / EGX100", "شركات متوسطة وصغيرة")],
                     [("السوق الأوسع", "بعيد عن الكبار")],
                     [("حركة أكتر", "الصغيرة بتتحرك أكتر")]),
    "sectors": ("القطاعات", "ليه بنقسم الشركات مجموعات",
                [("القطاع", "نفس نوع النشاط"), ("بالأوزان", "حسب حجم الشركة")],
                [("الأخبار", "الفايدة والجنيه والخامات")],
                [("اسم واحد", "ممكن يسيطر على القطاع")]),
}
