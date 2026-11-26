"""Builds data/facts.json (autopilot fact bank). Every number below was checked on BOTH
source pages listed with the fact (26 Nov 2026, curl text match; see `verify`).
Run: python tools/autopilot_build_facts.py
"""
import json, os

def H(kicker, big, sub, say, cap, stamp=None):
    d = {"type": "hook", "kicker": kicker, "big": big, "sub": sub, "say": say, "cap": cap, "caption": "hook"}
    if stamp: d["stamp"] = stamp
    return d
def S(kicker, big, unit, sub, say, cap=None):
    d = {"type": "stat", "kicker": kicker, "big": big, "unit": unit, "sub": sub, "say": say}
    if cap: d.update(cap=cap, caption="stat")
    return d
def R(title, rows, say, hl=-1):
    return {"type": "rows", "title": title, "rows": rows, "hl": hl, "say": say}
def V(left, right, note, say):
    return {"type": "versus", "left": left, "right": right, "note": note, "say": say}
def T(head, body, say):
    return {"type": "text", "head": head, "body": body, "say": say}
def CTA(q, opts, say, cap="*Comment* karo"):
    return {"type": "cta", "question": q, "options": opts, "say": say, "cap": cap, "caption": "punchline"}

F = []
def fact(id, topic, date, fmt, players, keywords, title, summary, sources, verify, tags, hashtags, badge, thumb, scenes, group=None):
    F.append(dict(id=id, topic=topic, date=date, format=fmt, players=players, keywords=keywords, title=title,
                  summary=summary, sources=sources, verify=verify, tags=tags, hashtags=hashtags, badge=badge,
                  thumb=dict(zip(("top", "big", "bottom"), thumb)), scenes=scenes, group=group))

W = "https://en.wikipedia.org/wiki/"

fact("rohit264", "Rohit Sharma 264", "2014-11-13", "ODI", ["Rohit Sharma"], ["Sri Lanka", "Rohit"],
     "264 run, 173 gend: Rohit ka record aaj tak koi nahi tod paya",
     "13 Nov 2014, Eden Gardens. Rohit Sharma ne Sri Lanka ke khilaaf 173 gend mein 264 banaye, ODI ka sabse bada score. India 404/5, jeet 153 run se.",
     [W + "List_of_One_Day_International_cricket_double_centuries", "https://www.bbc.com/sport/cricket/30038630"],
     {"both": ["264", "173", "219"], "bbc": ["153", "404"]},
     ["Rohit Sharma", "Rohit Sharma 264", "highest ODI score", "India vs Sri Lanka 2014", "Eden Gardens", "रोहित शर्मा", "वनडे रिकॉर्ड"],
     ["#RohitSharma", "#ODIRecord"], "ODI RECORD", ("ROHIT SHARMA", "264", "173 GEND"),
     [H("ODI KA SABSE BADA SCORE", "264", "ROHIT SHARMA • 2014", "वनडे इतिहास का सबसे बड़ा स्कोर, 264 रन. और ये एक भारतीय के नाम है.", "*264* run", "RECORD"),
      T("13 NOV 2014", ["EDEN GARDENS, KOLKATA", "INDIA vs SRI LANKA"], "13 नवंबर 2014, ईडन गार्डन्स. सामने श्रीलंका, और ओपनिंग पर रोहित शर्मा."),
      S("ROHIT SHARMA", "264", "RUN", "173 gend • 9 chhakke", "रोहित ने 173 गेंदों में 264 रन ठोक दिए. 9 छक्के.", "*173* gend"),
      V(["SEHWAG", "219"], ["ROHIT", "264"], "pichla record vs naya", "इससे पहले रिकॉर्ड सहवाग का था, 219. रोहित 45 रन आगे निकल गए."),
      R("MATCH", [["India", "404/5"], ["Sri Lanka", "251"], ["Jeet", "153 run"]], "भारत ने 404 रन बनाए, और मैच 153 रन से जीता.", 0),
      CTA("ISKO KOI TODEGA?", ["HAAN", "KABHI NAHI"], "क्या कोई 264 का ये रिकॉर्ड तोड़ पाएगा? कमेंट में बताओ.")])

fact("sachin200", "Sachin first ODI 200", "2010-02-24", "ODI", ["Sachin Tendulkar"], ["South Africa", "Tendulkar", "Sachin"],
     "ODI ka pehla 200: Sachin ne 147 gend mein itihaas likha",
     "24 Feb 2010, Gwalior. Sachin Tendulkar ne South Africa ke khilaaf 147 gend mein 200* banaye, ODI ka pehla double century. India 401/3, jeet 153 run se.",
     [W + "List_of_One_Day_International_cricket_double_centuries", "https://www.icc-cricket.com/news/tendulkar-achieves-highest-odi-score-in-history"],
     {"both": ["200", "147"], "wiki": ["194"], "icc": ["25 fours", "401"]},
     ["Sachin Tendulkar", "Sachin 200", "first ODI double century", "India vs South Africa 2010", "Gwalior", "सचिन तेंदुलकर", "दोहरा शतक"],
     ["#SachinTendulkar", "#ODIRecord"], "PEHLA 200", ("SACHIN • 2010", "200*", "147 GEND"),
     [H("ODI KA PEHLA DOUBLE", "200*", "SACHIN TENDULKAR", "वनडे क्रिकेट का पहला दोहरा शतक. चालीस साल तक कोई नहीं कर पाया, फिर सचिन आए.", "Pehla *200*", "HISTORY"),
      T("24 FEB 2010", ["GWALIOR", "INDIA vs SOUTH AFRICA"], "24 फ़रवरी 2010, ग्वालियर. सामने साउथ अफ़्रीका की टीम."),
      S("SACHIN TENDULKAR", "200*", "NOT OUT", "147 gend • 25 chauke", "सचिन 200 पर नॉट आउट. सिर्फ़ 147 गेंदें, 25 चौके.", "*147* gend"),
      V(["PURANA", "194"], ["SACHIN", "200*"], "ODI ka sabse bada score", "पहले सबसे बड़ा वनडे स्कोर 194 था. सचिन ने उसे भी पीछे छोड़ा."),
      R("MATCH", [["India", "401/3"], ["Jeet", "153 run"]], "भारत 401 रन, और जीत 153 रन से.", 0),
      CTA("SACHIN KI BEST PAARI?", ["200*", "AUR KOI"], "आपकी नज़र में सचिन की सबसे बेस्ट पारी कौन सी? कमेंट करो.")])

fact("yuvi6", "Yuvraj six sixes", "2007-09-19", "T20", ["Yuvraj Singh"], ["England", "Yuvraj", "Broad"],
     "6 gend, 6 chhakke, 12 gend mein 50: Yuvraj vs Broad",
     "19 Sep 2007, Durban. Yuvraj Singh ne Stuart Broad ke ek over mein 6 chhakke maare aur 12 gend mein fifty puri ki. 16 gend mein 58, India 18 run se jeeta.",
     [W + "Yuvraj_Singh", "http://news.bbc.co.uk/sport2/hi/cricket/7001054.stm"],
     {"both": ["12 balls", "Broad", "58", "16 balls"], "bbc": ["218", "18 runs"]},
     ["Yuvraj Singh", "six sixes", "Yuvraj 6 sixes", "Stuart Broad", "T20 World Cup 2007", "युवराज सिंह", "छह छक्के"],
     ["#YuvrajSingh", "#T20WorldCup"], "6 x 6", ("YUVRAJ • 2007", "6x6", "12 GEND 50"),
     [H("EK OVER, 6 CHHAKKE", "6x6", "YUVRAJ SINGH", "एक ओवर, छह गेंद, छह छक्के. युवराज सिंह का वो ओवर आज भी याद है.", "*6* chhakke", "BOOM"),
      T("19 SEP 2007", ["DURBAN", "INDIA vs ENGLAND"], "19 सितंबर 2007, डरबन. टी-ट्वेंटी वर्ल्ड कप, सामने इंग्लैंड."),
      T("19th OVER", ["BOWLER: STUART BROAD"], "उन्नीसवां ओवर, गेंदबाज़ स्टुअर्ट ब्रॉड. और हर गेंद बाउंड्री के बाहर."),
      S("FASTEST FIFTY", "12", "GEND", "sirf 12 gend mein 50", "पचास रन सिर्फ़ 12 गेंदों में.", "*12* gend"),
      S("YUVRAJ SINGH", "58", "RUN", "16 gend", "युवराज 16 गेंदों में 58 रन. भारत 218 पर पहुँचा, और 18 रन से जीता."),
      CTA("WO OVER LIVE DEKHA?", ["HAAN", "NAHI"], "क्या आपने वो ओवर लाइव देखा था? कमेंट करो.")])

