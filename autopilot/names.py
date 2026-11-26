"""Player / team names in Devanagari for the Hindi voice.

Known names come from a small hand-made table (data/names_hi.json can add more,
it wins over the table). Unknown names get a rough rule-based transliteration so
Kokoro never spells Latin letters one by one.
"""
import re
from . import config as C
from .util import jload

TEAMS = {
    "India": "भारत", "New Zealand": "न्यूज़ीलैंड", "Australia": "ऑस्ट्रेलिया", "England": "इंग्लैंड",
    "South Africa": "साउथ अफ़्रीका", "Pakistan": "पाकिस्तान", "Sri Lanka": "श्रीलंका",
    "Bangladesh": "बांग्लादेश", "West Indies": "वेस्ट इंडीज़", "Afghanistan": "अफ़ग़ानिस्तान",
    "Zimbabwe": "ज़िम्बाब्वे", "Ireland": "आयरलैंड", "Netherlands": "नीदरलैंड्स", "Scotland": "स्कॉटलैंड",
    "Nepal": "नेपाल", "Oman": "ओमान", "United Arab Emirates": "यूएई", "United States of America": "अमेरिका",
}
TEAM_ROMAN = {"New Zealand": "NZ", "Australia": "Aus", "England": "Eng", "South Africa": "SA", "Pakistan": "Pak",
              "Sri Lanka": "SL", "Bangladesh": "Ban", "West Indies": "WI", "Afghanistan": "Afg", "Zimbabwe": "Zim",
              "India": "India"}

PEOPLE = {
    "Rohit Sharma": "रोहित शर्मा", "Virat Kohli": "विराट कोहली", "Shubman Gill": "शुभमन गिल",
    "Yashasvi Jaiswal": "यशस्वी जायसवाल", "KL Rahul": "के एल राहुल", "Rishabh Pant": "ऋषभ पंत",
    "Shreyas Iyer": "श्रेयस अय्यर", "Ravindra Jadeja": "रवींद्र जडेजा", "Jasprit Bumrah": "जसप्रीत बुमराह",
    "Mohammed Siraj": "मोहम्मद सिराज", "Mohammed Shami": "मोहम्मद शमी", "Kuldeep Yadav": "कुलदीप यादव",
    "Axar Patel": "अक्षर पटेल", "Hardik Pandya": "हार्दिक पंड्या", "Suryakumar Yadav": "सूर्यकुमार यादव",
    "Arshdeep Singh": "अर्शदीप सिंह", "Washington Sundar": "वॉशिंगटन सुंदर", "Ishan Kishan": "ईशान किशन",
    "Ruturaj Gaikwad": "ऋतुराज गायकवाड़", "Abhishek Sharma": "अभिषेक शर्मा", "Tilak Varma": "तिलक वर्मा",
    "Sanju Samson": "संजू सैमसन", "Nitish Kumar Reddy": "नीतीश कुमार रेड्डी", "Dhruv Jurel": "ध्रुव जुरेल",
    "Sai Sudharsan": "साई सुदर्शन", "Akash Deep": "आकाश दीप", "Prasidh Krishna": "प्रसिद्ध कृष्णा",
    "Varun Chakaravarthy": "वरुण चक्रवर्ती", "Harshit Rana": "हर्षित राणा", "Karun Nair": "करुण नायर",
    "Devdutt Padikkal": "देवदत्त पडिक्कल", "Rinku Singh": "रिंकू सिंह", "Shivam Dube": "शिवम दुबे",
    "Naman Dhir": "नमन धीर", "Gurnoor Brar": "गुरनूर बराड़", "Ravichandran Ashwin": "रविचंद्रन अश्विन",
    "Sachin Tendulkar": "सचिन तेंदुलकर", "MS Dhoni": "एम एस धोनी", "Kapil Dev": "कपिल देव",
    "Sunil Gavaskar": "सुनील गावस्कर", "Rahul Dravid": "राहुल द्रविड़", "Sourav Ganguly": "सौरव गांगुली",
    "VVS Laxman": "वी वी एस लक्ष्मण", "Yuvraj Singh": "युवराज सिंह", "Harbhajan Singh": "हरभजन सिंह",
    "Anil Kumble": "अनिल कुंबले", "Zaheer Khan": "ज़हीर ख़ान", "Irfan Pathan": "इरफ़ान पठान",
    "Gautam Gambhir": "गौतम गंभीर", "Cheteshwar Pujara": "चेतेश्वर पुजारा", "Ajinkya Rahane": "अजिंक्य रहाणे",
    "Shardul Thakur": "शार्दुल ठाकुर", "Mohinder Amarnath": "मोहिंदर अमरनाथ", "Chetan Sharma": "चेतन शर्मा",
    "Kane Williamson": "केन विलियमसन", "Tom Latham": "टॉम लेथम", "Devon Conway": "डेवन कॉनवे",
    "Daryl Mitchell": "डैरिल मिचेल", "Matt Henry": "मैट हेनरी", "Kyle Jamieson": "काइल जेमीसन",
    "Rachin Ravindra": "रचिन रवींद्र", "Glenn Phillips": "ग्लेन फिलिप्स", "Will Young": "विल यंग",
    "Mitchell Santner": "मिचेल सैंटनर", "Tom Blundell": "टॉम ब्लंडेल", "Jacob Duffy": "जैकब डफ़ी",
    "Michael Bracewell": "माइकल ब्रेसवेल", "William O'Rourke": "विलियम ओ'रूर्क", "Ajaz Patel": "एजाज़ पटेल",
}

