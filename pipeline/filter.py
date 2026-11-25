"""Content rule (user, 2026-11-16): only India senior MEN's team match moments that can go big.
Same logic lives in worker/worker.js (indiaMen / famous); keep both in sync."""
import re

WOMEN = re.compile(
    r"\bwomen'?s?\b|mahila|महिला|\bwoman\b|\bladies\b|\bgirls?\b|\bwpl\b|\bw(omen)?\s?t20\b|"
    r"\b(ind|aus|eng|sa|rsa|nz|pak|sl|ban|wi|zim|ire|afg|sco|ned|uae|tha|nep|usa)\s?-?\s?w\b|"
    r"\b(mandhana|harmanpreet|shafali|jemimah|deepti|richa ghosh|renuka|vastrakar|radha yadav|shreyanka|titas|"
    r"arundhati|amanjot|pratika|kranti goud|sree charani|charani|yastika|harleen|uma chetry|sneh rana|rajeshwari|"
    r"mithali|jhulan|kashvee|minnu mani|saika|shabnam|tejal|dayalan|hemalatha|sajana|asha sobhana|meghna|"
    r"nallapureddy|bhavana|vaishnavi|g trisha|gongadi)\b", re.I)
NOT_SENIOR = re.compile(
    r"\bu-?\s?19\b|under[- ]?19|\bu-?\s?23\b|\bindia a\b|\bind a\b|\bemerging\b|\branji\b|duleep|vijay hazare|"
    r"mushtaq ali|\bsmat\b|\birani\b|deodhar|cooch behar|domestic|\bipl\b|premier league|\btata ipl\b|"
    r"\blegends?\b|masters league|\bblind\b|\bdeaf\b|divyang|wheelchair|disabilit|\bveterans?\b|\bschool\b|"
    r"\bcounty\b|\bclub\b|\bacademy\b|\bnca\b|\bstate\b|\bzone\b|\blions\b|\bbbl\b|\bpsl\b|\bcpl\b|\bsa20\b|"
    r"\bilt20\b|the hundred|\bmlc\b|\blpl\b|\bkkr\b|\bcsk\b|\brcb\b|\bmi\b|\bsrh\b|\bdc\b|\bpbks\b|\brr\b|\bgt\b|\blsg\b",
    re.I)
INDIA = re.compile(r"\b(ind|india)\s*(vs?|v)\.?\s|\s(vs?|v)\.?\s*(ind|india)\b|\bmen in blue\b", re.I)   # India must be one of the two teams
STARS = ["virat kohli", "kohli", "rohit sharma", "rohit", "shubman gill", "gill", "jasprit bumrah", "bumrah",
         "rishabh pant", "pant", "hardik pandya", "hardik", "ravindra jadeja", "jadeja", "suryakumar", "surya",
         "kl rahul", "rahul", "shreyas iyer", "iyer", "yashasvi jaiswal", "jaiswal", "abhishek sharma",
         "tilak varma", "tilak", "sanju samson", "samson", "mohammed siraj", "siraj", "mohammed shami", "shami",
         "kuldeep yadav", "kuldeep", "axar patel", "axar", "arshdeep", "varun chakravarthy", "varun", "rinku",
         "washington sundar", "nitish kumar reddy", "nitish reddy", "ashwin", "dhoni", "sachin", "yuvraj",
         "arshdeep singh", "harshit rana", "prasidh krishna", "prasidh", "dhruv jurel", "jurel", "ishan kishan", "kishan", "ruturaj gaikwad", "ruturaj", "shivam dube", "dube", "yash thakur", "naman dhir", "anshul kamboj", "gurnoor brar", "auqib nabi", "avesh khan", "mukesh kumar", "ravi bishnoi", "bishnoi", "sai sudharsan", "padikkal", "karun nair", "sarfaraz", "akash deep", "shardul thakur", "shardul", "harshit", "nitish kumar", "riyan parag", "jitesh sharma", "vaibhav arora", "mayank yadav"]
STAR = re.compile(r"\b(" + "|".join(re.escape(s) for s in STARS) + r")\b", re.I)
BIG = re.compile(r"century|hundred|\bton\b|fifty|half[- ]century|five[- ]?(for|fer|wicket)|fifer|\b5/\d|hat[- ]?trick|"
                 r"match[- ]winning|last over|final over|super over|last ball|\bfinal\b|world cup|record|sixes|"
                 r"\bsix\b|catch|stunner|blinder|bowled|yorker|wickets?\b|thriller|win\b|wins\b|won\b|\b\d{2,3}\*?\b", re.I)
HL = re.compile(r"highlight|six|wicket|catch|century|hundred|run.?out|stump|yorker|hat.?trick|over|knock|fifty|"
                r"four|boundar|\b\d{2,3}\*?\b|\b\d/\d{1,2}\b|record|win|final", re.I)
NOT_HL = re.compile(r"press conference|presser|interview|podcast|preview|reaction|training|nets|practice|"
                    r"full match|trailer|promo|vlog|behind the scenes|\bbts\b|quiz|speech|tribute|dressing room|"
                    r"fans|felicitat|presenting|presentation|cap no|\bcap\b|award ceremony|photoshoot|arrival|departure|travel", re.I)

MATCH_HL = re.compile(r"\bvs?\.?\b.*highlights|highlights.*\bvs?\.?\b", re.I)


def india_men(title):
    """True only for India senior men's team content."""
    t = re.sub(r"\\u0026|&amp;", "&", title or "")
    if not t or WOMEN.search(t) or NOT_SENIOR.search(t):
        return False
    return bool(INDIA.search(t) or STAR.search(t))


def famous(title):
    """Viral potential: a star player or a big moment word, and a real match moment."""
    t = title or ""
    return india_men(t) and bool(HL.search(t)) and not NOT_HL.search(t) and bool(STAR.search(t) or BIG.search(t) or MATCH_HL.search(t))


def star_in(text):
    m = STAR.search(text or "")
    return m.group(1).lower() if m else ""


if __name__ == "__main__":
    tests = ["Smriti Mandhana 80 | IND-W vs ZIM-W 3rd T20I", "India vs Australia 2nd ODI Highlights",
             "Virat Kohli's 74* off 52 | 3rd T20I", "Vaibhav Suryavanshi 120 | India U19 vs Pakistan U19",
             "IPL 2026: CSK vs MI highlights", "Australia vs England Ashes highlights", "Team India arrives in Perth",
             "Bumrah 5/24 | IND vs SA 1st Test", "India Women vs Australia Women highlights", "India A vs South Africa A"]
    for t in tests: print(india_men(t), famous(t), t)