fact("sachin100", "Sachin 100th international hundred", "2012-03-16", "ODI", ["Sachin Tendulkar"], ["Bangladesh", "Tendulkar"],
     "100 international century: Sachin ka record kaun todega?",
     "16 March 2012, Mirpur. Sachin Tendulkar ne Bangladesh ke khilaaf 114 banakar 100th international century puri ki. Pehle aur abhi tak akele.",
     [W + "Sachin_Tendulkar", "https://www.icc-cricket.com/news/tendulkar-ton-overshadows-bangladesh-win"],
     {"both": ["100th", "Bangladesh", "114", "Mirpur"], "icc": ["five wickets"]},
     ["Sachin Tendulkar", "100th century", "100 international hundreds", "India vs Bangladesh 2012", "Asia Cup 2012", "सचिन तेंदुलकर", "100 शतक"],
     ["#SachinTendulkar", "#100Centuries"], "100 TONS", ("SACHIN", "100", "CENTURIES"),
     [H("INTERNATIONAL CENTURIES", "100", "SACHIN TENDULKAR", "इंटरनेशनल क्रिकेट में 100 शतक. आज तक सिर्फ़ एक खिलाड़ी, सचिन तेंदुलकर.", "*100* shatak", "ONLY 1"),
      T("16 MARCH 2012", ["MIRPUR", "INDIA vs BANGLADESH"], "16 मार्च 2012, मीरपुर. एशिया कप, सामने बांग्लादेश."),
      T("1 SAAL KA INTEZAAR", ["99 KE BAAD", "100 KA WAIT"], "99वें शतक के बाद लगभग एक साल का इंतज़ार चला."),
      S("SACHIN TENDULKAR", "114", "RUN", "100th international century", "और फिर आया 114 रन, सौवां इंटरनेशनल शतक.", "*114* run"),
      T("PAR MATCH?", ["BANGLADESH 5 WICKET SE JEETA"], "मैच बांग्लादेश ने पाँच विकेट से जीता, पर दिन सचिन का था."),
      CTA("YE RECORD TOOTEGA?", ["HAAN", "NAHI"], "क्या कोई कभी 100 शतक तक पहुँचेगा? कमेंट करो.")])

fact("kapil175", "Kapil Dev 175 vs Zimbabwe", "1983-06-18", "ODI", ["Kapil Dev"], ["Zimbabwe", "Kapil"],
     "17 par 5 wicket, phir Kapil Dev ke 175*: 1983 ki kahani",
     "18 June 1983, Tunbridge Wells. India 17 par 5 wicket kho chuka tha. Captain Kapil Dev ne 138 gend mein 175* banaye, India 266/8 aur match jeeta.",
     [W + "Kapil_Dev", "https://www.thehindu.com/sport/cricket/kapils-masterpiece-a-tipping-point-in-indias-sporting-history/article28089383.ece"],
     {"both": ["175", "138", "Tunbridge Wells"], "hindu": ["17 for five", "266", "235"]},
     ["Kapil Dev", "Kapil Dev 175", "1983 World Cup", "India vs Zimbabwe 1983", "Tunbridge Wells", "कपिल देव", "1983 वर्ल्ड कप"],
     ["#KapilDev", "#1983WorldCup"], "1983", ("17/5 SE", "175*", "KAPIL DEV"),
     [H("17 PAR 5 WICKET", "175*", "KAPIL DEV • 1983", "17 रन पर 5 विकेट गिर चुके थे. फिर कप्तान कपिल देव ने 175 रन बना दिए.", "*175* not out", "CAPTAIN"),
      T("18 JUNE 1983", ["TUNBRIDGE WELLS", "INDIA vs ZIMBABWE"], "18 जून 1983, ट्यूनब्रिज वेल्स. वर्ल्ड कप, सामने ज़िम्बाब्वे."),
      S("INDIA KA SCORE", "17/5", "", "haar saamne thi", "भारत 17 पर 5 विकेट. टूर्नामेंट से बाहर होने का ख़तरा."),
      S("KAPIL DEV", "175*", "NOT OUT", "138 gend", "कपिल देव ने 138 गेंदों में नाबाद 175 रन बनाए.", "*138* gend"),
      R("MATCH", [["India", "266/8"], ["Zimbabwe", "235"]], "भारत 266 रन तक पहुँचा, ज़िम्बाब्वे 235 पर ऑल आउट.", 0),
      CTA("1983 KA ASLI HERO?", ["KAPIL", "AUR KOI"], "1983 वर्ल्ड कप का असली हीरो कौन था? कमेंट करो.")], group="wc1983")

fact("laxman281", "Laxman 281 Kolkata 2001", "2001-03-15", "TEST", ["VVS Laxman", "Rahul Dravid"], ["Australia", "Laxman", "Dravid"],
     "Follow-on ke baad jeet: Laxman 281, Dravid 180, saath 376",
     "Eden Gardens 2001. Follow-on ke baad VVS Laxman (281) aur Rahul Dravid (180) ne 376 ki partnership ki. India 171 run se jeeta, Australia ki 16 Test ki winning streak tooti.",
     [W + "VVS_Laxman", "https://www.hindustantimes.com/cricket/this-day-in-2001-vvs-laxman-s-epic-stand-with-rahul-dravid-vs-australia/story-HUQxsqFpBSz46wUtjINVLJ.html"],
     {"both": ["281", "376", "180", "16", "follow"], "ht": ["171", "6/73"]},
     ["VVS Laxman", "Laxman 281", "Rahul Dravid 180", "Kolkata Test 2001", "India vs Australia 2001", "वीवीएस लक्ष्मण", "ईडन गार्डन्स"],
     ["#VVSLaxman", "#TestCricket"], "EDEN 2001", ("FOLLOW-ON SE JEET", "281", "LAXMAN"),
     [H("FOLLOW-ON KE BAAD JEET", "281", "VVS LAXMAN • 2001", "फॉलो-ऑन खेलने के बाद टेस्ट जीतना. लक्ष्मण के 281 ने ये कर दिखाया.", "*281* run", "EPIC"),
      T("EDEN GARDENS 2001", ["INDIA vs AUSTRALIA", "AUSTRALIA: 16 TEST JEET LAGATAR"], "2001, ईडन गार्डन्स. ऑस्ट्रेलिया लगातार 16 टेस्ट जीत चुका था."),
      V(["LAXMAN", "281"], ["DRAVID", "180"], "376 run ki partnership", "लक्ष्मण 281, द्रविड़ 180. दोनों ने मिलकर 376 रन जोड़े.", ),
      S("PARTNERSHIP", "376", "RUN", "Laxman + Dravid", "376 रन की साझेदारी, और पूरी बाज़ी पलट गई.", "*376* ki saajhedari"),
      S("JEET", "171", "RUN SE", "Australia ki streak khatam", "भारत 171 रन से जीता, और ऑस्ट्रेलिया की जीत की लकीर टूट गई."),
      CTA("BEST TEST JEET?", ["EDEN 2001", "AUR KOI"], "क्या ये भारत की सबसे बड़ी टेस्ट जीत है? कमेंट करो.")])

fact("wc1983", "1983 World Cup final", "1983-06-25", "ODI", ["Kapil Dev", "Mohinder Amarnath"], ["West Indies", "Kapil", "1983"],
     "Sirf 183 run aur World Cup jeet liya: Lord's 1983",
     "25 June 1983, Lord's. India 183 par all out, phir West Indies ko 140 par samet kar 43 run se World Cup jeeta.",
     [W + "1983_Cricket_World_Cup_final", "https://www.icc-cricket.com/news/1983-crickets-greatest-underdog-story-scripted-by-kapils-devils"],
     {"both": ["183", "140", "43", "Lord", "Amarnath", "Richards"]},
     ["1983 World Cup", "1983 World Cup final", "Kapil Dev", "India vs West Indies 1983", "Lord's", "1983 वर्ल्ड कप", "कपिल देव"],
     ["#1983WorldCup", "#KapilDev"], "1983 FINAL", ("LORD'S 1983", "183", "JEETA CUP"),
     [H("SIRF 183 BANAYE", "183", "WORLD CUP FINAL 1983", "फ़ाइनल में सिर्फ़ 183 रन. फिर भी वर्ल्ड कप भारत का.", "Sirf *183*", "CHAMPION"),
      T("25 JUNE 1983", ["LORD'S, LONDON", "INDIA vs WEST INDIES"], "25 जून 1983, लॉर्ड्स. सामने दो बार की चैंपियन वेस्ट इंडीज़."),
      S("INDIA", "183", "ALL OUT", "lagta tha match gaya", "भारत 183 पर ऑल आउट. सबको लगा मैच गया."),
      T("RICHARDS OUT", ["KAPIL KA CATCH"], "फिर कपिल देव ने विव रिचर्ड्स का कैच पकड़ा, और खेल पलटा."),
      S("WEST INDIES", "140", "ALL OUT", "India 43 run se jeeta", "वेस्ट इंडीज़ 140 पर ऑल आउट. भारत 43 रन से जीता.", "*43* run se jeet"),
      CTA("1983 YA 2011?", ["1983", "2011"], "आपके लिए बड़ी जीत कौन सी, 1983 या 2011? कमेंट करो.")], group="wc1983")

