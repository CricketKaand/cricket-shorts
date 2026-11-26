"""Digits -> spoken Hindi words for the Kokoro voice (Devanagari say-lines).

Kokoro's Hindi front-end reads digits unreliably, so every number in a `say`
line is spelled out here: 278 -> "दो सौ अठहत्तर", 1983 -> "उन्नीस सौ तिरासी",
4.17 -> "चार दशमलव एक सात". Commas inside numbers are ignored (15,921).
"""
import re

_U = ("शून्य एक दो तीन चार पाँच छह सात आठ नौ दस ग्यारह बारह तेरह चौदह पंद्रह सोलह सत्रह अठारह उन्नीस "
      "बीस इक्कीस बाईस तेईस चौबीस पच्चीस छब्बीस सत्ताईस अट्ठाईस उनतीस तीस इकतीस बत्तीस तैंतीस चौंतीस "
      "पैंतीस छत्तीस सैंतीस अड़तीस उनतालीस चालीस इकतालीस बयालीस तैंतालीस चवालीस पैंतालीस छियालीस "
      "सैंतालीस अड़तालीस उनचास पचास इक्यावन बावन तिरपन चौवन पचपन छप्पन सत्तावन अट्ठावन उनसठ साठ इकसठ "
      "बासठ तिरसठ चौंसठ पैंसठ छियासठ सड़सठ अड़सठ उनहत्तर सत्तर इकहत्तर बहत्तर तिहत्तर चौहत्तर पचहत्तर "
      "छिहत्तर सतहत्तर अठहत्तर उनासी अस्सी इक्यासी बयासी तिरासी चौरासी पचासी छियासी सत्तासी अट्ठासी "
      "नवासी नब्बे इक्यानवे बानवे तिरानवे चौरानवे पचानवे छियानवे सत्तानवे अट्ठानवे निन्यानवे").split()
assert len(_U) == 100


def words(n):
    """Integer -> Hindi words (Indian system: hazaar, lakh, crore)."""
    n = int(n)
    if n < 100:
        return _U[n]
    out = []
    for val, name in ((10 ** 7, "करोड़"), (10 ** 5, "लाख"), (1000, "हज़ार"), (100, "सौ")):
        if n >= val:
            out.append(f"{words(n // val)} {name}"); n %= val
    if n:
        out.append(_U[n])
    return " ".join(out)


def year(n):
    n = int(n)
    if 1100 <= n <= 1999:
        hi, lo = divmod(n, 100)
        return f"{_U[hi]} सौ" + (f" {_U[lo]}" if lo else "")
    return words(n)


_NUM = re.compile(r"(?<![\w.])(\d{1,3}(?:,\d{2,3})+|\d+)(?:\.(\d+))?(?![\w])")


def speak(text):
    """Replace every number in a Hindi sentence with words. 4-digit 1900-1999 = year style."""
    def rep(m):
        whole = m.group(1).replace(",", "")
        dec = m.group(2)
        if dec is None and len(whole) == 4 and 1900 <= int(whole) <= 1999:
            return year(whole)
        w = words(whole)
        if dec:
            w += " दशमलव " + " ".join(_U[int(d)] for d in dec)
        return w
    return _NUM.sub(rep, text)


if __name__ == "__main__":
    for t in ["278 गेंद", "1983 में", "2011 का", "15,921 रन", "इकॉनमी 4.17", "36 ऑल आउट", "100000"]:
        print(t, "->", speak(t))