_V = {"a": "", "aa": "ा", "i": "ि", "ee": "ी", "u": "ु", "oo": "ू", "e": "े", "ai": "ै", "o": "ो", "au": "ौ", "y": "ी"}
_VI = {"a": "अ", "aa": "आ", "i": "इ", "ee": "ई", "u": "उ", "oo": "ऊ", "e": "ए", "ai": "ऐ", "o": "ओ", "au": "औ", "y": "ई"}
_K = [("ksh", "क्ष"), ("chh", "छ"), ("sh", "श"), ("ch", "च"), ("th", "थ"), ("dh", "ध"), ("bh", "भ"), ("ph", "फ"),
      ("gh", "घ"), ("kh", "ख"), ("ck", "क"), ("qu", "क्व"), ("k", "क"), ("g", "ग"), ("j", "ज"), ("t", "ट"), ("d", "ड"),
      ("n", "न"), ("p", "प"), ("b", "ब"), ("m", "म"), ("y", "य"), ("r", "र"), ("l", "ल"), ("v", "व"), ("w", "व"),
      ("s", "स"), ("h", "ह"), ("f", "फ़"), ("z", "ज़"), ("x", "क्स"), ("c", "क"), ("q", "क")]


def _word(w):
    w = w.lower(); out = ""; i = 0; prev_cons = False
    while i < len(w):
        for v in ("aa", "ee", "oo", "ai", "au", "a", "i", "u", "e", "o"):
            if w.startswith(v, i):
                if prev_cons:
                    out += _V[v]
                else:
                    out += _VI[v]
                i += len(v); prev_cons = False; break
        else:
            for k, dv in _K:
                if w.startswith(k, i):
                    if prev_cons:
                        out += "्"
                    out += dv; i += len(k); prev_cons = True
                    if k == "y" and (i >= len(w) or w[i] not in "aeiou") and out.endswith("य"):
                        out = out[:-1] + ("ी" if len(out) > 1 else "यी"); prev_cons = False
                    break
            else:
                i += 1; prev_cons = False
    return out


def person(name):
    extra = jload(C.NAMES_HI, {})
    if name in extra:
        return extra[name]
    if name in PEOPLE:
        return PEOPLE[name]
    return " ".join(_word(p) for p in re.split(r"[\s\-]+", re.sub(r"[^A-Za-z\s\-]", "", name)) if p)


def team(name):
    return TEAMS.get(name) or person(name)


def short(name):
    return TEAM_ROMAN.get(name, name)