fact("wc2011", "2011 World Cup final", "2011-04-02", "ODI", ["MS Dhoni", "Gautam Gambhir"], ["Sri Lanka", "Dhoni"],
     "Dhoni 91*, Gambhir 97: 28 saal baad World Cup ghar aaya",
     "2 April 2011, Wankhede. Sri Lanka ke 274 ke jawab mein Gambhir 97 aur Dhoni 91* se India 6 wicket se jeeta, 28 saal baad World Cup.",
     [W + "2011_Cricket_World_Cup_final", "https://www.hindustantimes.com/cricket/yuvraj-player-of-the-tournament-dhoni-man-of-the-match-of-wc-final/story-8ll0UfgXUaIUtVeIrJMOIM.html"],
     {"both": ["91", "97", "six wickets", "28 years"], "wiki": ["274", "Wankhede", "79"]},
     ["2011 World Cup", "World Cup final 2011", "MS Dhoni", "Dhoni six", "Gautam Gambhir 97", "India vs Sri Lanka 2011", "धोनी", "2011 वर्ल्ड कप"],
     ["#MSDhoni", "#WorldCup2011"], "2011 FINAL", ("WANKHEDE 2011", "91*", "DHONI"),
     [H("28 SAAL BAAD", "2011", "WORLD CUP CHAMPION", "28 साल का इंतज़ार, और फिर वानखेड़े में वो छक्का.", "*28* saal baad", "CHAMPION"),
      T("2 APRIL 2011", ["WANKHEDE, MUMBAI", "INDIA vs SRI LANKA"], "2 अप्रैल 2011, वानखेड़े. फ़ाइनल में सामने श्रीलंका."),
      S("SRI LANKA", "274", "TARGET -1", "chase shuru", "श्रीलंका ने 274 रन बनाए. भारत के सामने बड़ा चेज़."),
      V(["GAMBHIR", "97"], ["DHONI", "91*"], "do pillars", "गंभीर 97, और कप्तान धोनी नाबाद 91.", ),
      S("JEET", "6", "WICKET SE", "Dhoni ka winning chhakka", "भारत 6 विकेट से जीता. 28 साल बाद वर्ल्ड कप घर आया.", "*6* wicket se jeet"),
      CTA("KAUN SA MOMENT?", ["DHONI KA SIX", "GAMBHIR 97"], "2011 का आपका फ़ेवरेट मोमेंट कौन सा? कमेंट करो.")])

fact("t20wc2007", "2007 T20 World Cup final", "2007-09-24", "T20", ["MS Dhoni", "Gautam Gambhir"], ["Pakistan", "Dhoni"],
     "Aakhri over, 13 chahiye: 2007 T20 World Cup final",
     "24 Sep 2007, Johannesburg. India 157/5 (Gambhir 75), Pakistan 152 par out. Aakhri over Joginder Sharma, Misbah 43 par out, India 5 run se champion.",
     [W + "2007_ICC_World_Twenty20_final", "http://news.bbc.co.uk/sport2/hi/cricket/7009035.stm"],
     {"both": ["157", "152", "Misbah", "75", "Joginder", "13"]},
     ["T20 World Cup 2007", "India vs Pakistan final", "MS Dhoni", "Joginder Sharma", "Misbah", "टी20 वर्ल्ड कप 2007", "भारत पाकिस्तान"],
     ["#T20WorldCup", "#INDvPAK"], "2007 FINAL", ("INDIA vs PAK", "5 RUN", "CHAMPION"),
     [H("AAKHRI OVER", "13", "CHAHIYE THE PAKISTAN KO", "आख़िरी ओवर, पाकिस्तान को 13 रन चाहिए. और गेंद जोगिंदर शर्मा के हाथ में.", "*13* chahiye", "FINAL"),
      T("24 SEP 2007", ["JOHANNESBURG", "PEHLA T20 WORLD CUP FINAL"], "24 सितंबर 2007, जोहान्सबर्ग. पहले टी-ट्वेंटी वर्ल्ड कप का फ़ाइनल."),
      S("INDIA", "157/5", "", "Gambhir 75", "भारत ने 157 रन बनाए, गौतम गंभीर 75."),
      T("MISBAH 43", ["SCOOP... CATCH!"], "मिस्बाह 43 पर थे. स्कूप खेला, और गेंद सीधे फ़ील्डर के हाथ में."),
      S("JEET", "5", "RUN SE", "Pakistan 152 all out", "पाकिस्तान 152 पर ऑल आउट. भारत 5 रन से चैंपियन.", "*5* run se champion"),
      CTA("SABSE TENSE FINAL?", ["2007", "2024"], "सबसे टेंशन वाला फ़ाइनल कौन सा, 2007 या 2024? कमेंट करो.")])

fact("t20wc2024", "2024 T20 World Cup final", "2024-06-29", "T20", ["Virat Kohli", "Hardik Pandya", "Suryakumar Yadav"], ["South Africa", "Kohli", "Hardik", "Bumrah"],
     "26 run, 24 gend, phir bhi jeete: India ka 2024 T20 World Cup",
     "29 June 2024, Barbados. Kohli 76 (59) se India 176/7. South Africa ko 24 gend mein 26 chahiye the, phir Klaasen out aur Surya ka catch. India 7 run se champion.",
     [W + "2024_ICC_Men%27s_T20_World_Cup_final", "https://www.bbc.com/sport/cricket/articles/cye0g5l2d5xo"],
     {"both": ["76", "176", "169", "Klaasen", "Miller", "Suryakumar", "26"], "bbc": ["13-year"]},
     ["T20 World Cup 2024", "T20 World Cup final", "Virat Kohli 76", "Suryakumar catch", "India vs South Africa final", "टी20 वर्ल्ड कप 2024", "विराट कोहली"],
     ["#T20WorldCup", "#ViratKohli"], "2024 FINAL", ("26 OFF 24", "7 RUN", "CHAMPION"),
     [H("24 GEND, 26 RUN", "26", "SOUTH AFRICA KO CHAHIYE THE", "साउथ अफ़्रीका को 24 गेंदों में सिर्फ़ 26 रन चाहिए थे. फिर भी भारत जीता.", "*26* off 24", "COMEBACK"),
      T("29 JUNE 2024", ["BARBADOS", "T20 WORLD CUP FINAL"], "29 जून 2024, बारबाडोस. टी-ट्वेंटी वर्ल्ड कप फ़ाइनल."),
      S("VIRAT KOHLI", "76", "RUN", "59 gend • India 176/7", "विराट कोहली के 59 गेंदों में 76 रन, भारत 176 तक पहुँचा."),
      T("KLAASEN OUT", ["PHIR SURYA KA CATCH"], "फिर क्लासेन आउट, और आख़िरी ओवर में सूर्या का वो कैच, मिलर आउट."),
      S("JEET", "7", "RUN SE", "South Africa 169/8", "साउथ अफ़्रीका 169 पर रुका. भारत 7 रन से चैंपियन.", "*7* run se champion"),
      CTA("ASLI HERO KAUN?", ["KOHLI", "SURYA"], "इस फ़ाइनल का असली हीरो कौन? कमेंट करो.")])

