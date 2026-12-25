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

    M("budget", "the 50/30/20 budget", "ميزانية 50 و30 و20", "THE 50/30/20 BUDGET", "ميزانية 50/30/20", "a simple way to split your salary", "طريقة بسيطة تقسم بيها مرتبك",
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
      "Without it, a surprise turns into debt, or into giving up something you need at a bad moment. With it, a bad month stays a bad month.",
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


# ---------------------------------------------------------------- Friday explainers (21 Dec 2026)
# One topic explained in just under a minute, vertical (YouTube Shorts, TikTok, Reels, Facebook); teach.py keeps the parts that fit.
# Each part: (tag, English, Arabic, English on-screen points, Arabic on-screen points). Tags: what, how, example,
# why, care, recap. Teaching examples use round, made-up numbers and say so.
def X(key, name_en, name_ar, title_en, title_ar, sub_en, sub_ar, hook_en, hook_ar, parts):
    return {"key": key, "en": name_en, "ar": name_ar, "title_en": title_en, "title_ar": title_ar,
            "sub_en": sub_en, "sub_ar": sub_ar, "hook_en": hook_en, "hook_ar": hook_ar, "parts": parts}


EXPLAINERS = [
    X("salary_runs_out", "why your salary runs out before the month does", "ليه المرتب بيخلص قبل الشهر",
      "WHY YOUR SALARY RUNS OUT", "ليه المرتب بيخلص؟", "and what the numbers say", "والأرقام بتقول إيه",
      "Payday, and two weeks later the account is almost empty. You're not alone, and it's usually not one big mistake.",
      "يوم القبض، وبعدها بأسبوعين الحساب قرب يفضى. إنت مش لوحدك، وغالباً المشكلة مش غلطة واحدة كبيرة.",
      [("what", "There are three usual reasons. Prices rise faster than salaries, fixed costs take most of the money on day one, and small daily spending adds up without being noticed.",
        "فيه تلات أسباب مشهورة. الأسعار بتزيد أسرع من المرتبات، والمصاريف الثابتة بتاخد أغلب الفلوس من أول يوم، والمصاريف الصغيرة كل يوم بتتجمع من غير ما ناخد بالنا.",
        [("PRICES", "rise faster than pay"), ("FIXED COSTS", "gone on day one"), ("SMALL SPENDING", "adds up quietly")],
        [("الأسعار", "بتزيد أسرع من المرتب"), ("المصاريف الثابتة", "بتروح من أول يوم"), ("المصاريف الصغيرة", "بتتجمع في السر")]),
       ("how", "First, inflation. If prices rise 25% in a year and your salary rises 10%, the same salary covers less every month, even though the number on your payslip went up.",
        "أول حاجة التضخم. لو الأسعار زادت 25 في المية في سنة، والمرتب زاد 10 في المية، يبقى نفس المرتب بيغطي أقل كل شهر، رغم إن الرقم في قسيمة المرتب زاد.",
        [("PRICES +25%", "in one year"), ("SALARY +10%", "same year"), ("RESULT", "the salary covers less")],
        [("الأسعار +25٪", "في سنة"), ("المرتب +10٪", "في نفس السنة"), ("النتيجة", "المرتب بيغطي أقل")]),
       ("example", "Now a teaching example. A 12,000 pound salary: rent and bills 6,000, food 3,000, transport 1,500. That leaves 1,500, and a 60 pound coffee or delivery five days a week is about 1,200 of it.",
        "ودلوقتي مثال للشرح. مرتب 12,000 جنيه: إيجار وفواتير 6,000، وأكل 3,000، ومواصلات 1,500. يفضل 1,500، وقهوة أو توصيل بـ60 جنيه خمس أيام في الأسبوع بياخدوا حوالي 1,200 منهم.",
        [("12,000 SALARY", "teaching example"), ("10,500", "rent, bills, food, transport"), ("1,200", "small daily spending")],
        [("مرتب 12,000", "مثال للشرح"), ("10,500", "إيجار وفواتير وأكل ومواصلات"), ("1,200", "مصاريف صغيرة كل يوم")]),
       ("why", "That's why the month ends early: almost nothing is left for surprises, so one doctor visit or repair pushes you into borrowing.",
        "وعشان كده الشهر بيخلص بدري: مفيش حاجة تقريباً بتفضل للمفاجآت، فكشف دكتور واحد أو تصليح واحد بيخليك تستلف.",
        [("NOTHING LEFT", "for surprises"), ("ONE SURPRISE", "means borrowing")],
        [("مفيش باقي", "للمفاجآت"), ("مفاجأة واحدة", "يعني سلف")]),
       ("care", "What helps is seeing it written down. Track every pound for one month, decide your saving on payday, not at the end, and check which small costs you'd actually miss.",
        "اللي بيساعد إنك تشوفها مكتوبة. سجل كل جنيه لمدة شهر، وقرر هتوفر كام يوم القبض مش آخر الشهر، وشوف أنهي مصاريف صغيرة هتفرق معاك فعلاً.",
        [("TRACK", "one month, every pound"), ("SAVE FIRST", "on payday"), ("CHOOSE", "the costs you'd miss")],
        [("سجل", "شهر، كل جنيه"), ("وفر الأول", "يوم القبض"), ("اختار", "المصاريف اللي تفرق معاك")]),
       ("recap", "In short: prices, fixed costs and small spending. You can't control inflation, but you can see where your own money goes. These are teaching numbers, not advice.",
        "الخلاصة: الأسعار، والمصاريف الثابتة، والمصاريف الصغيرة. التضخم مش في إيدك، بس تقدر تعرف فلوسك بتروح فين. دي أرقام للشرح، مش توصية.",
        [("SEE IT", "then choose")], [("شوفها", "وبعدين اختار")])]),

    X("loans_real_cost", "the real cost of a loan", "التكلفة الحقيقية للقرض", "THE REAL COST OF A LOAN", "القرض بيكلفك كام بجد؟",
      "flat rate vs declining balance", "الفايدة الثابتة والمتناقصة",
      "Two banks offer the same loan at what looks like the same rate. One can cost you almost twice as much interest.",
      "بنكين بيعرضوا نفس القرض بنسبة شكلها واحد. واحد فيهم ممكن يكلفك فايدة تقريباً الضعف.",
      [("what", "A loan has two prices: the interest rate and how that rate is applied. In Egypt you'll see two ways: a flat rate, and a declining balance rate.",
        "القرض ليه سعرين: نسبة الفايدة، وطريقة حسابها. وفي مصر هتلاقي طريقتين: فايدة ثابتة، وفايدة متناقصة.",
        [("THE RATE", "the % you see"), ("THE METHOD", "flat or declining")], [("النسبة", "الرقم اللي بتشوفه"), ("الطريقة", "ثابتة ولا متناقصة")]),
       ("how", "A flat rate charges interest on the full amount for the whole loan, even as you repay it. A declining rate charges interest only on what you still owe, so it shrinks every month.",
        "الفايدة الثابتة بتتحسب على المبلغ كله طول مدة القرض، حتى وإنت بتسدد. والمتناقصة بتتحسب على الباقي عليك بس، فبتقل كل شهر.",
        [("FLAT", "on the full amount, always"), ("DECLINING", "only on what you still owe")],
        [("ثابتة", "على المبلغ كله دايماً"), ("متناقصة", "على الباقي بس")]),
       ("example", "Teaching example: 100,000 pounds over one year at 15%. Flat: about 15,000 in interest. Declining: about 8,300. Same 15%, very different total.",
        "مثال للشرح: 100,000 جنيه لمدة سنة بنسبة 15 في المية. الثابتة: حوالي 15,000 فايدة. المتناقصة: حوالي 8,300. نفس الـ15 في المية، والإجمالي مختلف جداً.",
        [("FLAT 15%", "≈ 15,000 interest"), ("DECLINING 15%", "≈ 8,300 interest")],
        [("ثابتة 15٪", "≈ 15,000 فايدة"), ("متناقصة 15٪", "≈ 8,300 فايدة")]),
       ("why", "That's why the advertised rate alone doesn't tell you the cost. Ask for the total you'll repay, and the effective annual rate, which puts both methods on the same scale.",
        "وعشان كده النسبة المعلنة لوحدها مش بتقولك التكلفة. اسأل على الإجمالي اللي هتسدده، والعائد السنوي الفعلي، اللي بيحط الطريقتين على نفس المقياس.",
        [("ASK FOR", "the total repaid"), ("AND", "the effective annual rate")], [("اسأل على", "الإجمالي اللي هتسدده"), ("و", "العائد السنوي الفعلي")]),
       ("care", "Also check fees: admin fees, insurance and early repayment charges all add to the cost.",
        "وكمان شوف المصاريف: المصاريف الإدارية، والتأمين، وغرامة السداد المبكر، كلها بتزود التكلفة.",
        [("ADMIN FEES", "added on top"), ("INSURANCE", "often required"), ("EARLY REPAYMENT", "can cost extra")],
        [("مصاريف إدارية", "فوق القرض"), ("تأمين", "غالباً إجباري"), ("سداد مبكر", "ممكن بغرامة")]),
       ("recap", "In short: the same rate can mean very different costs. Compare totals, not headlines. Teaching numbers, not advice.",
        "الخلاصة: نفس النسبة ممكن تعني تكلفة مختلفة خالص. قارن الإجمالي، مش الإعلان. دي أرقام للشرح، مش توصية.",
        [("COMPARE TOTALS", "not headlines")], [("قارن الإجمالي", "مش الإعلان")])]),

    X("gold_vs_dollar", "gold vs dollar vs pound savings", "الدهب ولا الدولار ولا الجنيه", "GOLD, DOLLAR OR POUND?", "دهب ولا دولار ولا جنيه؟",
      "what each one really depends on", "كل واحد بيعتمد على إيه",
      "It's the most asked money question in Egypt. There's no single right answer, but there is a clear way to think about it.",
      "ده أكتر سؤال فلوس بيتسأل في مصر. مفيش إجابة واحدة صح، بس فيه طريقة واضحة تفكر بيها.",
      [("what", "Each one protects you from something different and exposes you to something different. Let's take them one at a time.",
        "كل واحد فيهم بيحميك من حاجة مختلفة، وبيعرضك لمخاطرة مختلفة. تعالى ناخدهم واحد واحد.",
        [("GOLD", "one set of risks"), ("DOLLAR", "another"), ("POUND", "another")], [("الدهب", "مخاطر"), ("الدولار", "مخاطر تانية"), ("الجنيه", "مخاطر تالتة")]),
       ("how", "Pound savings in a bank earn interest, but lose value when prices rise faster than that interest, or when the pound weakens.",
        "الادخار بالجنيه في البنك بياخد فايدة، بس قيمته بتقل لو الأسعار زادت أسرع من الفايدة، أو الجنيه ضعف.",
        [("EARNS", "interest"), ("RISK", "inflation, a weaker pound")], [("بيكسب", "فايدة"), ("المخاطرة", "التضخم وضعف الجنيه")]),
       ("example", "Gold in Egypt follows two things: the world gold price in dollars, and the dollar rate in pounds. So it can rise when the pound falls, and fall when world gold falls. Jewellery adds workmanship you don't get back.",
        "الدهب في مصر بيمشي ورا حاجتين: سعر الدهب العالمي بالدولار، وسعر الدولار بالجنيه. فممكن يطلع لما الجنيه ينزل، وينزل لما الدهب العالمي ينزل. والمشغول فيه مصنعية مش بترجع.",
        [("GOLD", "world price × dollar rate"), ("CAN FALL", "when world gold falls"), ("WORKMANSHIP", "not returned")],
        [("الدهب", "السعر العالمي × الدولار"), ("ممكن ينزل", "لو العالمي نزل"), ("المصنعية", "مش بترجع")]),
       ("why", "Dollars hold value against the pound, but earn little or no interest when kept as cash, and prices in Egypt can still rise in dollar terms.",
        "والدولار بيحافظ على قيمته قدام الجنيه، بس كاش بيكسب فايدة قليلة أو مفيش، والأسعار في مصر ممكن تزيد حتى بالدولار.",
        [("DOLLAR", "holds vs the pound"), ("AS CASH", "little or no interest")], [("الدولار", "ثابت قدام الجنيه"), ("كاش", "فايدة قليلة أو مفيش")]),
       ("care", "Always use official channels: banks and licensed dealers. Check the day's prices before deciding, and keep a pound emergency fund for everyday needs.",
        "دايماً استخدم الطرق الرسمية: البنوك والتجار المرخصين. شوف أسعار اليوم قبل ما تقرر، وخلي فلوس طوارئ بالجنيه للمصاريف اليومية.",
        [("OFFICIAL", "banks, licensed dealers"), ("TODAY'S PRICES", "check first")], [("رسمي", "بنوك وتجار مرخصين"), ("أسعار اليوم", "شوفها الأول")]),
       ("recap", "In short: the pound earns interest, gold follows the world price and the dollar, and the dollar holds against the pound. Know the risk of each. This is education, not advice.",
        "الخلاصة: الجنيه بياخد فايدة، والدهب ماشي ورا السعر العالمي والدولار، والدولار ثابت قدام الجنيه. اعرف مخاطرة كل واحد. ده تعليم، مش توصية.",
        [("KNOW THE RISK", "of each one")], [("اعرف المخاطرة", "بتاعة كل واحد")])]),

    X("stock_market_start", "how the stock market works, from zero", "البورصة بتشتغل إزاي، من الصفر", "THE STOCK MARKET FROM ZERO", "البورصة من الصفر",
      "what a share is and why prices move", "يعني إيه سهم وليه السعر بيتحرك",
      "You hear about the EGX every day. Here's what's actually happening there, in one minute.",
      "بتسمع عن البورصة كل يوم. تعالى نشوف إيه اللي بيحصل جوه بجد، في دقيقة.",
      [("what", "A share is a small piece of a company. Owning one share means you own a tiny part of its business, its profit and its risk.",
        "السهم هو جزء صغير من شركة. لما تملك سهم يبقى إنت مالك حتة صغيرة من نشاطها وربحها ومخاطرها.",
        [("A SHARE", "a piece of a company"), ("YOU OWN", "part of its profit and risk")], [("السهم", "جزء من شركة"), ("إنت مالك", "جزء من الربح والمخاطرة")]),
       ("how", "The Egyptian Exchange is where shares change hands between people, through licensed brokers, Sunday to Thursday from 10 to 2:30.",
        "البورصة المصرية هي المكان اللي الأسهم بتتنقل فيه بين الناس، عن طريق شركات سمسرة مرخصة، من الأحد للخميس، من الساعة عشرة الصبح لحد اتنين ونص.",
        [("EGX", "where shares change hands"), ("BROKERS", "licensed by the FRA"), ("SUN–THU", "10:00 to 2:30")],
        [("البورصة", "الأسهم بتتنقل فيها"), ("السمسرة", "مرخصة من الرقابة المالية"), ("الأحد–الخميس", "من 10 لـ2:30")]),
       ("example", "Prices move because people disagree about what a company is worth. More people wanting a share than offering it pushes the price up, and the other way round pushes it down.",
        "الأسعار بتتحرك عشان الناس مختلفين على قيمة الشركة. لو اللي عايزين السهم أكتر من اللي عارضينه، السعر بيطلع، والعكس بينزله.",
        [("MORE DEMAND", "price goes up"), ("MORE SUPPLY", "price goes down")], [("طلب أكتر", "السعر بيطلع"), ("عرض أكتر", "السعر بينزل")]),
       ("why", "The EGX30 tracks 30 of the biggest companies, so it shows the market's direction in one number. That's the number in our daily videos.",
        "مؤشر EGX30 بيتابع 30 من أكبر الشركات، فبيوريك اتجاه السوق في رقم واحد. وده الرقم اللي في فيديوهاتنا كل يوم.",
        [("EGX30", "30 big companies"), ("ONE NUMBER", "the market's direction")], [("EGX30", "30 شركة كبيرة"), ("رقم واحد", "اتجاه السوق")]),
       ("care", "Shares can fall as well as rise, sometimes a lot. Anyone promising a sure profit is a red flag, and only FRA-licensed brokers are legal.",
        "الأسهم ممكن تنزل زي ما بتطلع، وأحياناً كتير. وأي حد بيوعدك بربح مضمون ده جرس إنذار، والسماسرة المرخصين من الرقابة المالية بس هم القانونيين.",
        [("CAN FALL", "as well as rise"), ("SURE PROFIT?", "a red flag"), ("FRA LICENSED", "brokers only")],
        [("ممكن تنزل", "زي ما بتطلع"), ("ربح مضمون؟", "جرس إنذار"), ("مرخص", "من الرقابة المالية بس")]),
       ("recap", "In short: a share is part of a company, prices move with demand, and the EGX30 sums up the big names. This is education, not advice.",
        "الخلاصة: السهم جزء من شركة، والسعر بيتحرك مع الطلب، وEGX30 بيلخص الشركات الكبيرة. ده تعليم، مش توصية.",
        [("LEARN FIRST", "then decide")], [("اتعلم الأول", "وبعدين قرر")])]),
]
EX_BY_KEY = {t["key"]: t for t in EXPLAINERS}
EX_USED = "explainer_used.json"


def pick_explainer(state_dir: Path):
    f = Path(state_dir) / EX_USED
    used = json.loads(f.read_text()) if f.exists() else []
    order = [t["key"] for t in EXPLAINERS]
    left = [k for k in order if k not in used[-(len(order) - 1):]] or order
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(json.dumps((used + [left[0]])[-60:]))
    return left[0]