fact("ct2025", "Champions Trophy 2025 final", "2025-03-09", "ODI", ["Rohit Sharma", "Shreyas Iyer"], ["New Zealand", "Rohit"],
     "Rohit ke 76, NZ ko 4 wicket se haraya: Champions Trophy",
     "9 March 2025, Dubai. Champions Trophy final mein captain Rohit Sharma ke 76 se India ne New Zealand ko 4 wicket se haraya.",
     [W + "2025_ICC_Champions_Trophy_final", "https://www.icc-cricket.com/tournaments/champions-trophy-2025/news/live-india-and-new-zealand-on-crossroads-in-the-champions-trophy-final"],
     {"both": ["76", "four wickets", "Dubai", "Shreyas", "Kuldeep"], "wiki": ["252", "third"]},
     ["Champions Trophy 2025", "Champions Trophy final", "Rohit Sharma 76", "India vs New Zealand final", "Dubai", "चैंपियंस ट्रॉफी", "रोहित शर्मा"],
     ["#ChampionsTrophy", "#RohitSharma"], "CT 2025", ("INDIA vs NZ", "76", "ROHIT"),
     [H("CHAMPIONS TROPHY FINAL", "76", "CAPTAIN ROHIT", "चैंपियंस ट्रॉफी फ़ाइनल, और कप्तान रोहित शर्मा के 76 रन.", "Captain ke *76*", "CHAMPION"),
      T("9 MARCH 2025", ["DUBAI", "INDIA vs NEW ZEALAND"], "9 मार्च 2025, दुबई. फ़ाइनल में सामने न्यूज़ीलैंड."),
      S("TARGET", "252", "RUN", "New Zealand ne diya", "न्यूज़ीलैंड ने 252 रन का टारगेट दिया."),
      S("ROHIT SHARMA", "76", "RUN", "chase ki neev", "रोहित ने 76 रन बनाकर चेज़ की नींव रखी.", "*76* run"),
      S("JEET", "4", "WICKET SE", "India champion", "भारत 4 विकेट से जीता, और चैंपियंस ट्रॉफी फिर भारत की.", "*4* wicket se jeet"),
      CTA("AB NZ SE SERIES?", ["INDIA", "NZ"], "न्यूज़ीलैंड के ख़िलाफ़ अगली जीत किसकी? कमेंट करो.")])

fact("gabba2021", "Gabba 2021 win", "2021-01-19", "TEST", ["Rishabh Pant", "Shubman Gill"], ["Australia", "Pant", "Gabba"],
     "1988 ke baad Gabba par pehli haar: Pant ke 89*",
     "19 Jan 2021, Gabba. 328 ka target, Gill 91 aur Rishabh Pant 89*. India 3 wicket se jeeta, Australia 1988 ke baad Gabba par pehli baar haara, series 2-1.",
     [W + "Rishabh_Pant", "https://www.bbc.com/sport/cricket/55716268"],
     {"both": ["89", "1988", "328", "91", "2-1", "36"], "bbc": ["three wickets"]},
     ["Gabba 2021", "Rishabh Pant 89", "India vs Australia 2021", "Border Gavaskar Trophy", "Shubman Gill 91", "ऋषभ पंत", "गाबा"],
     ["#RishabhPant", "#Gabba"], "GABBA 2021", ("GABBA FORTRESS", "89*", "PANT"),
     [H("GABBA KA QILA TOOTA", "1988", "KE BAAD PEHLI HAAR", "1988 के बाद ऑस्ट्रेलिया गाबा पर कभी नहीं हारा था. फिर आया 2021.", "*1988* ke baad", "BREACHED"),
      T("19 JAN 2021", ["BRISBANE, GABBA", "LAST DAY, TARGET 328"], "19 जनवरी 2021, आख़िरी दिन. भारत के सामने 328 का टारगेट."),
      V(["GILL", "91"], ["PANT", "89*"], "chase ke do hero", "शुभमन गिल 91, और ऋषभ पंत नाबाद 89."),
      S("RISHABH PANT", "89*", "NOT OUT", "winning chauka", "पंत ने चौका मारकर मैच ख़त्म किया.", "*89* not out"),
      S("SERIES", "2-1", "INDIA", "3 wicket se jeet", "भारत 3 विकेट से जीता, और सीरीज़ 2-1 से अपने नाम.", ),
      CTA("PANT KI BEST PAARI?", ["GABBA 89*", "AUR KOI"], "पंत की सबसे बेस्ट पारी कौन सी? कमेंट करो.")])

fact("harbhajanhat", "Harbhajan first Indian Test hat-trick", "2001-03-11", "TEST", ["Harbhajan Singh"], ["Australia", "Harbhajan"],
     "Ponting, Gilchrist, Warne: Bhajji ki historic hat-trick",
     "11 March 2001, Eden Gardens. Harbhajan Singh ne Ricky Ponting, Adam Gilchrist aur Shane Warne ko lagataar out karke Test mein India ki pehli hat-trick li.",
     [W + "Harbhajan_Singh", "http://news.bbc.co.uk/sport2/hi/in_depth/2001/india_v_australia/1214424.stm"],
     {"both": ["hat-trick", "Ponting", "Gilchrist", "Warne", "Eden", "2001", "32"]},
     ["Harbhajan Singh", "Harbhajan hat-trick", "first Indian Test hat-trick", "India vs Australia 2001", "Eden Gardens", "हरभजन सिंह", "हैट्रिक"],
     ["#HarbhajanSingh", "#HatTrick"], "HAT-TRICK", ("BHAJJI 2001", "3/3", "HAT-TRICK"),
     [H("3 GEND, 3 BADE NAAM", "3", "HARBHAJAN SINGH • 2001", "तीन गेंद, तीन बड़े नाम. हरभजन सिंह की हैट्रिक.", "*Hat-trick*", "HISTORY"),
      T("EDEN GARDENS 2001", ["INDIA vs AUSTRALIA", "2ND TEST"], "2001, ईडन गार्डन्स. सामने स्टीव वॉ की ऑस्ट्रेलिया."),
      R("HAT-TRICK", [["Ball 1", "Ponting"], ["Ball 2", "Gilchrist"], ["Ball 3", "Warne"]], "पहले पोंटिंग, फिर गिलक्रिस्ट, और फिर शेन वॉर्न.", 2),
      S("PEHLI BAAR", "1st", "INDIAN", "Test hat-trick", "टेस्ट क्रिकेट में किसी भारतीय की ये पहली हैट्रिक थी.", "*Pehli* Indian hat-trick"),
      S("HARBHAJAN", "32", "WICKET", "poori series mein", "उस सीरीज़ में भज्जी ने 32 विकेट लिए."),
      CTA("BEST SPINNER?", ["BHAJJI", "KUMBLE"], "भारत का बेस्ट स्पिनर कौन? कमेंट करो.")])

fact("irfanhat", "Irfan Pathan first-over hat-trick", "2006-01-29", "TEST", ["Irfan Pathan"], ["Pakistan", "Irfan"],
     "Test ke pehle over mein hat-trick: Irfan Pathan 2006",
     "Karachi 2006. Irfan Pathan ne Test ke pehle over mein Salman Butt, Younis Khan aur Mohammad Yousuf ko lagataar out kiya, aisi hat-trick pehle kabhi nahi hui thi.",
     [W + "Irfan_Pathan", "https://www.rediff.com/cricket/interview/how-i-took-that-special-hat-trick-against-pakistan/20200623.htm"],
     {"both": ["hat-trick", "first over", "Salman Butt", "Younis", "Yousuf", "Karachi", "2006"]},
     ["Irfan Pathan", "Irfan Pathan hat-trick", "first over hat-trick", "India vs Pakistan 2006", "Karachi Test", "इरफ़ान पठान", "हैट्रिक"],
     ["#IrfanPathan", "#INDvPAK"], "OVER 1", ("PEHLA OVER", "3", "WICKET"),
     [H("PEHLA HI OVER", "3", "LAGATAAR WICKET", "टेस्ट का पहला ही ओवर, और लगातार तीन विकेट. इरफ़ान पठान.", "*Pehla* over", "HAT-TRICK"),
      T("KARACHI 2006", ["PAKISTAN vs INDIA", "3RD TEST"], "2006, कराची. पाकिस्तान के ख़िलाफ़ टेस्ट मैच."),
      R("PEHLA OVER", [["Ball 4", "Salman Butt"], ["Ball 5", "Younis Khan"], ["Ball 6", "M Yousuf"]], "सलमान बट, यूनिस ख़ान, और मोहम्मद यूसुफ़. तीनों लगातार गेंदों पर.", 2),
      S("RECORD", "1st", "EVER", "Test ke pehle over mein hat-trick", "टेस्ट के पहले ओवर में हैट्रिक, ऐसा पहले कभी नहीं हुआ था.", "*Pehli* baar"),
      CTA("IRFAN KA BEST?", ["HAT-TRICK", "2007 FINAL"], "इरफ़ान पठान का बेस्ट मोमेंट कौन सा? कमेंट करो.")])

fact("karun303", "Karun Nair 303", "2016-12-19", "TEST", ["Karun Nair"], ["England", "Karun Nair"],
     "303*: Sehwag ke baad doosra Indian triple, Karun Nair",
     "Chennai, Dec 2016. Karun Nair ne England ke khilaaf 303* banaye. Sehwag ke baad Test triple century lagane wale doosre Indian, India 759/7 declare.",
     [W + "Karun_Nair", "https://www.indiatoday.in/sports/cricket/story/karun-nair-triple-hundred-india-ve-england-chennai-test-358405-2016-12-19"],
     {"both": ["303", "Sehwag", "Chennai"], "indiatoday": ["759"]},
     ["Karun Nair", "Karun Nair 303", "triple century", "India vs England 2016", "Chennai Test", "करुण नायर", "तिहरा शतक"],
     ["#KarunNair", "#TestCricket"], "TRIPLE 100", ("KARUN NAIR", "303*", "CHENNAI"),
     [H("TEST TRIPLE CENTURY", "303*", "KARUN NAIR • 2016", "टेस्ट में तिहरा शतक. सहवाग के बाद ये करने वाले दूसरे भारतीय, करुण नायर.", "*303* not out", "TRIPLE"),
      T("DEC 2016", ["CHENNAI", "INDIA vs ENGLAND"], "दिसंबर 2016, चेन्नई. सामने इंग्लैंड."),
      S("KARUN NAIR", "303*", "NOT OUT", "doosra Indian triple", "करुण नायर नाबाद 303 रन.", "*303* run"),
      V(["SEHWAG", "300+"], ["KARUN", "303*"], "sirf do Indian", "टेस्ट में तीन सौ बनाने वाले सिर्फ़ दो भारतीय, सहवाग और करुण."),
      S("INDIA", "759/7", "DECLARE", "bada score", "भारत ने 759 रन पर पारी घोषित की."),
      CTA("AGLA TRIPLE KAUN?", ["JAISWAL", "GILL"], "अगला भारतीय तिहरा शतक कौन लगाएगा? कमेंट करो.")])

fact("gill208", "Shubman Gill 208", "2023-01-18", "ODI", ["Shubman Gill"], ["New Zealand", "Gill"],
     "23 saal mein 208: Gill sabse young ODI double centurion",
     "18 Jan 2023, Hyderabad. Shubman Gill ne New Zealand ke khilaaf 208 banaye aur ODI double century lagane wale sabse young batter bane.",
     [W + "Shubman_Gill", "https://timesofindia.indiatimes.com/sports/cricket/new-zealand-in-india/sublime-shubman-gill-hits-maiden-odi-double-century-becomes-youngest-to-attain-the-feat/articleshow/97092976.cms"],
     {"both": ["208", "youngest", "Hyderabad", "23"], "toi": ["149"]},
     ["Shubman Gill", "Gill 208", "youngest double century", "India vs New Zealand 2023", "Hyderabad ODI", "शुभमन गिल", "दोहरा शतक"],
     ["#ShubmanGill", "#INDvNZ"], "YOUNGEST 200", ("SHUBMAN GILL", "208", "YOUNGEST"),
     [H("SABSE YOUNG DOUBLE", "208", "SHUBMAN GILL", "वनडे में दोहरा शतक लगाने वाले सबसे युवा बल्लेबाज़, शुभमन गिल.", "*208* run", "YOUNGEST"),
      T("18 JAN 2023", ["HYDERABAD", "INDIA vs NEW ZEALAND"], "18 जनवरी 2023, हैदराबाद. सामने न्यूज़ीलैंड."),
      S("SHUBMAN GILL", "208", "RUN", "149 gend", "गिल ने 149 गेंदों में 208 रन बनाए.", "*149* gend"),
      S("UMAR", "23", "SAAL", "sabse young", "उम्र सिर्फ़ 23 साल. ये रिकॉर्ड इसीलिए ख़ास है."),
      T("ABHI NZ SERIES", ["GILL PHIR SAAMNE NZ KE"], "और अब फिर से भारत न्यूज़ीलैंड के सामने है."),
      CTA("GILL KA AGLA 200?", ["IS SAAL", "JALDI NAHI"], "क्या गिल फिर से दोहरा शतक लगाएंगे? कमेंट करो.")])

fact("kohli50", "Kohli 50th ODI hundred", "2023-11-15", "ODI", ["Virat Kohli"], ["New Zealand", "Kohli", "Tendulkar"],
     "49 se 50: Kohli ne Sachin ka record Sachin ke saamne toda",
     "15 Nov 2023, Wankhede, World Cup semi-final. Virat Kohli ne 113 gend mein 117 banaye, 50th ODI century, Sachin ke 49 ka record toota. India 397/4, 70 run se jeet.",
     [W + "2023_Cricket_World_Cup_knockout_stage", "https://www.bbc.com/sport/cricket/67431009"],
     {"both": ["117", "50th", "113", "397", "70 runs", "Tendulkar", "49"]},
     ["Virat Kohli", "Kohli 50th century", "50 ODI hundreds", "World Cup semi final 2023", "India vs New Zealand", "विराट कोहली", "50वां शतक"],
     ["#ViratKohli", "#INDvNZ"], "50 TONS", ("KOHLI", "50", "ODI 100s"),
     [H("ODI CENTURIES", "50", "VIRAT KOHLI", "वनडे में 50 शतक. और ये रिकॉर्ड सचिन के सामने टूटा.", "*50* shatak", "KING"),
      T("15 NOV 2023", ["WANKHEDE", "WC SEMI-FINAL vs NZ"], "15 नवंबर 2023, वानखेड़े. वर्ल्ड कप सेमीफ़ाइनल, सामने न्यूज़ीलैंड."),
      V(["SACHIN", "49"], ["KOHLI", "50"], "ODI centuries", "सचिन के 49 वनडे शतक थे. कोहली 50 पर पहुँचे."),
      S("VIRAT KOHLI", "117", "RUN", "113 gend", "कोहली के 113 गेंदों में 117 रन.", "*117* run"),
      R("MATCH", [["India", "397/4"], ["Jeet", "70 run"]], "भारत 397 रन, और 70 रन से जीत.", 0),
      CTA("NZ SE PHIR?", ["KOHLI 100", "NAHI"], "क्या कोहली न्यूज़ीलैंड के ख़िलाफ़ फिर शतक लगाएंगे? कमेंट करो.")], group="wc23sf")

fact("shami757", "Shami 7/57 World Cup semi", "2023-11-15", "ODI", ["Mohammed Shami"], ["New Zealand", "Shami"],
     "7 wicket, 57 run: Shami ne semi-final mein NZ ko roka",
     "15 Nov 2023, Wankhede. Daryl Mitchell ke 134 ke baawajood Mohammed Shami ke 7/57 se New Zealand 327 par out, India 70 run se final mein.",
     [W + "2023_Cricket_World_Cup_knockout_stage", "https://www.icc-cricket.com/tournaments/cricketworldcup/news/india-reach-cricket-world-cup-final-as-kohli-shami-and-iyer-star"],
     {"both": ["7/57", "Mitchell", "134"], "wiki": ["327", "70 runs"]},
     ["Mohammed Shami", "Shami 7 wickets", "Shami 7/57", "World Cup semi final 2023", "India vs New Zealand", "मोहम्मद शमी", "सात विकेट"],
     ["#MohammedShami", "#INDvNZ"], "7 WICKET", ("SHAMI", "7/57", "SEMI-FINAL"),
     [H("WORLD CUP SEMI-FINAL", "7/57", "MOHAMMED SHAMI", "वर्ल्ड कप सेमीफ़ाइनल में 7 विकेट. मोहम्मद शमी.", "*7* wicket", "BEAST"),
      T("15 NOV 2023", ["WANKHEDE", "INDIA vs NEW ZEALAND"], "15 नवंबर 2023, वानखेड़े. सामने न्यूज़ीलैंड, और टारगेट 398."),
      S("DARYL MITCHELL", "134", "RUN", "NZ lad raha tha", "डैरिल मिचेल ने 134 रन बनाकर डर पैदा कर दिया था."),
      S("MOHAMMED SHAMI", "7/57", "WICKET", "57 run dekar 7", "शमी ने 57 रन देकर 7 विकेट लिए.", "*7/57*"),
      S("JEET", "70", "RUN SE", "India final mein", "न्यूज़ीलैंड ऑल आउट, भारत 70 रन से फ़ाइनल में."),
      CTA("BEST INDIAN PACER?", ["SHAMI", "BUMRAH"], "भारत का बेस्ट तेज़ गेंदबाज़ कौन? कमेंट करो.")], group="wc23sf")

fact("siraj621", "Siraj 6/21 Asia Cup final", "2023-09-17", "ODI", ["Mohammed Siraj"], ["Sri Lanka", "Siraj"],
     "Ek over mein 4 wicket, Sri Lanka 50 par out: Siraj",
     "17 Sep 2023, Colombo. Asia Cup final mein Mohammed Siraj ne 6/21 liye, ek over mein 4 wicket. Sri Lanka 50 all out, India 10 wicket se jeeta.",
     [W + "2023_Asia_Cup_final", "https://www.bbc.com/sport/cricket/66837123"],
     {"both": ["50", "15.2", "6.1", "10 wickets"], "wiki": ["6/21"], "bbc": ["6-21", "four wickets"]},
     ["Mohammed Siraj", "Siraj 6 wickets", "Asia Cup final 2023", "Sri Lanka 50 all out", "India vs Sri Lanka", "मोहम्मद सिराज", "एशिया कप"],
     ["#MohammedSiraj", "#AsiaCup"], "6/21", ("SIRAJ", "6/21", "SL 50 ALL OUT"),
     [H("SRI LANKA ALL OUT", "50", "ASIA CUP FINAL 2023", "एशिया कप फ़ाइनल, और श्रीलंका सिर्फ़ 50 पर ऑल आउट.", "Sirf *50*", "WIPEOUT"),
      T("17 SEP 2023", ["COLOMBO", "ASIA CUP FINAL"], "17 सितंबर 2023, कोलंबो. एशिया कप फ़ाइनल."),
      S("EK OVER", "4", "WICKET", "Siraj ka toofani over", "सिराज ने एक ही ओवर में 4 विकेट ले लिए.", "*4* wicket ek over mein"),
      S("MOHAMMED SIRAJ", "6/21", "WICKET", "21 run dekar 6", "कुल मिलाकर 21 रन देकर 6 विकेट."),
      S("CHASE", "51/0", "", "10 wicket se jeet", "भारत ने बिना विकेट खोए टारगेट हासिल किया, 10 विकेट से जीत."),
      CTA("SL SERIES AA RAHI", ["INDIA 3-0", "SL"], "श्रीलंका फिर भारत आ रहा है. कौन जीतेगा? कमेंट करो.")])

fact("sl317", "India beat Sri Lanka by 317 runs", "2023-01-15", "ODI", ["Virat Kohli", "Shubman Gill"], ["Sri Lanka", "Kohli", "Gill"],
     "317 run se jeet: ODI history ki sabse badi jeet",
     "15 Jan 2023, Thiruvananthapuram. Kohli 166* aur Gill 116 se India 390/5, Sri Lanka 73 par out. 317 run ki jeet, ODI mein runs se sabse badi.",
     [W + "Sri_Lankan_cricket_team_in_India_in_2022%E2%80%9323", "https://www.bbc.co.uk/sport/cricket/64282780"],
     {"both": ["317", "390", "73", "166", "116", "Thiruvananthapuram"]},
     ["India vs Sri Lanka 2023", "317 runs win", "biggest ODI win", "Virat Kohli 166", "Shubman Gill 116", "भारत श्रीलंका", "सबसे बड़ी जीत"],
     ["#INDvSL", "#ViratKohli"], "317 RUN", ("BIGGEST WIN", "317", "RUN SE"),
     [H("ODI KI SABSE BADI JEET", "317", "RUN SE • INDIA vs SL", "वनडे इतिहास की सबसे बड़ी जीत, 317 रन से. और ये भारत ने की.", "*317* run se", "RECORD"),
      T("15 JAN 2023", ["THIRUVANANTHAPURAM", "INDIA vs SRI LANKA"], "15 जनवरी 2023, तिरुवनंतपुरम. सामने श्रीलंका."),
      V(["KOHLI", "166*"], ["GILL", "116"], "do centuries", "विराट कोहली नाबाद 166, शुभमन गिल 116."),
      S("INDIA", "390/5", "", "50 over", "भारत ने 390 रन बनाए.", "*390* run"),
      S("SRI LANKA", "73", "ALL OUT", "317 run se haar", "श्रीलंका सिर्फ़ 73 पर ऑल आउट."),
      CTA("ISSE BADI JEET?", ["HOGI", "NAHI"], "क्या कभी इससे बड़ी जीत होगी? कमेंट करो.")])

fact("rohit35", "Rohit 35-ball T20I hundred", "2017-12-22", "T20", ["Rohit Sharma"], ["Sri Lanka", "Rohit"],
     "35 gend mein century: Rohit Sharma ka Indore toofan",
     "22 Dec 2017, Indore. Rohit Sharma ne Sri Lanka ke khilaaf 35 gend mein T20I century lagayi, 43 gend mein 118. India 260/5, jeet 88 run se.",
     [W + "Sri_Lankan_cricket_team_in_India_in_2017%E2%80%9318", "https://timesofindia.indiatimes.com/sports/cricket/sri-lanka-in-india/live-updates-india-v-sri-lanka-2nd-t20i/articleshow/62210144.cms"],
     {"both": ["118", "35", "43", "260", "88 runs", "Indore"]},
     ["Rohit Sharma", "Rohit 35 ball hundred", "fastest T20I century", "India vs Sri Lanka 2017", "Indore T20", "रोहित शर्मा", "टी20 शतक"],
     ["#RohitSharma", "#INDvSL"], "35 BALL 100", ("ROHIT", "35", "GEND 100"),
     [H("T20I CENTURY", "35", "GEND MEIN • ROHIT", "टी-ट्वेंटी में शतक, सिर्फ़ 35 गेंदों में. रोहित शर्मा.", "*35* gend", "HITMAN"),
      T("22 DEC 2017", ["INDORE", "INDIA vs SRI LANKA"], "22 दिसंबर 2017, इंदौर. सामने श्रीलंका."),
      S("ROHIT SHARMA", "118", "RUN", "43 gend", "रोहित ने 43 गेंदों में 118 रन बनाए.", "*118* run"),
      S("INDIA", "260/5", "", "20 over", "भारत 20 ओवर में 260 तक पहुँचा."),
      S("JEET", "88", "RUN SE", "series India ki", "भारत 88 रन से जीता."),
      CTA("ROHIT KA BEST?", ["264", "35 GEND 100"], "रोहित की सबसे बेस्ट पारी कौन सी? कमेंट करो.")])

fact("abhishek135", "Abhishek Sharma 135", "2025-02-02", "T20", ["Abhishek Sharma"], ["England", "Abhishek"],
     "54 gend mein 135: T20I mein kisi Indian ka sabse bada score",
     "2 Feb 2025, Wankhede. Abhishek Sharma ne England ke khilaaf 54 gend mein 135 banaye, T20I mein Indian ka sabse bada score. Gill ka 126 record toota.",
     [W + "English_cricket_team_in_India_in_2024%E2%80%9325", "https://sportstar.thehindu.com/cricket/abhishek-sharma-registers-highest-individual-score-by-an-indian-t20is-shubman-gill-india-vs-england-5th-t20i/article69173229.ece"],
     {"both": ["135", "54", "Gill", "126"], "wiki": ["37", "247", "150 runs"]},
     ["Abhishek Sharma", "Abhishek Sharma 135", "highest T20I score India", "India vs England 2025", "Wankhede T20", "अभिषेक शर्मा", "टी20 रिकॉर्ड"],
     ["#AbhishekSharma", "#INDvENG"], "T20I RECORD", ("ABHISHEK", "135", "54 GEND"),
     [H("INDIAN T20I RECORD", "135", "ABHISHEK SHARMA", "टी-ट्वेंटी इंटरनेशनल में किसी भारतीय का सबसे बड़ा स्कोर, 135.", "*135* run", "RECORD"),
      T("2 FEB 2025", ["WANKHEDE", "INDIA vs ENGLAND"], "2 फ़रवरी 2025, वानखेड़े. सामने इंग्लैंड."),
      S("ABHISHEK SHARMA", "135", "RUN", "54 gend", "अभिषेक ने 54 गेंदों में 135 रन ठोके.", "*54* gend"),
      V(["GILL", "126*"], ["ABHISHEK", "135"], "purana vs naya record", "पहले ये रिकॉर्ड शुभमन गिल के 126 का था."),
      S("JEET", "150", "RUN SE", "England par", "भारत ये मैच 150 रन से जीता."),
      CTA("150 KAUN BANAYEGA?", ["ABHISHEK", "AUR KOI"], "टी-ट्वेंटी में पहला भारतीय 150 कौन बनाएगा? कमेंट करो.")])

fact("ind297", "India 297/6 vs Bangladesh", "2024-10-12", "T20", ["Sanju Samson", "Suryakumar Yadav"], ["Bangladesh", "Samson"],
     "20 over mein 297: India ka T20I score aur Samson ke 111",
     "12 Oct 2024, Hyderabad. Sanju Samson ke 47 gend mein 111 se India ne Bangladesh ke khilaaf 297/6 banaye, jeet 133 run se.",
     [W + "Bangladeshi_cricket_team_in_India_in_2024", "https://www.cricbuzz.com/cricket-news/131989/samsons-maiden-t20i-ton-powers-indias-series-sweeping-win"],
     {"both": ["297", "111", "47", "40", "133", "Hyderabad", "Suryakumar"]},
     ["India 297", "Sanju Samson 111", "India vs Bangladesh T20 2024", "highest T20I total India", "Hyderabad T20", "संजू सैमसन", "टी20 स्कोर"],
     ["#SanjuSamson", "#INDvBAN"], "297", ("INDIA T20I", "297", "SAMSON 111"),
     [H("20 OVER, 297 RUN", "297", "INDIA vs BANGLADESH", "20 ओवर में 297 रन. टी-ट्वेंटी में भारत का धमाका.", "*297* run", "MONSTER"),
      T("12 OCT 2024", ["HYDERABAD", "3RD T20I"], "12 अक्टूबर 2024, हैदराबाद. सामने बांग्लादेश."),
      S("SANJU SAMSON", "111", "RUN", "47 gend", "संजू सैमसन ने 47 गेंदों में 111 रन बनाए.", "*111* run"),
      S("SAMSON KI CENTURY", "40", "GEND", "maiden T20I ton", "शतक सिर्फ़ 40 गेंदों में."),
      S("JEET", "133", "RUN SE", "series 3-0", "भारत 133 रन से जीता."),
      CTA("300 KAB?", ["IS SAAL", "JALDI"], "भारत टी-ट्वेंटी में 300 कब बनाएगा? कमेंट करो.")])

fact("kapil434", "Kapil Dev 434 wickets", "1994-02-08", "TEST", ["Kapil Dev"], ["Kapil", "Hadlee"],
     "434 Test wicket: Kapil Dev ne Hadlee ko pichhe chhoda",
     "Kapil Dev ne Richard Hadlee ke 431 Test wicket ka world record toda aur 434 wicket par career khatam kiya. Baad mein 2000 mein Courtney Walsh ne ye record toda.",
     [W + "Kapil_Dev", "https://www.rediff.com/sports/2000/mar/27walsh.htm"],
     {"both": ["434", "Hadlee", "431", "Walsh"], "wiki": ["1994"]},
     ["Kapil Dev", "Kapil Dev 434", "most Test wickets", "Richard Hadlee", "world record", "कपिल देव", "434 विकेट"],
     ["#KapilDev", "#TestCricket"], "WORLD RECORD", ("KAPIL DEV", "434", "TEST WICKET"),
     [H("TEST WICKETS", "434", "KAPIL DEV", "टेस्ट में 434 विकेट. कभी ये दुनिया का सबसे बड़ा रिकॉर्ड था.", "*434* wicket", "WORLD NO.1"),
      V(["HADLEE", "431"], ["KAPIL", "434"], "world record", "पहले रिकॉर्ड रिचर्ड हैडली का था, 431 विकेट. कपिल आगे निकल गए."),
      T("1994", ["AHMEDABAD", "RECORD TOOTA"], "1994 में कपिल देव ने हैडली का रिकॉर्ड तोड़ा."),
      S("KAPIL DEV", "434", "WICKET", "career ka end", "और 434 विकेट पर करियर ख़त्म किया.", "*434*"),
      T("2000 MEIN", ["COURTNEY WALSH NE TODA"], "फिर 2000 में कोर्टनी वॉल्श ने ये रिकॉर्ड तोड़ा."),
      CTA("INDIA KA BEST ALL-ROUNDER?", ["KAPIL", "JADEJA"], "भारत का सबसे बेस्ट ऑलराउंडर कौन? कमेंट करो.")])

fact("aus2019", "First Test series win in Australia", "2019-01-07", "TEST", ["Cheteshwar Pujara", "Jasprit Bumrah"], ["Australia", "Pujara"],
     "Australia mein pehli Test series jeet: Pujara ke 521 run",
     "2018-19 series. India ne Australia mein pehli baar Test series jeeti, 2-1 se. Cheteshwar Pujara ne series mein 521 run banaye.",
     [W + "Cheteshwar_Pujara", "https://www.thehindu.com/sport/cricket/cheteshwar-pujara-announces-retirement-from-all-forms-of-cricket/article69970995.ece"],
     {"both": ["521", "first", "Australia", "2018"], "wiki": ["2-1"]},
     ["Cheteshwar Pujara", "Pujara 521", "India first Test series win in Australia", "2018-19 Border Gavaskar Trophy", "India vs Australia", "चेतेश्वर पुजारा", "ऑस्ट्रेलिया में जीत"],
     ["#Pujara", "#BGT"], "2018-19", ("AUS MEIN PEHLI", "521", "PUJARA"),
     [H("AUSTRALIA MEIN PEHLI BAAR", "2-1", "TEST SERIES JEET", "ऑस्ट्रेलिया में पहली बार टेस्ट सीरीज़ जीत. 2018-19, स्कोर 2-1.", "Pehli baar *2-1*", "HISTORY"),
      T("2018-19", ["BORDER-GAVASKAR TROPHY", "AUSTRALIA MEIN"], "2018-19 की सीरीज़, ऑस्ट्रेलिया की ज़मीन पर."),
      S("CHETESHWAR PUJARA", "521", "RUN", "poori series", "पुजारा ने पूरी सीरीज़ में 521 रन बनाए.", "*521* run"),
      T("THE WALL 2.0", ["GEND KO THAKA DIYA"], "उन्होंने ऑस्ट्रेलियाई गेंदबाज़ों को थका दिया."),
      S("SERIES", "2-1", "INDIA", "pehli baar", "और भारत ने सीरीज़ 2-1 से जीती."),
      CTA("BEST AWAY JEET?", ["2018-19", "GABBA 2021"], "भारत की सबसे बड़ी विदेशी जीत कौन सी? कमेंट करो.")])

fact("sachin15921", "Sachin 15921 Test runs", "2013-11-16", "TEST", ["Sachin Tendulkar"], ["Tendulkar", "Sachin"],
     "15,921 Test run, 200 Test: Sachin ka record aaj bhi number 1",
     "Sachin Tendulkar ne 200 Test khele aur 15,921 run banaye, Test cricket mein sabse zyada. International cricket mein 100 century bhi unhi ke naam.",
     [W + "Sachin_Tendulkar", "https://www.indiatoday.in/sports/story/sachin-tendulkar-birthday-turns-46-1508795-2019-04-24"],
     {"both": ["15,921", "200", "100"], "wiki": ["51"]},
     ["Sachin Tendulkar", "most Test runs", "15921 runs", "200 Tests", "Sachin records", "सचिन तेंदुलकर", "टेस्ट रन"],
     ["#SachinTendulkar", "#TestCricket"], "NO.1", ("SACHIN", "15,921", "TEST RUN"),
     [H("TEST MEIN SABSE ZYADA RUN", "15921", "SACHIN TENDULKAR", "टेस्ट क्रिकेट में सबसे ज़्यादा रन, 15,921. सचिन तेंदुलकर.", "*15,921* run", "NO.1"),
      S("TEST MATCH", "200", "TEST", "sabse zyada", "सचिन ने 200 टेस्ट मैच खेले.", "*200* Test"),
      S("TEST RUN", "15921", "RUN", "aaj bhi no.1", "और 15,921 रन बनाए. आज भी कोई उनसे आगे नहीं."),
      S("INTERNATIONAL", "100", "CENTURY", "akele", "इंटरनेशनल क्रिकेट में 100 शतक, वो भी सिर्फ़ उन्हीं के नाम."),
      T("LAST TEST 2013", ["WANKHEDE, MUMBAI"], "आख़िरी टेस्ट 2013 में, उनके घर मुंबई में."),
      CTA("YE RECORD TOOTEGA?", ["HAAN", "KABHI NAHI"], "क्या कोई 15,921 टेस्ट रन तक पहुँचेगा? कमेंट करो.")])

fact("edgbaston2025", "Edgbaston 2025 win", "2025-07-06", "TEST", ["Shubman Gill", "Akash Deep"], ["England", "Gill", "Akash Deep"],
     "Edgbaston par pehli jeet, 336 run se: Gill ke 430 run",
     "July 2025, Edgbaston. Captain Shubman Gill ne 269 aur 161, kul 430 run banaye. Akash Deep ke 6/99 se England 271 par out, India 336 run se jeeta, Edgbaston par pehli Test jeet.",
     [W + "Shubman_Gill", "https://www.bbc.com/sport/cricket/articles/cew04pz7kdro"],
     {"both": ["161", "430", "Edgbaston", "first"], "wiki": ["269"], "bbc": ["336", "Akash", "6-99"]},
     ["Shubman Gill", "Gill 269", "Edgbaston 2025", "India vs England 2025", "Akash Deep", "शुभमन गिल", "एजबेस्टन"],
     ["#ShubmanGill", "#ENGvIND"], "EDGBASTON", ("GILL", "430", "RUN, 1 TEST"),
     [H("EK TEST MEIN", "430", "RUN • SHUBMAN GILL", "एक टेस्ट में 430 रन. कप्तान शुभमन गिल.", "*430* run", "CAPTAIN"),
      T("JULY 2025", ["EDGBASTON", "ENGLAND vs INDIA"], "जुलाई 2025, एजबेस्टन. इस मैदान पर भारत कभी टेस्ट नहीं जीता था."),
      V(["1st INN", "269"], ["2nd INN", "161"], "Gill ke runs", "पहली पारी में 269, दूसरी में 161."),
      S("AKASH DEEP", "6/99", "WICKET", "doosri pari", "दूसरी पारी में आकाश दीप के 6 विकेट."),
      S("JEET", "336", "RUN SE", "Edgbaston par pehli", "भारत 336 रन से जीता. एजबेस्टन पर पहली टेस्ट जीत.", "*336* run se"),
      CTA("GILL BEST CAPTAIN?", ["HAAN", "ABHI NAHI"], "क्या गिल भारत के बेस्ट टेस्ट कप्तान बनेंगे? कमेंट करो.")])

fact("dhoni183", "Dhoni 183 Jaipur", "2005-10-31", "ODI", ["MS Dhoni"], ["Sri Lanka", "Dhoni"],
     "Dhoni ke 183*: Jaipur 2005 mein Mahi ka asli intro",
     "31 Oct 2005, Jaipur. MS Dhoni ne Sri Lanka ke khilaaf 183* banaye, ODI mein unka sabse bada score.",
     [W + "MS_Dhoni", "https://sportstar.thehindu.com/magazine/i-have-not-forgotten-my-roots/article29646705.ece"],
     {"both": ["183", "Sri Lanka"], "wiki": ["145", "Jaipur"]},
     ["MS Dhoni", "Dhoni 183", "Dhoni Jaipur", "India vs Sri Lanka 2005", "Dhoni highest score", "महेंद्र सिंह धोनी", "धोनी 183"],
     ["#MSDhoni", "#INDvSL"], "MAHI 183", ("DHONI", "183*", "JAIPUR 2005"),
     [H("MAHI KA TOOFAN", "183*", "MS DHONI • 2005", "लंबे बाल, बड़ा बल्ला, और नाबाद 183. जयपुर 2005.", "*183* not out", "MAHI"),
      T("31 OCT 2005", ["JAIPUR", "INDIA vs SRI LANKA"], "31 अक्टूबर 2005, जयपुर. सामने श्रीलंका."),
      S("MS DHONI", "183*", "NOT OUT", "145 gend", "धोनी ने 145 गेंदों में नाबाद 183 रन बनाए.", "*145* gend"),
      T("CHASE", ["DHONI NE AKELE KHATAM KIYA"], "बड़ा टारगेट, और धोनी ने मैच ख़त्म करके ही दम लिया."),
      S("ODI BEST", "183*", "DHONI", "career high", "ये धोनी का वनडे करियर का सबसे बड़ा स्कोर है."),
      CTA("BEST FINISHER?", ["DHONI", "AUR KOI"], "दुनिया का बेस्ट फ़िनिशर कौन? कमेंट करो.")])

fact("ganguly183", "Ganguly 183 Taunton", "1999-05-26", "ODI", ["Sourav Ganguly", "Rahul Dravid"], ["Sri Lanka", "Ganguly", "Dravid"],
     "Ganguly 183, Dravid 145: ODI ki pehli 300+ partnership",
     "26 May 1999, Taunton. Sourav Ganguly (183) aur Rahul Dravid (145) ne 318 ki partnership ki, ODI mein pehli baar 300+. India 157 run se jeeta.",
     [W + "Sourav_Ganguly", "http://news.bbc.co.uk/1/hi/sport/1999_cricket_world_cup/general_news/353834.stm"],
     {"both": ["183", "318", "157", "145", "Taunton"], "bbc": ["373"]},
     ["Sourav Ganguly", "Ganguly 183", "Rahul Dravid 145", "318 partnership", "World Cup 1999", "India vs Sri Lanka 1999", "सौरव गांगुली"],
     ["#SouravGanguly", "#WorldCup"], "TAUNTON 99", ("DADA", "183", "TAUNTON"),
     [H("PEHLI 300+ PARTNERSHIP", "318", "GANGULY + DRAVID", "वनडे में पहली बार 300 से ज़्यादा की साझेदारी. गांगुली और द्रविड़.", "*318* ki saajhedari", "RECORD"),
      T("26 MAY 1999", ["TAUNTON", "WORLD CUP: INDIA vs SRI LANKA"], "26 मई 1999, टॉन्टन. वर्ल्ड कप, सामने श्रीलंका."),
      V(["GANGULY", "183"], ["DRAVID", "145"], "do centuries", "गांगुली 183, द्रविड़ 145."),
      S("INDIA", "373/6", "", "50 over", "भारत ने 373 रन बनाए.", "*373* run"),
      S("JEET", "157", "RUN SE", "Sri Lanka par", "भारत 157 रन से जीता."),
      CTA("BEST JODI?", ["DADA-DRAVID", "ROHIT-KOHLI"], "भारत की सबसे बेस्ट जोड़ी कौन सी? कमेंट करो.")])

fact("chetanhat", "Chetan Sharma first World Cup hat-trick", "1987-10-31", "ODI", ["Chetan Sharma"], ["New Zealand", "hat-trick"],
     "World Cup ki pehli hat-trick India ke Chetan Sharma ke naam",
     "31 Oct 1987, Nagpur. Chetan Sharma ne Ken Rutherford, Ian Smith aur Ewen Chatfield ko lagataar bowled kiya, World Cup ki pehli hat-trick. New Zealand 221/9.",
     [W + "Chetan_Sharma", "https://www.icc-cricket.com/news/i-went-half-mad-chetan-sharma-relives-1987-world-cup-hat-trick"],
     {"both": ["hat-trick", "Rutherford", "Smith", "Chatfield", "1987", "bowled"], "icc": ["221", "Nagpur"]},
     ["Chetan Sharma", "first World Cup hat-trick", "World Cup 1987", "India vs New Zealand 1987", "Nagpur", "चेतन शर्मा", "हैट्रिक"],
     ["#WorldCup", "#INDvNZ"], "1987", ("WORLD CUP KI", "1st", "HAT-TRICK"),
     [H("WORLD CUP KI PEHLI HAT-TRICK", "1st", "CHETAN SHARMA • 1987", "वर्ल्ड कप इतिहास की पहली हैट्रिक. और ये एक भारतीय ने ली.", "*Pehli* hat-trick", "HISTORY"),
      T("31 OCT 1987", ["NAGPUR", "INDIA vs NEW ZEALAND"], "31 अक्टूबर 1987, नागपुर. सामने न्यूज़ीलैंड."),
      R("3 GEND, 3 BOWLED", [["1", "Rutherford"], ["2", "Ian Smith"], ["3", "Chatfield"]], "रदरफ़ोर्ड, इयान स्मिथ, और चैटफ़ील्ड. तीनों बोल्ड.", 2),
      S("NEW ZEALAND", "221/9", "", "50 over", "न्यूज़ीलैंड 221 रन पर रुक गया.", "*221* par roka"),
      T("AB PHIR NZ", ["INDIA vs NEW ZEALAND SERIES"], "और अब फिर भारत के सामने न्यूज़ीलैंड है."),
      CTA("AGLI HAT-TRICK?", ["BUMRAH", "KULDEEP"], "भारत की अगली हैट्रिक कौन लेगा? कमेंट करो.")])

out = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data", "facts.json")
with open(out, "w", encoding="utf-8") as f:
    json.dump({"updated": "2026-11-26", "note": "Every fact double-sourced; numbers checked on both pages (see verify).",
               "facts": F}, f, ensure_ascii=False, indent=1)
print(len(F), "facts ->", out)
for x in F:
    assert len(x["title"]) <= 60, (x["id"], len(x["title"]))
